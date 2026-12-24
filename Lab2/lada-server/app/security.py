import hashlib

def hash_secret(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()