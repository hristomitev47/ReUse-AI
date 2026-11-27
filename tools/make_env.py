"""Creates backend-python/.env from .env.example with a random JWT_SECRET."""
import pathlib
import secrets

back = pathlib.Path(__file__).resolve().parent.parent / "backend-python"
lines = (back / ".env.example").read_text(encoding="utf-8").splitlines()
out = [("JWT_SECRET=" + secrets.token_urlsafe(48)) if ln.startswith("JWT_SECRET=") else ln for ln in lines]
(back / ".env").write_text("\n".join(out) + "\n", encoding="utf-8")
print("created", back / ".env")
