"""AES-GCM encryption for stored CalDAV passwords (phase 3a).

Workspace secrets are read-only at runtime, so a password entered in the UI
cannot be written there; it is stored in Postgres as an AES-GCM token instead.
The key comes from the ``CALDAV_CREDENTIAL_KEY`` setting (local `.env` wins,
else the workspace secret of the same name) and never touches the database.
"""

import base64
import binascii
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from env.caldav import env

_NONCE_BYTES = 12
_KEY_BYTES = 32


class CredentialKeyMissingError(RuntimeError):
    """Raised when CALDAV_CREDENTIAL_KEY is unset or not a base64 32-byte key."""


def credential_key() -> bytes:
    """The encryption key, read at call time so tests can swap the setting."""
    raw = env.caldav_credential_key
    if raw is None or raw.strip() == "":
        raise CredentialKeyMissingError("CALDAV_CREDENTIAL_KEY is not configured")
    try:
        key = base64.b64decode(raw.strip())
    except binascii.Error as cause:
        raise CredentialKeyMissingError("CALDAV_CREDENTIAL_KEY is not valid base64") from cause
    if len(key) != _KEY_BYTES:
        raise CredentialKeyMissingError("CALDAV_CREDENTIAL_KEY must decode to 32 bytes")
    return key


def encrypt_secret(plaintext: str, key: bytes) -> str:
    """Encrypt with a fresh random nonce; the token is base64(nonce ‖ ciphertext)."""
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(token: str, key: bytes) -> str:
    raw = base64.b64decode(token)
    nonce, ciphertext = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
    return AESGCM(key).decrypt(nonce, ciphertext, None).decode("utf-8")
