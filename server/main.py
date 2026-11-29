"""Black Hole Relay v0 — FastAPI-скелет по спецификации BH v0.1."""
from __future__ import annotations
import os, time, uuid, json, hmac, hashlib, secrets, asyncio
from typing import Optional
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query, Header
from fastapi.websockets import WebSocketState
from pydantic import BaseModel
from . import db, tokens

app = FastAPI(title="Black Hole Relay v0")
DEV = os.environ.get("BH_DEV", "1") == "1"
PEPPER = os.environ.get("BH_PEPPER", "dev-pepper-change-me")
DISC_SALT = os.environ.get("BH_DISC_SALT", "dev-disc-salt")

def phone_hash(phone: str) -> str:
    return hmac.new(PEPPER.encode(), phone.strip().encode(), hashlib.sha256).hexdigest()

def disc_hash(phone: str) -> str:
    return hmac.new(DISC_SALT.encode(), phone.strip().encode(), hashlib.sha256).hexdigest()

# ---------- auth helpers ----------
def authz(header: Optional[str]):
    if not header or not header.startswith("Bearer "):
        raise HTTPException(401, "missing token")
    p = tokens.verify(header[7:])
    if not p or p.get("typ") != "access":
        raise HTTPException(401, "invalid token")
    return p["did"], p["device_id"]

def body_auth(header: Optional[str]):
    if not header or not header.startswith("Bearer "):
        raise HTTPException(401, "missing refresh token")
    return tokens.verify(header[7:])

# ---------- WS manager ----------
class Manager:
    def __init__(self):
        self.sockets: dict[str, WebSocket] = {}   # device_id -> ws

    async def push(self, user_did: str, event: dict):
        for row in db.q("SELECT device_id FROM devices WHERE did=?", (user_did,)):
            ws = self.sockets.get(row["device_id"])
            if ws and ws.client_state == WebSocketState.CONNECTED:
                try:
                    await ws.send_json(event)
                except Exception:
                    self.sockets.pop(row["device_id"], None)

manager = Manager()

# ---------- OTP rate-limit ----------
_rl: dict[str, list[float]] = {}

def rl_check(phone: str, limit=5, window=3600):
    now = time.time()
    _rl[phone] = [t for t in _rl.get(phone, []) if now - t < window]
    if len(_rl[phone]) >= limit:
        raise HTTPException(429, {"error": {"code": 4002, "message": "rate limit"}})
    _rl[phone].append(now)

# ---------- models ----------
class OtpReq(BaseModel):
    phone_number: str
    did: str
    device_pubkey: str

class OtpVerify(BaseModel):
    did: str
    device_pubkey: str
    otp: str

class RefreshReq(BaseModel):
    refresh_token: str

class MePatch(BaseModel):
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    discoverable: Optional[bool] = None

class LookupReq(BaseModel):
    phone_hashes: list[str]

class KeyPkg(BaseModel):
    did: str
    device_id: str
    keypackage: dict

class RoomCreate(BaseModel):
    title: str
    members: list[str] = []

class RoomMembers(BaseModel):
    add: list[str] = []
    remove: list[str] = []

class EnvelopeIn(BaseModel):
    msg_id: str
    ciphertext: str
    mls_epoch: int = 0
    kind: str = "app"
    meta: dict = {}

# ---------- bootstrap ----------
@app.get("/bootstrap")
def bootstrap():
    """Публичные параметры протокола (соль дискавери, версия)."""
    return {"v": 1, "disc_salt": DISC_SALT, "protocol": "BH/0.1"}

# ---------- auth ----------
@app.post("/auth/otp/request")
def otp_request(r: OtpReq):
    rl_check(r.phone_number)
    code = f"{secrets.randbelow(1000000):06d}"
    db.insert("INSERT INTO otps(did, phone_hash, disc_hash, otp_hash, expires_at) VALUES(?,?,?,?,?)",
              (r.did, phone_hash(r.phone_number), disc_hash(r.phone_number),
               hmac.new(PEPPER.encode(), code.encode(), hashlib.sha256).hexdigest(),
               time.time() + 300))
    # Прод: здесь вызов SMS-шлюза. DEV: печать в лог + возврат в ответе.
    if DEV:
        print(f"[DEV-SMS] OTP для {r.phone_number}: {code}")
    resp = {"sent": True, "ttl": 300}
    if DEV:
        resp["dev_otp"] = code
    return resp

