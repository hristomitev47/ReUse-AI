"""Стартиране на API-то с укрепените настройки на uvicorn: python -m app.serve

proxy_headers=False   — uvicorn по подразбиране вярва на X-Forwarded-For от 127.0.0.1; тук това е изключено,
                        а доверието се настройва само чрез TRUSTED_PROXIES (виж ratelimit.client_ip).
ws="none"             — WebSocket протоколът е изключен.
limit_concurrency     — над този брой връзки се връща 503 (защита от претоварване).
timeout_keep_alive    — неактивните връзки се затварят бързо.
http="h11"            — строг HTTP/1.1 парсер (срещу request smuggling). HTTP/2 не се поддържа изобщо.
"""
import os

import uvicorn

OPTIONS = {
    "proxy_headers": False,
    "server_header": False,
    "ws": "none",
    "http": "h11",
    "limit_concurrency": 64,
    "backlog": 128,
    "timeout_keep_alive": 5,
    "h11_max_incomplete_event_size": 16 * 1024,
    "timeout_graceful_shutdown": 30,
}


def main(app: str = "app.main:app") -> None:
    # Само локално: емулаторът стига до 127.0.0.1 чрез 10.0.2.2 / adb reverse. Промени с API_HOST при нужда.
    uvicorn.run(app, host=os.environ.get("API_HOST", "127.0.0.1"), port=int(os.environ.get("API_PORT", "8000")), **OPTIONS)


if __name__ == "__main__":
    main()
