"""Почистване на текст от потребители и от AI: без NUL/контролни символи и без обръщане на посоката (bidi)."""
import unicodedata

_BIDI_OVERRIDES = frozenset(map(chr, [*range(0x202A, 0x202F), *range(0x2066, 0x206A)]))


def clean_text(value: str, *, multiline: bool = False) -> str:
    """Линейно (без регулярни изрази). В едноредови полета новите редове стават интервали."""
    out = []
    for ch in value:
        if ch in "\n\t" and multiline:
            out.append(ch)
        elif ch in "\n\r\t":
            if not multiline:
                out.append(" ")
        elif unicodedata.category(ch) not in ("Cc", "Cs") and ch not in _BIDI_OVERRIDES:
            out.append(ch)
    return "".join(out).strip()


def like_pattern(term: str, max_len: int = 60) -> str | None:
    """Готов ILIKE шаблон (ползвай с escape='\\\\'); % и _ от потребителя се търсят буквално."""
    term = clean_text(term)[:max_len]
    if not term:
        return None
    term = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{term}%"
