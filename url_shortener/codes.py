import secrets
import string

ALPHABET = string.ascii_letters + string.digits
RESERVED_CODES = {"health", "docs", "redoc", "shorten", "links", "openapi.json"}


def generate_short_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(6))
