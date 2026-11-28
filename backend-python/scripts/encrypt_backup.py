"""Криптиране на архиви на базата с AES-256-GCM. Ключ: BACKUP_ENCRYPTION_KEY (средата или backend-python/.env).

    python scripts/encrypt_backup.py decrypt backups/reuse_ai_....sql.enc out.sql     (за преглед/ръчно възстановяване)
    python scripts/encrypt_backup.py encrypt plain.sql plain.sql.enc                  (за стари некриптирани архиви)

Формат: b"RAIBK1" + nonce(12) + ciphertext+tag. Всяка промяна на файла се открива при декриптиране.
"""
import base64
import binascii
import os
import secrets
import sys
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"RAIBK1"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class BackupCryptoError(Exception):
    pass


def load_key() -> bytes:
    value = os.environ.get("BACKUP_ENCRYPTION_KEY", "")
    if not value and ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("BACKUP_ENCRYPTION_KEY="):
                value = line.split("=", 1)[1]
    try:
        key = base64.urlsafe_b64decode(value.strip() + "==")
    except (binascii.Error, ValueError):
        key = b""
    if len(key) != 32:
        raise BackupCryptoError("BACKUP_ENCRYPTION_KEY липсва или е невалиден. Пусни: python scripts/make_env.py")
    return key


def encrypt(data: bytes) -> bytes:
    nonce = secrets.token_bytes(12)
    return MAGIC + nonce + AESGCM(load_key()).encrypt(nonce, data, MAGIC)


def decrypt(blob: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        raise BackupCryptoError("Файлът не е криптиран архив на ReUse AI.")
    nonce, body = blob[len(MAGIC):len(MAGIC) + 12], blob[len(MAGIC) + 12:]
    try:
        return AESGCM(load_key()).decrypt(nonce, body, MAGIC)
    except (InvalidTag, ValueError) as e:
        raise BackupCryptoError("Архивът е повреден/променен или ключът е грешен.") from e


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] not in ("encrypt", "decrypt"):
        print(__doc__)
        return 2
    action, source, target = argv[0], Path(argv[1]), Path(argv[2])
    try:
        if target.exists():
            raise BackupCryptoError(f"{target} вече съществува.")
        target.write_bytes((encrypt if action == "encrypt" else decrypt)(source.read_bytes()))
    except (BackupCryptoError, OSError) as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1
    print(f"[OK] {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
