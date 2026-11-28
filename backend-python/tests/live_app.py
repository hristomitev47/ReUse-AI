"""Приложението за теста с истински uvicorn: AI доставчикът е заменен с бавен фалшив (3 s)."""
import json
import time

from app import ai
from app.main import app  # noqa: F401  (uvicorn го зарежда оттук)


def _slow_fake(*_):
    time.sleep(3)
    return json.dumps({"title": "x", "repairability": 5})


ai._call = _slow_fake
