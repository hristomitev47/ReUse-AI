"""Удостоверено криптиране AES-256-GCM (AEAD — не CBC, затова няма padding oracle) и blind index.

Текст в базата:  enc:v1:<nonce_b64>:<ciphertext+tag_b64>
Файлове:         b"RAIF1" + nonce(12) + ciphertext+tag
Всеки запис е обвързан (AAD) с мястото си, така че шифротекст не може да се премести в друга колона/файл.
Ключовете идват САМО от средата / backend-python/.env; без тях нищо не се записва в чист вид — вдига се грешка.
"""
import base64
import binascii
import hashlib
import hmac
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings

PREFIX = "enc:v1:"
FILE_MAGIC = b"RAIF1"
NONCE_BYTES = 12


class CryptoError(Exception):
    pass


def decode_key(value: str, name: str) -> bytes:
    """32 случайни байта в base64 (urlsafe или стандартен)."""
    try:
        key = base64.urlsafe_b64decode(value.strip().replace("+", "-").replace("/", "_") + "==")
    except (binascii.Error, ValueError):
        key = b""
    if len(key) != 32 or len(set(key)) < 8:
        raise CryptoError(f"{name} липсва или е слаб. Пусни: python scripts/make_env.py (добавя случайни ключове в .env).")
    return key


def _data_key() -> bytes:
    return decode_key(get_settings().data_encryption_key.get_secret_value(), "DATA_ENCRYPTION_KEY")


def encrypt_bytes(data: bytes, aad: str, key: bytes | None = None) -> bytes:
    nonce = secrets.token_bytes(NONCE_BYTES)  # нов за всяко криптиране
    return nonce + AESGCM(key or _data_key()).encrypt(nonce, data, aad.encode())


def decrypt_bytes(blob: bytes, aad: str, key: bytes | None = None) -> bytes:
    try:
        return AESGCM(key or _data_key()).decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], aad.encode())
    except (InvalidTag, ValueError) as e:
        raise CryptoError("Данните са променени или ключът е грешен.") from e


def encrypt_text(value: str, context: str) -> str:
    blob = encrypt_bytes(value.encode("utf-8"), context)
    b64 = lambda b: base64.b64encode(b).decode()
    return f"{PREFIX}{b64(blob[:NONCE_BYTES])}:{b64(blob[NONCE_BYTES:])}"


def decrypt_text(stored: str, context: str) -> str:
    if not stored.startswith(PREFIX):
        raise CryptoError("Стойността не е в криптиран формат.")
    try:
        nonce, ciphertext = (base64.b64decode(part, validate=True) for part in stored[len(PREFIX):].split(":"))
    except (binascii.Error, ValueError) as e:
        raise CryptoError("Повреден шифротекст.") from e
    return decrypt_bytes(nonce + ciphertext, context).decode("utf-8")


def encrypt_file(data: bytes, name: str) -> bytes:
    return FILE_MAGIC + encrypt_bytes(data, f"file:{name}")


def decrypt_file(blob: bytes, name: str) -> bytes:
    if not blob.startswith(FILE_MAGIC):
        raise CryptoError("Файлът не е в криптиран формат.")
    return decrypt_bytes(blob[len(FILE_MAGIC):], f"file:{name}")


def blind_index(email: str) -> str:
    """HMAC-SHA256 на нормализирания имейл: точно търсене и уникалност без чист текст в базата."""
    key = decode_key(get_settings().blind_index_key.get_secret_value(), "BLIND_INDEX_KEY")
    return hmac.new(key, email.strip().lower().encode("utf-8"), hashlib.sha256).hexdigest()
