"""Minimal EPUB reader: list chapters and pull plaintext by index."""

import warnings
from dataclasses import dataclass

import ebooklib
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from ebooklib import epub

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


@dataclass
class Chapter:
    index: int
    id: str
    title: str


class EpubBook:
    def __init__(self, path: str):
        self._book = epub.read_epub(path, options={"ignore_ncx": True})
        self._chapters = self._build_chapter_list()

    def _build_chapter_list(self) -> list[Chapter]:
        chapters = []
        for index, (idref, _linear) in enumerate(self._book.spine):
            item = self._book.get_item_with_id(idref)
            if item is None or item.get_type() != ebooklib.ITEM_DOCUMENT:
                continue
            soup = BeautifulSoup(item.get_content(), "lxml")
            title_tag = soup.find(["h1", "h2", "title"])
            title = title_tag.get_text(strip=True) if title_tag else item.get_name()
            chapters.append(Chapter(index=len(chapters), id=idref, title=title))
        return chapters

    def list_chapters(self) -> list[Chapter]:
        """Returns [(index, title), ...] for every chapter in reading order."""
        return self._chapters

    def get_chapter_text(self, index: int) -> str:
        """Returns plaintext of the chapter at `index` (paragraphs joined by blank lines)."""
        if index < 0 or index >= len(self._chapters):
            raise IndexError(f"chapter index {index} out of range (0..{len(self._chapters) - 1})")

        chapter = self._chapters[index]
        item = self._book.get_item_with_id(chapter.id)
        soup = BeautifulSoup(item.get_content(), "lxml")

        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        paragraphs = [p for p in paragraphs if p]
        return "\n\n".join(paragraphs)


if __name__ == "__main__":
    import sys

    book = EpubBook(sys.argv[1] if len(sys.argv) > 1 else "epub/circle_of_inventability.epub")
    chapters = book.list_chapters()
    print(f"{len(chapters)} chapters found\n")
    for ch in chapters[:5]:
        print(f"[{ch.index}] {ch.title}")

    print("\n--- chapter 2 text preview ---")
    print(book.get_chapter_text(2)[:500])
