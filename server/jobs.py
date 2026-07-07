"""In-memory background job tracker for bulk chapter translation.

Single-process, single-user tool: state lives in memory and resets on
server restart. Already-saved translations on disk are unaffected.
"""

from __future__ import annotations

import threading

from server import glossary_store, storage
from server.translate_chapter import translate

_jobs: dict[tuple[str, str], dict] = {}
_lock = threading.Lock()


def get_status(book_id: str, lang: str) -> dict:
    with _lock:
        return dict(_jobs.get((book_id, lang), {"running": False, "done": 0, "total": 0, "error": None}))


def start_translate_all(
    book_id: str, lang: str, model: str, start: int | None = None, end: int | None = None
) -> dict:
    key = (book_id, lang)
    with _lock:
        existing = _jobs.get(key)
        if existing and existing.get("running"):
            return dict(existing)

    meta = storage.load_meta(book_id)
    real_chapters = [c for c in meta["chapters"] if "Chapter" in c["title"]]
    if start is not None:
        real_chapters = [c for c in real_chapters if c["index"] >= start]
    if end is not None:
        real_chapters = [c for c in real_chapters if c["index"] <= end]

    already_done = storage.translated_indices(book_id, lang) & {c["index"] for c in real_chapters}
    pending = [c["index"] for c in real_chapters if c["index"] not in already_done]

    with _lock:
        _jobs[key] = {
            "running": True,
            "done": len(already_done),
            "total": len(real_chapters),
            "error": None,
        }

    thread = threading.Thread(target=_run_job, args=(book_id, lang, model, pending), daemon=True)
    thread.start()

    return get_status(book_id, lang)


def _run_job(book_id: str, lang: str, model: str, pending_indices: list[int]) -> None:
    from server.epub_parser import EpubBook

    key = (book_id, lang)
    book = EpubBook(str(storage.original_epub_path(book_id)))
    glossary = glossary_store.get_glossary(book_id)

    for index in pending_indices:
        try:
            text = book.get_chapter_text(index)
            result = translate(text, lang, glossary, model=model)
            storage.save_translation(book_id, lang, index, result)
            with _lock:
                _jobs[key]["done"] += 1
        except Exception as e:
            with _lock:
                _jobs[key]["error"] = f"chapter {index}: {e}"
                _jobs[key]["running"] = False
            return

    with _lock:
        _jobs[key]["running"] = False