@app.post("/auth/otp/verify")
def otp_verify(r: OtpVerify):
    row = db.q("SELECT * FROM otps WHERE did=? AND used=0 ORDER BY id DESC", (r.did,), one=True)
    h = hmac.new(PEPPER.encode(), r.otp.encode(), hashlib.sha256).hexdigest()
    if not row or row["otp_hash"] != h or row["expires_at"] < time.time():
        raise HTTPException(400, {"error": {"code": 4001, "message": "otp invalid/expired"}})
    db.insert("UPDATE otps SET used=1 WHERE id=?", (row["id"],))
    device_id = f"{r.did}/device-{secrets.token_hex(4)}"
    db.insert("INSERT OR REPLACE INTO devices(device_id, did, device_pubkey, created_at) VALUES(?,?,?,?)",
              (device_id, r.did, r.device_pubkey, int(time.time())))
    db.insert("INSERT OR IGNORE INTO users(did, phone_hash, disc_hash, created_at) VALUES(?,?,?,?)",
              (r.did, row["phone_hash"], row["disc_hash"], int(time.time())))
    acc, ref = tokens.issue_pair(r.did, device_id)
    return {"access_token": acc, "refresh_token": ref, "device_id": device_id, "did": r.did}

@app.post("/auth/token/refresh")
def token_refresh(r: RefreshReq):
    p = tokens.verify(r.refresh_token)
    if not p or p.get("typ") != "refresh":
        raise HTTPException(401, "invalid refresh token")
    acc, ref = tokens.issue_pair(p["did"], p["device_id"])
    return {"access_token": acc, "refresh_token": ref}

# ---------- profile ----------
@app.get("/me")
def me(Authorization: Optional[str] = Header(None)):
    did, dev = authz(Authorization)
    u = db.q("SELECT did, display_name, avatar_url, discoverable, created_at FROM users WHERE did=?", (did,), one=True)
    return u or {}

