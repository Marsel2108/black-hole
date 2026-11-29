"""Black Hole CLI-клиент (прототип). Команды: register, verify, whoami, discover, create-room, invite, send, sync."""
import argparse, json, os, sys, secrets, base64, uuid, sqlite3
import requests
from . import crypto

SERVER = os.environ.get("BH_SERVER", "http://127.0.0.1:8917")
CFG_DIR = os.path.expanduser("~/.bh")
CFG_PATH = os.path.join(CFG_DIR, "config.json")

def load_cfg():
    if os.path.exists(CFG_PATH):
        return json.load(open(CFG_PATH))
    return {}

def save_cfg(cfg):
    os.makedirs(CFG_DIR, exist_ok=True)
    json.dump(cfg, open(CFG_PATH, "w"), indent=2)

def gen_identity():
    try:
        from nacl.signing import SigningKey
        sk = SigningKey.generate()
        pub = base64.b64encode(bytes(sk.verify_key)).decode()
        did = "bh:1:" + pub
        secret = base64.b64encode(bytes(sk)).decode()
        return did, secret, pub
    except ImportError:
        secret = base64.b64encode(os.urandom(32)).decode()
        return "bh:1:" + base64.b64encode(os.urandom(32)).decode(), secret, secret

def H(server, path, cfg=None, method="GET", json_body=None):
    headers = {}
    if cfg and cfg.get("access_token"):
        headers["Authorization"] = "Bearer " + cfg["access_token"]
    return requests.request(method, SERVER + path, json=json_body, headers=headers, timeout=10)

def cmd_register(args):
    cfg = load_cfg()
    did, secret, pub = gen_identity()
    r = requests.post(SERVER + "/auth/otp/request",
                      json={"phone_number": args.phone, "did": did, "device_pubkey": pub}, timeout=10)
    r.raise_for_status()
    data = r.json()
    cfg.update({"did": did, "identity_secret": secret, "phone": args.phone,
                "pending_device_pubkey": pub, "server": SERVER})
    save_cfg(cfg)
    print(f"OTP отправлен на {args.phone}. did={did}")
    if data.get("dev_otp"):
        print(f"DEV: OTP = {data['dev_otp']} (продакшн: придёт по SMS)")
    else:
        print("Введите код: python -m client.bh_client verify <код>")

def cmd_verify(args):
    cfg = load_cfg()
    r = requests.post(SERVER + "/auth/otp/verify",
                      json={"did": cfg["did"], "device_pubkey": cfg["pending_device_pubkey"], "otp": args.code}, timeout=10)
    r.raise_for_status()
    d = r.json()
    cfg.update({"device_id": d["device_id"], "access_token": d["access_token"], "refresh_token": d["refresh_token"]})
    # имя по умолчанию
    save_cfg(cfg)
    print(f"Готово. did={cfg['did']} device={d['device_id']}")

def cmd_whoami(args):
    cfg = load_cfg()
    r = H(SERVER, "/me", cfg)
    print(json.dumps(r.json(), ensure_ascii=False, indent=2))

def cmd_discover(args):
    cfg = load_cfg()
    boot = requests.get(SERVER + "/bootstrap", timeout=10).json()
    import hmac as _h, hashlib as _sh
    hashes = [_h.new(boot["disc_salt"].encode(), p.strip().encode(), _sh.sha256).hexdigest() for p in args.phones]
    r = H(SERVER, "/contacts/lookup", cfg, "POST", {"phone_hashes": hashes})
    for x in r.json()["results"]:
        if x["present"]:
            print(f"[+] {x.get('display_name') or 'без имени'}  {x['did']}")
        else:
            print(f"[-] не найден: {x['client_hash'][:12]}…")

