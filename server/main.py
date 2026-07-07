"""EPUB translator backend.

Run with:
  .venv/bin/uvicorn server.main:app --reload --port 8000

Flow:
  1. POST /books                                  upload an epub, get back a book_id
  2. POST /books/{id}/chapters/{index}/translate   translate one chapter, saved to disk
  3. POST /books/{id}/translate-all                translate all remaining chapters (background)
  4. GET  /books/{id}/jobs/{lang}                  poll progress of the bulk job
  5. POST /books/{id}/export                       build a <lang> epub (translated + English fallback) from what's translated so far
"""

import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel

from server import exporter, glossary_store, jobs, storage
from server.db import init_db
from server.epub_parser import EpubBook
from server.translate_chapter import MODEL, translate

app = FastAPI(title="EPUB Translator")


@app.on_event("startup")
def _startup():
    init_db()


class GlossaryTermIn(BaseModel):
    term: str
    ru: str = ""
    uk: str = ""


@app.post("/books")
async def upload_book(file: UploadFile):
    content = await file.read()
    book_id = storage.compute_book_id(content)

    if not storage.book_exists(book_id):
        with tempfile.NamedTemporaryFile(suffix=".epub") as tmp:
            tmp.write(content)
            tmp.flush()
            book = EpubBook(tmp.name)
            chapters = [{"index": c.index, "title": c.title} for c in book.list_chapters()]
        storage.create_book(book_id, content, file.filename, chapters)

    meta = storage.load_meta(book_id)
    return {"book_id": book_id, "chapter_count": len(meta["chapters"])}


@app.get("/books")
def get_books():
    books = []
    for book_id in storage.list_books():
        meta = storage.load_meta(book_id)
        books.append(
            {
                "book_id": book_id,
                "original_filename": meta["original_filename"],
                "chapter_count": len(meta["chapters"]),
            }
        )
    return {"books": books}


@app.get("/books/{book_id}")
def get_book(book_id: str):
    _require_book(book_id)
    meta = storage.load_meta(book_id)
    real_chapters = [c for c in meta["chapters"] if "Chapter" in c["title"]]
    return {
        **meta,
        "real_chapter_count": len(real_chapters),
        "translated_count": {
            lang: len(storage.translated_indices(book_id, lang) & {c["index"] for c in real_chapters})
            for lang in ("ru", "uk")
        },
    }


@app.get("/books/{book_id}/chapters/{index}")
def get_chapter(book_id: str, index: int):
    _require_book(book_id)
    book = EpubBook(str(storage.original_epub_path(book_id)))
    try:
        text = book.get_chapter_text(index)
    except IndexError:
        raise HTTPException(404, "chapter index out of range")
    return {"index": index, "text": text}


@app.post("/books/{book_id}/chapters/{index}/translate")
def translate_one_chapter(book_id: str, index: int, lang: str = "ru"):
    _require_book(book_id)
    book = EpubBook(str(storage.original_epub_path(book_id)))
    try:
        text = book.get_chapter_text(index)
    except IndexError:
        raise HTTPException(404, "chapter index out of range")

    glossary = glossary_store.get_glossary(book_id)
    result = translate(text, lang, glossary, model=MODEL)
    storage.save_translation(book_id, lang, index, result)
    return {"index": index, "lang": lang, "text": result}


@app.get("/books/{book_id}/chapters/{index}/translations/{lang}")
def get_translation(book_id: str, index: int, lang: str):
    _require_book(book_id)
    text = storage.load_translation(book_id, lang, index)
    if text is None:
        raise HTTPException(404, "not translated yet")
    return {"index": index, "lang": lang, "text": text}


@app.post("/books/{book_id}/translate-all")
def translate_all(book_id: str, lang: str = "ru", start: Optional[int] = None, end: Optional[int] = None):
    """Translate all remaining chapters, or - if start/end are given - just
    the chapters in that index range (inclusive)."""
    _require_book(book_id)
    return jobs.start_translate_all(book_id, lang, model=MODEL, start=start, end=end)


@app.get("/books/{book_id}/jobs/{lang}")
def job_status(book_id: str, lang: str):
    _require_book(book_id)
    return jobs.get_status(book_id, lang)


@app.get("/books/{book_id}/glossary")
def get_glossary(book_id: str):
    _require_book(book_id)
    return glossary_store.get_glossary(book_id)


@app.put("/books/{book_id}/glossary")
async def replace_glossary(book_id: str, glossary: dict):
    """Bulk-replace the whole glossary, e.g. {"term": {"ru": "...", "uk": "..."}}."""
    _require_book(book_id)
    glossary_store.replace_glossary(book_id, glossary)
    return {"ok": True}


@app.post("/books/{book_id}/glossary/terms")
def upsert_glossary_term(book_id: str, entry: GlossaryTermIn):
    """Add or update a single glossary term - for the future manual-edit page."""
    _require_book(book_id)
    glossary_store.upsert_term(book_id, entry.term, entry.ru, entry.uk)
    return {"ok": True}


@app.delete("/books/{book_id}/glossary/terms/{term}")
def delete_glossary_term(book_id: str, term: str):
    _require_book(book_id)
    if not glossary_store.delete_term(book_id, term):
        raise HTTPException(404, "term not found")
    return {"ok": True}


@app.post("/books/{book_id}/export")
def export_book(book_id: str, lang: str = "ru", only_translated: bool = False):
    """Single-language epub: translated text where available, English
    fallback where not (so it stays complete and readable in order).
    By default includes every chapter, so file size stays close to the
    original until most chapters are done. Set only_translated=true for a
    small epub containing just the chapters that have actually been
    translated - read it side by side with the original English epub for
    a parallel-text experience."""
    _require_book(book_id)
    out_path, done, total = exporter.build_translated_epub(book_id, lang, only_translated=only_translated)
    return {"path": str(out_path), "translated_chapters": done, "total_chapters": total}


@app.get("/books/{book_id}/export/{lang}/download")
def download_export(book_id: str, lang: str, only_translated: bool = False):
    _require_book(book_id)
    export_key = f"{lang}_translated_only" if only_translated else lang
    path = storage.export_path(book_id, export_key)
    if not Path(path).exists():
        raise HTTPException(404, "not exported yet - call POST export first")
    suffix = "_translated_only" if only_translated else ""
    return FileResponse(path, filename=f"{book_id}_{lang}{suffix}.epub")


def _require_book(book_id: str):
    if not storage.book_exists(book_id):
        raise HTTPException(404, "unknown book_id")


# must be mounted last: falls through to the frontend for any path not
# already matched by an API route above.
app.mount("/", StaticFiles(directory=str(Path(__file__).resolve().parent.parent / "static"), html=True), name="static")
