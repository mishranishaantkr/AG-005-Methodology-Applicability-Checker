"""Prefecture -> region classification (AG-005, Section 6, Note 2)."""

from __future__ import annotations

REGIONS = {
    "Hokkaido": ["Hokkaido"],
    "Tohoku": ["Aomori", "Iwate", "Miyagi", "Akita", "Yamagata", "Fukushima"],
    "Hokuriku": ["Niigata", "Toyama", "Ishikawa", "Fukui"],
    "Kanto": ["Ibaraki", "Tochigi", "Gunma", "Saitama", "Chiba", "Tokyo", "Kanagawa",
              "Yamanashi", "Nagano", "Shizuoka"],
    "Tokai/Kinki": ["Gifu", "Aichi", "Mie", "Shiga", "Kyoto", "Osaka", "Hyogo", "Nara", "Wakayama"],
    "Chugoku/Shikoku": ["Tottori", "Shimane", "Okayama", "Hiroshima", "Yamaguchi", "Tokushima",
                        "Kagawa", "Ehime", "Kochi"],
    "Kyushu/Okinawa": ["Fukuoka", "Saga", "Nagasaki", "Kumamoto", "Oita", "Miyazaki",
                       "Kagoshima", "Okinawa"],
}

_PREF_TO_REGION = {p.lower(): r for r, ps in REGIONS.items() for p in ps}
_CANONICAL = {p.lower(): p for ps in REGIONS.values() for p in ps}
_MACRON = str.maketrans({"ō": "o", "ū": "u", "Ō": "o", "Ū": "u"})


def _norm(name: str) -> str:
    s = name.strip().lower().translate(_MACRON)
    for suffix in (" prefecture", " metropolis", "-ken", "-fu", "-to", "-do"):
        if s.endswith(suffix) and s[: -len(suffix)] in _PREF_TO_REGION:
            return s[: -len(suffix)]
    return s


def lookup(prefecture: str):
    """Return (canonical_name, region) or (None, None) if not a Japanese prefecture."""
    key = _norm(prefecture or "")
    if key in _PREF_TO_REGION:
        return _CANONICAL[key], _PREF_TO_REGION[key]
    return None, None