def cmd_create_room(args):
    cfg = load_cfg()
    room_key = crypto.gen_key()
    r = H(SERVER, "/rooms", cfg, "POST", {"title": args.title, "members": []})
    r.raise_for_status()
    room_id = r.json()["room_id"]
    cfg.setdefault("rooms", {})[room_id] = {"title": args.title, "key": room_key}
    save_cfg(cfg)
    print(f"Комната создана: {room_id}")
    print(f"Ключ комнаты (локальный, demo): {room_key[:8]}…  — передай участникам командой invite")

def cmd_invite(args):
    cfg = load_cfg()
    room_id, did = args.room_id, args.did
    key = cfg["rooms"][room_id]["key"]
    # control-конверт: в demo — ключ комнаты (ДЕМО; в MLS — Welcome-сообщение)
    payload = json.dumps({"type": "room_key", "room_id": room_id, "key": key}).encode()
    ct = crypto.encrypt(key, payload) if False else "demo:" + base64.b64encode(payload).decode()
    msg_id = str(uuid.uuid4())
    r = H(SERVER, f"/rooms/{room_id}/send", cfg, "POST",
          {"msg_id": msg_id, "ciphertext": ct, "kind": "control", "mls_epoch": 0,
           "meta": {"control_type": "room_key", "to": did}})
    H(SERVER, f"/rooms/{room_id}/members", cfg, "POST", {"add": [did]})
    r.raise_for_status()
    print(f"Приглашение отправлено: {did}")

def cmd_send(args):
    cfg = load_cfg()
    room_id, text = args.room_id, args.text
    room = cfg["rooms"].get(room_id)
    if not room:
        sys.exit("Нет такой комнаты локально")
    payload = json.dumps({"type": "text", "body": text, "created_at": int(__import__('time').time())}).encode()
    ct = crypto.encrypt(room["key"], payload)
    msg_id = str(uuid.uuid4())
    r = H(SERVER, f"/rooms/{room_id}/send", cfg, "POST",
          {"msg_id": msg_id, "ciphertext": ct, "kind": "app", "mls_epoch": 0, "meta": {}})
    r.raise_for_status()
    print(f"Отправлено: {msg_id}")

def cmd_sync(args):
    cfg = load_cfg()
    r = H(SERVER, f"/sync?since={args.since}", cfg)
    data = r.json()
    for ev in data["events"]:
        if ev["type"] == "msg.new" and ev["msg"]["kind"] == "app":
            room = cfg.get("rooms", {}).get(ev["room_id"])
            if room:
                try:
                    pt = crypto.decrypt_with(room["key"], ev["msg"]["ciphertext"])
                    body = json.loads(pt).get("body", "?")
                except Exception:
                    body = "<не расшифровано>"
            else:
                body = "<нет ключа комнаты>"
            print(f"[{ev['from'][:20]}…] {body}")
        elif ev["type"] == "room.update":
            print(f"* обновление комнаты {ev['room_id'][:8]}…: {ev['action']}")
        else:
            print(f"* {ev['type']}")
    print(f"cursor={data['cursor']}")

def main():
    p = argparse.ArgumentParser("bh_client")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("register"); s.add_argument("phone"); s.set_defaults(f=cmd_register)
    s = sub.add_parser("verify"); s.add_argument("code"); s.set_defaults(f=cmd_verify)
    s = sub.add_parser("whoami"); s.set_defaults(f=cmd_whoami)
    s = sub.add_parser("discover"); s.add_argument("phones", nargs="+"); s.set_defaults(f=cmd_discover)
    s = sub.add_parser("create-room"); s.add_argument("title"); s.set_defaults(f=cmd_create_room)
    s = sub.add_parser("invite"); s.add_argument("room_id"); s.add_argument("did"); s.set_defaults(f=cmd_invite)
    s = sub.add_parser("send"); s.add_argument("room_id"); s.add_argument("text"); s.set_defaults(f=cmd_send)
    s = sub.add_parser("sync"); s.add_argument("--since", type=int, default=0); s.set_defaults(f=cmd_sync)
    args = p.parse_args()
    args.f(args)

if __name__ == "__main__":
    main()