@app.patch("/me")
def me_patch(p: MePatch, Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    sets, args = [], []
    for field, val in [("display_name", p.display_name), ("avatar_url", p.avatar_url), ("discoverable", p.discoverable)]:
        if val is not None:
            sets.append(f"{field}=?"); args.append(int(val) if isinstance(val, bool) else val)
    if sets:
        args.append(did)
        db.insert(f"UPDATE users SET {', '.join(sets)} WHERE did=?", tuple(args))
    return {"ok": True}

# ---------- contacts ----------
@app.post("/contacts/lookup")
def contacts_lookup(r: LookupReq, Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    out = []
    for h in r.phone_hashes[:1000]:
        row = db.q("SELECT did, display_name, avatar_url FROM users WHERE disc_hash=? AND discoverable=1", (h,), one=True)
        if row:
            out.append({"client_hash": h, "present": True, **dict(row)})
        else:
            out.append({"client_hash": h, "present": False})
    return {"results": out}

# ---------- keys (MLS-ready) ----------
@app.post("/keys")
def publish_keys(k: KeyPkg, Authorization: Optional[str] = Header(None)):
    did, dev = authz(Authorization)
    if did != k.did:
        raise HTTPException(403, {"error": {"code": 4030, "message": "wrong did"}})
    return {"stored": True}

@app.get("/keys/{did}")
def get_keys(did: str):
    return {"keypackages": []}

# ---------- rooms ----------
@app.post("/rooms")
def create_room(r: RoomCreate, Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    room_id = str(uuid.uuid4())
    db.insert("INSERT INTO rooms(room_id, owner_did, title, created_at) VALUES(?,?,?,?)",
              (room_id, did, r.title, int(time.time())))
    db.insert("INSERT INTO room_members(room_id, did, role) VALUES(?,?,?)", (room_id, did, "owner"))
    for m in r.members:
        if db.q("SELECT did FROM users WHERE did=?", (m,), one=True):
            db.insert("INSERT OR IGNORE INTO room_members(room_id, did, role) VALUES(?,?,?)", (room_id, m, "member"))
    return {"room_id": room_id, "title": r.title, "owner": did}

@app.get("/rooms")
def list_rooms(Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    rows = db.q("""SELECT r.room_id, r.title, r.owner_did, m.role
                   FROM rooms r JOIN room_members m ON r.room_id=m.room_id
                   WHERE m.did=? ORDER BY r.created_at DESC""", (did,))
    return {"rooms": [dict(x) for x in rows]}

@app.post("/rooms/{room_id}/members")
def set_members(room_id: str, r: RoomMembers, Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    room = db.q("SELECT * FROM rooms WHERE room_id=?", (room_id,), one=True)
    if not room:
        raise HTTPException(404, {"error": {"code": 4040, "message": "room not found"}})
    me_role = db.q("SELECT role FROM room_members WHERE room_id=? AND did=?", (room_id, did), one=True)
    if not me_role or me_role["role"] not in ("owner", "admin"):
        raise HTTPException(403, {"error": {"code": 4030, "message": "not allowed"}})
    for m in r.add:
        db.insert("INSERT OR IGNORE INTO room_members(room_id, did, role) VALUES(?,?,?)", (room_id, m, "member"))
        ev = {"type": "room.update", "room_id": room_id, "action": "added"}
        db.insert("INSERT INTO events(user_did, payload, created_at) VALUES(?,?,?)",
                  (m, json.dumps(ev), int(time.time())))
    for m in r.remove:
        db.insert("DELETE FROM room_members WHERE room_id=? AND did=?", (room_id, m))
    return {"ok": True}

# ---------- messaging ----------
@app.post("/rooms/{room_id}/send")
async def send(room_id: str, e: EnvelopeIn, Authorization: Optional[str] = Header(None)):
    did, dev = authz(Authorization)
    if not db.q("SELECT 1 FROM room_members WHERE room_id=? AND did=?", (room_id, did), one=True):
        raise HTTPException(403, {"error": {"code": 4030, "message": "not a member"}})
    try:
        db.insert("INSERT INTO envelopes(room_id, msg_id, sender_did, kind, envelope_json, created_at) VALUES(?,?,?,?,?,?)",
                  (room_id, e.msg_id, did, e.kind, json.dumps(e.model_dump()), int(time.time())))
    except Exception:
        raise HTTPException(409, {"error": {"code": 4090, "message": "duplicate msg_id"}})
    members = db.q("SELECT did FROM room_members WHERE room_id=?", (room_id,))
    event = {"type": "msg.new", "room_id": room_id, "msg": e.model_dump(), "from": did}
    for row in members:
        db.insert("INSERT INTO events(user_did, payload, created_at) VALUES(?,?,?)",
                  (row["did"], json.dumps(event), int(time.time())))
    for row in members:
        await manager.push(row["did"], event)
    return {"ack": True, "msg_id": e.msg_id}

@app.get("/sync")
def sync(since: int = Query(0), limit: int = Query(200), Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    rows = db.q("SELECT id, payload, created_at FROM events WHERE user_did=? AND id>? ORDER BY id LIMIT ?",
                (did, since, limit))
    return {"cursor": rows[-1]["id"] if rows else since,
            "events": [{"id": r["id"], **json.loads(r["payload"])} for r in rows]}

# ---------- reports ----------
@app.post("/reports")
def report(r: dict, Authorization: Optional[str] = Header(None)):
    did, _ = authz(Authorization)
    return {"accepted": True}

# ---------- websocket ----------
@app.websocket("/stream")
async def stream(ws: WebSocket, token: str = Query("")):
    p = tokens.verify(token)
    if not p or p.get("typ") != "access":
        await ws.close(code=4001)
        return
    await ws.accept()
    manager.sockets[p["device_id"]] = ws
    try:
        while True:
            data = await ws.receive_json()
            # клиенты могут слать typing/ack через WS (v0: эхо не требуется)
    except WebSocketDisconnect:
        manager.sockets.pop(p["device_id"], None)
