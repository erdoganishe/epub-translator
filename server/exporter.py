"""Build a single-language EPUB from whatever chapters have been
translated so far: translated text where available, original English as
a fallback where not (so the book stays complete and readable in order).

For side-by-side reading, open this alongside the original English epub
as two separate books - this file intentionally does not mix both
languages within one chapter.
"""

from pathlib import Path

from ebooklib import epub

from server import storage
from server.epub_parser import EpubBook

LANG_LABELS = {"ru": "Русский", "uk": "Українська"}


def _paragraphs_html(text: str) -> str:
    return "".join(f"<p>{p}</p>" for p in text.split("\n\n") if p.strip())


def build_translated_epub(book_id: str, lang: str, only_translated: bool = False):
    meta = storage.load_meta(book_id)
    source = EpubBook(str(storage.original_epub_path(book_id)))
    translated = storage.translated_indices(book_id, lang)
    lang_label = LANG_LABELS.get(lang, lang)

    out = epub.EpubBook()
    out.set_identifier(f"{book_id}-{lang}")
    title_suffix = lang_label + (", translated chapters only" if only_translated else "")
    out.set_title(f"{meta['original_filename']} ({title_suffix})")
    out.set_language(lang)

    spine = ["nav"]
    toc = []

    for chapter in meta["chapters"]:
        index = chapter["index"]
        title = chapter["title"]
        is_real_chapter = "Chapter" in title

        if only_translated and is_real_chapter and index not in translated:
            continue  # skip untranslated chapters entirely

        translation = storage.load_translation(book_id, lang, index) if is_real_chapter else None
        text = translation or source.get_chapter_text(index)
        if not text.strip():
            continue  # cover/image-only pages have no text to show

        html = f"<h1>{title}</h1>{_paragraphs_html(text)}"

        item = epub.EpubHtml(title=title, file_name=f"chap_{index:04d}.xhtml", lang=lang if translation else "en")
        item.content = html
        out.add_item(item)
        spine.append(item)
        toc.append(item)

    out.toc = toc
    out.add_item(epub.EpubNcx())
    out.add_item(epub.EpubNav())
    out.spine = spine

    suffix = "_translated_only" if only_translated else ""
    out_path = storage.export_path(book_id, f"{lang}{suffix}")
    epub.write_epub(out_path, out)

    return out_path, len(translated), len(meta["chapters"])
