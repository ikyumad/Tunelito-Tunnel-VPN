"""Internacionalização do Tunelito: 20 idiomas em locales/<code>.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _resource_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


BASE_DIR = _resource_dir()
LOCALES_DIR = BASE_DIR / "locales"
FLAGS_DIR = BASE_DIR / "assets" / "flags"
DEFAULT_LANG = "pt_BR"

LANGUAGES = [
    {"code": "pt_BR", "name": "Português (Brasil)", "flag": "pt_BR", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "en", "name": "English", "flag": "en", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "zh_CN", "name": "简体中文", "flag": "zh_CN", "font": "Microsoft YaHei UI", "log_font": "Microsoft YaHei UI"},
    {"code": "hi", "name": "हिन्दी", "flag": "hi", "font": "Nirmala UI", "log_font": "Nirmala UI"},
    {"code": "es", "name": "Español", "flag": "es", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "fr", "name": "Français", "flag": "fr", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "ar", "name": "العربية", "flag": "ar", "font": "Segoe UI", "log_font": "Segoe UI"},
    {"code": "bn", "name": "বাংলা", "flag": "bn", "font": "Nirmala UI", "log_font": "Nirmala UI"},
    {"code": "ru", "name": "Русский", "flag": "ru", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "ur", "name": "اردو", "flag": "ur", "font": "Segoe UI", "log_font": "Segoe UI"},
    {"code": "id", "name": "Bahasa Indonesia", "flag": "id", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "de", "name": "Deutsch", "flag": "de", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "ja", "name": "日本語", "flag": "ja", "font": "Yu Gothic UI", "log_font": "Yu Gothic UI"},
    {"code": "sw", "name": "Kiswahili", "flag": "sw", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "tr", "name": "Türkçe", "flag": "tr", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "vi", "name": "Tiếng Việt", "flag": "vi", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "ko", "name": "한국어", "flag": "ko", "font": "Malgun Gothic", "log_font": "Malgun Gothic"},
    {"code": "it", "name": "Italiano", "flag": "it", "font": "Segoe UI", "log_font": "Consolas"},
    {"code": "fa", "name": "فارسی", "flag": "fa", "font": "Segoe UI", "log_font": "Segoe UI"},
    {"code": "th", "name": "ไทย", "flag": "th", "font": "Leelawadee UI", "log_font": "Leelawadee UI"},
]
LANG_BY_CODE = {lang["code"]: lang for lang in LANGUAGES}


class Translator:
    def __init__(self, lang: str = DEFAULT_LANG) -> None:
        self._cache: dict[str, dict] = {}
        self.lang = DEFAULT_LANG
        self._base: dict = {}
        self._cur: dict = {}
        self.set_language(lang)

    def _load(self, code: str) -> dict:
        if code not in self._cache:
            path = LOCALES_DIR / f"{code}.json"
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self._cache[code] = data if isinstance(data, dict) else {}
            except Exception:
                self._cache[code] = {}
        return self._cache[code]

    def set_language(self, code: str) -> None:
        if code not in LANG_BY_CODE:
            code = DEFAULT_LANG
        self.lang = code
        self._base = self._load(DEFAULT_LANG)
        self._cur = self._load(code)

    def t(self, key: str, **kwargs) -> str:
        text = self._cur.get(key)
        if text is None:
            text = self._base.get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text
