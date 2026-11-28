"""Проверка и пре-кодиране на качени снимки.

Файлът се разпознава по магически байтове, декодира се от Pillow само с очаквания декодер и се записва НАНОВО:
без EXIF/GPS/XMP, смален до 1280 px. Така скрито съдържание (полиглот файлове) не преживява.
"""
import io

from PIL import Image, ImageEnhance, ImageOps, ImageStat, UnidentifiedImageError

MAX_SIDE = 1280
MAX_PIXELS = 40_000_000  # защита срещу "decompression bomb"
QUALITY = 82
# Копието за AI: малко по-голямо (дребни надписи) и изсветлено, ако снимката е тъмна. Не се записва.
AI_MAX_SIDE = 1536
AI_QUALITY = 88
DARK_BRIGHTNESS = 70  # средна яркост 0-255


class InvalidImage(Exception):
    pass


def sniff_format(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def image_for_ai(data: bytes) -> tuple[bytes, str]:
    """(байтове, mime) за разпознаването: от оригинала, без метаданни; тъмните снимки се изсветляват."""
    clean, _, _ = process_image(data, max_side=AI_MAX_SIDE, quality=AI_QUALITY)
    with Image.open(io.BytesIO(clean)) as source:
        img = source.convert("RGBA")
    flat = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img).convert("RGB")
    brightness = ImageStat.Stat(flat.convert("L")).mean[0]
    if brightness < DARK_BRIGHTNESS:
        flat = ImageEnhance.Brightness(flat).enhance(min(2.5, 100 / max(brightness, 1)))
    out = io.BytesIO()
    flat.save(out, "JPEG", quality=AI_QUALITY, optimize=True)
    return out.getvalue(), "image/jpeg"


def process_image(data: bytes, max_side: int = MAX_SIDE, quality: int = QUALITY) -> tuple[bytes, str, str]:
    """Връща (нови байтове, mime, разширение)."""
    fmt = sniff_format(data)
    if fmt is None:
        raise InvalidImage("unknown signature")
    try:
        with Image.open(io.BytesIO(data), formats=[fmt]) as source:
            if source.width * source.height > MAX_PIXELS:
                raise InvalidImage("too many pixels")
            source.load()
            img = ImageOps.exif_transpose(source)  # прилага ориентацията ПРЕДИ да махнем метаданните
            has_alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
            img = img.convert("RGBA" if has_alpha else "RGB")
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            img.info = {}  # EXIF, XMP, ICC, коментари
            out = io.BytesIO()
            if has_alpha:
                img.save(out, "WEBP", quality=quality)
                return out.getvalue(), "image/webp", "webp"
            img.save(out, "JPEG", quality=quality, optimize=True)
            return out.getvalue(), "image/jpeg", "jpg"
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as e:
        raise InvalidImage("cannot decode") from e
