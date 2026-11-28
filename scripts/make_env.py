"""Creates backend-python/.env (first run) and ADDS any missing random secrets. Existing values are never changed.

KEEP A COPY of DATA_ENCRYPTION_KEY, BLIND_INDEX_KEY and BACKUP_ENCRYPTION_KEY somewhere safe:
without them the encrypted data and backups cannot be recovered.
"""
import base64
import pathlib
import secrets

back = pathlib.Path(__file__).resolve().parent.parent / "backend-python"
env = back / ".env"


def aes_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


GENERATED = {
    "JWT_SECRET": lambda: secrets.token_urlsafe(48),
    "DATA_ENCRYPTION_KEY": aes_key,
    "BLIND_INDEX_KEY": aes_key,
    "BACKUP_ENCRYPTION_KEY": aes_key,
}

created = not env.exists()
lines = (back / ".env.example" if created else env).read_text(encoding="utf-8-sig").splitlines()
values = {ln.split("=", 1)[0]: ln.split("=", 1)[1].strip() for ln in lines if "=" in ln and not ln.startswith("#")}
added = []
for name, generate in GENERATED.items():
    current = values.get(name, "")
    if current and not (created and name == "JWT_SECRET"):
        continue
    new_line = f"{name}={generate()}"
    for i, line in enumerate(lines):
        if line.startswith(name + "="):
            lines[i] = new_line
            break
    else:
        lines.append(new_line)
    added.append(name)
if created or added:
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(("created " if created else "updated ") + str(env) + (": added " + ", ".join(added) if added else ""))
