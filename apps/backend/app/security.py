import hashlib
import secrets


def generate_api_key() -> str:
    return "cs_" + secrets.token_urlsafe(32)


def hash_key(key: str) -> str:
    # API keys are high-entropy random tokens, so a fast hash is appropriate (no password KDF needed).
    return hashlib.sha256(key.encode()).hexdigest()
