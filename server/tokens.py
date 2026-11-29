"""HMAC-токены для прототипа (прод: JWT с Ed25519-подписью)."""
import os, hmac, hashlib, base64, json, time

SECRET = os.environ.get("BH_SECRET", "dev-secret-change-me")

def _b64(b): return base64.urlsafe_b64encode(b).decode().rstrip("=")
def _unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def _sign(payload: dict) -> str:
    body = _b64(json.dumps(payload).encode())
    sig = _b64(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"

def verify(token: str):
    try:
        body, sig = token.split(".")
        good = _b64(hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        payload = json.loads(_unb64(body))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None

def issue(did: str, device_id: str, typ: str = "access", ttl: int = 3600):
    return _sign({"did": did, "device_id": device_id, "typ": typ,
                  "iat": int(time.time()), "exp": int(time.time()) + ttl})

def issue_pair(did: str, device_id: str):
    return (issue(did, device_id, "access", 3600),
            issue(did, device_id, "refresh", 30 * 86400))
