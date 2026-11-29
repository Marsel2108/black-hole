"""Demo-E2EE слой: PyNaCl, если установлен; иначе прозрачная деградация (не безопасно)."""
import base64, os
try:
    from nacl.secret import SecretBox
    from nacl.public import PrivateKey, PublicKey, Box
    HAVE_NACL = True
except ImportError:
    HAVE_NACL = False

def gen_key() -> str:
    return base64.b32encode(os.urandom(32)).decode().rstrip("=")

def encrypt(key_b32: str, plaintext: bytes) -> str:
    if HAVE_NACL:
        key = base64.b32decode(key_b32 + "=" * (-len(key_b32) % 8))
        box = SecretBox(key)
        return "sb:" + base64.b64encode(box.encrypt(plaintext)).decode()
    return "demo:" + base64.b64encode(plaintext).decode()   # НЕ безопасно

def decrypt(token: str) -> bytes:
    if token.startswith("sb:"):
        raw = base64.b64decode(token[3:])
        key = None  # расшифровка требует ключа — см. decrypt_with
        raise ValueError("use decrypt_with")
    if token.startswith("demo:"):
        return base64.b64decode(token[5:])
    raise ValueError("unknown scheme")

def decrypt_with(key_b32: str, token: str) -> bytes:
    if token.startswith("sb:"):
        key = base64.b32decode(key_b32 + "=" * (-len(key_b32) % 8))
        return SecretBox(key).decrypt(base64.b64decode(token[3:]))
    if token.startswith("demo:"):
        return base64.b64decode(token[5:])
    raise ValueError("unknown scheme")
