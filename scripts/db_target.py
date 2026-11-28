"""Дали DATABASE_URL (средата, после backend-python/.env) сочи към този компютър.

Изход: 0 = локална база, 10 = облачна/отдалечена (start-backend.bat не пуска локален PostgreSQL).
Никога не отпечатва потребител, парола или пълен адрес.
"""
import sys
from pathlib import Path
from urllib.parse import urlsplit

LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1"}
REMOTE = 10


def is_local(url: str) -> bool:
    return (urlsplit(url).hostname or "") in LOCAL_HOSTS


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend-python"))
    from app.config import Settings  # същото четене на .env като приложението

    url = Settings().database_url
    if is_local(url):
        return 0
    domain = ".".join((urlsplit(url).hostname or "").split(".")[-2:])
    print(f"[*] DATABASE_URL is a cloud database (*.{domain}) - local PostgreSQL is not started.")
    return REMOTE


if __name__ == "__main__":
    sys.exit(main())
