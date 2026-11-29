"""SQLite-хранилище релея (прототип). Прод: Postgres."""
import os, sqlite3, threading, time

DB_PATH = os.environ.get("BH_DB", "bh_relay.db")
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  did TEXT PRIMARY KEY,
  phone_hash TEXT UNIQUE,
  disc_hash TEXT UNIQUE,
  display_name TEXT,
  avatar_url TEXT,
  discoverable INTEGER DEFAULT 1,
  created_at INTEGER
);
CREATE TABLE IF NOT EXISTS devices(
  device_id TEXT PRIMARY KEY,
  did TEXT,
  device_pubkey TEXT,
  created_at INTEGER
);
CREATE TABLE IF NOT EXISTS otps(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  did TEXT, phone_hash TEXT, disc_hash TEXT, otp_hash TEXT, expires_at INTEGER, used INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS rooms(
  room_id TEXT PRIMARY KEY,
  owner_did TEXT,
  title TEXT,
  created_at INTEGER
);
CREATE TABLE IF NOT EXISTS room_members(
  room_id TEXT, did TEXT, role TEXT, PRIMARY KEY(room_id, did)
);
CREATE TABLE IF NOT EXISTS envelopes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  room_id TEXT, msg_id TEXT UNIQUE, sender_did TEXT,
  kind TEXT, envelope_json TEXT, created_at INTEGER
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_did TEXT, payload TEXT, created_at INTEGER
);
"""

def get():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

_conn = get()
with _lock:
    _conn.executescript(SCHEMA)
    _conn.commit()

def q(sql, args=(), one=False):
    with _lock:
        cur = _conn.execute(sql, args)
        rows = cur.fetchall()
        _conn.commit()
        return (rows[0] if rows else None) if one else rows

def insert(sql, args=()):
    with _lock:
        _conn.execute(sql, args)
        _conn.commit()
