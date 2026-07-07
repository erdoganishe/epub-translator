"""Filesystem-backed storage for books, chapters and translations.
The glossary itself lives in Postgres (see glossary_store.py), so a future
page can edit individual terms.

Layout:
  data/books/{book_id}/
    original.epub
    meta.json                 {"book_id", "original_filename", "chapters": [...]}
    translations/{lang}/{index}.txt
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "books"


def book_dir(book_id: str) -> Path:
    return DATA_DIR / book_id


def compute_book_id(content: bytes) -> str:
    return hashlib.md5(content).hexdigest()[:12]


def book_exists(book_id: str) -> bool:
    return book_dir(book_id).exists()


def create_book(book_id: str, epub_bytes: bytes, original_filename: str, chapters: list[dict]) -> None:
    d = book_dir(book_id)
    (d / "translations").mkdir(parents=True, exist_ok=True)
    (d / "original.epub").write_bytes(epub_bytes)

    meta = {"book_id": book_id, "original_filename": original_filename, "chapters": chapters}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def load_meta(book_id: str) -> dict:
    return json.loads((book_dir(book_id) / "meta.json").read_text(encoding="utf-8"))


def list_books() -> list[str]:
    if not DATA_DIR.exists():
        return []
    return sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())


def translation_path(book_id: str, lang: str, index: int) -> Path:
    return book_dir(book_id) / "translations" / lang / f"{index:04d}.txt"


def save_translation(book_id: str, lang: str, index: int, text: str) -> None:
    path = translation_path(book_id, lang, index)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load_translation(book_id: str, lang: str, index: int) -> str | None:
    path = translation_path(book_id, lang, index)
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def translated_indices(book_id: str, lang: str) -> set[int]:
    d = book_dir(book_id) / "translations" / lang
    if not d.exists():
        return set()
    return {int(p.stem) for p in d.glob("*.txt")}


def original_epub_path(book_id: str) -> Path:
    return book_dir(book_id) / "original.epub"


def export_path(book_id: str, lang: str) -> Path:
    d = book_dir(book_id) / "exports"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{lang}.epub"
