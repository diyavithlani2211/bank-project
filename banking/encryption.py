
import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def get_fernet():
    key = settings.FIELD_ENCRYPTION_KEY.encode()
    return Fernet(key)


def encrypt_value(value):
    if not value:
        return value

    return get_fernet().encrypt(
        value.encode()
    ).decode()


def decrypt_value(value):
    if not value:
        return value

    # Existing plaintext values ko temporarily support karega.
    if not value.startswith("gAAAA"):
        return value

    try:
        return get_fernet().decrypt(
            value.encode()
        ).decode()
    except InvalidToken:
        raise ValueError(
            "Decryption failed. Please check your encryption key."
        )


def hash_value(value):
    if not value:
        return ""

    hash_key = hashlib.sha256(
        settings.FIELD_ENCRYPTION_KEY.encode()
    ).digest()

    return hmac.new(
        hash_key,
        value.encode(),
        hashlib.sha256
    ).hexdigest()
