"""Smoke-тест: полный цикл двух клиентов (register → verify → discover → room → send → sync)."""
import subprocess, sys, time, os, signal, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["BH_DB"] = tempfile.mktemp(suffix=".db")
os.environ["BH_DEV"] = "1"

import uvicorn
from server.main import app
import threading, requests

PORT = 8917
BASE = f"http://127.0.0.1:{PORT}"

def start_server():
    t = threading.Thread(target=lambda: uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning"), daemon=True)
    t.start()
    for _ in range(50):
        try:
            requests.get(BASE + "/bootstrap", timeout=1); return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("server not up")

def register(phone):
    import secrets, base64
    pub = base64.b64encode(secrets.token_bytes(32)).decode()
    did = "bh:1:" + pub
    r = requests.post(BASE + "/auth/otp/request", json={"phone_number": phone, "did": did, "device_pubkey": pub})
    otp = r.json()["dev_otp"]
    r = requests.post(BASE + "/auth/otp/verify", json={"did": did, "device_pubkey": pub, "otp": otp})
    return {"did": did, **r.json()}

def auth(c):
    return {"Authorization": "Bearer " + c["access_token"]}

def disc_hash(phone, salt):
    import hmac as _h, hashlib as _sh
    return _h.new(salt.encode(), phone.strip().encode(), _sh.sha256).hexdigest()

def main():
    start_server()
    salt = requests.get(BASE + "/bootstrap").json()["disc_salt"]
    A = register("+79990001122")
    B = register("+79990003344")
    print("A did:", A["did"][:20], "| B did:", B["did"][:20])

    # профиль
    requests.patch(BASE + "/me", json={"display_name": "Алиса", "discoverable": True}, headers=auth(A))

    # дискавери: B ищет номер A
    hA = disc_hash("+79990001122", salt)
    r = requests.post(BASE + "/contacts/lookup", json={"phone_hashes": [hA]}, headers=auth(B)).json()
    hit = [x for x in r["results"] if x["present"]]
    assert hit, "дискавери не нашёл пользователя A"
    print("дискавери: A найдена по номеру ->", hit[0]["did"][:20])

    # комната: A создаёт, приглашает B
    room = requests.post(BASE + "/rooms", json={"title": "smoke", "members": []}, headers=auth(A)).json()
    requests.post(BASE + f"/rooms/{room['room_id']}/members", json={"add": [B["did"]]}, headers=auth(A))
    print("комната:", room["room_id"][:8], "| участники: A + B")

    # сообщение A -> B (конверт, demo-plaintext)
    env = {"msg_id": "m1", "ciphertext": "demo:0qGvTGVzdA==", "kind": "app", "mls_epoch": 0, "meta": {}}
    r = requests.post(BASE + f"/rooms/{room['room_id']}/send", json=env, headers=auth(A))
    assert r.json().get("ack"), "send не подтвердился"

    # B получает через sync
    r = requests.get(BASE + "/sync?since=0", headers=auth(B)).json()
    msgs = [e for e in r["events"] if e["type"] == "msg.new"]
    assert msgs, "sync не вернул сообщение"
    print("B получил сообщение через sync:", msgs[0]["msg"]["msg_id"])

    # не-участник не может читать события комнаты
    C = register("+79990005566")
    r = requests.get(BASE + "/sync?since=0", headers=auth(C)).json()
    assert not any(e["type"] == "msg.new" for e in r["events"]), "утечка событий чужой комнаты!"
    print("изоляция комнат: OK")

    print("\nSMOKE TEST PASSED")

if __name__ == "__main__":
    main()
