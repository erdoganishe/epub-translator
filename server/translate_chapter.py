"""Translate a single chapter's plaintext via the local LM Studio model,
using the glossary to keep names/terms consistent.
"""

import json
import sys
from pathlib import Path

from server.epub_parser import EpubBook
from server.llm_client import chat

ROOT = Path(__file__).resolve().parent.parent
MODEL = "qwen/qwen3-30b-a3b-2507"

LANG_NAMES = {"ru": "Russian", "uk": "Ukrainian"}


def relevant_glossary_entries(text: str, glossary: dict, lang: str) -> list[str]:
    lines = []
    for term, translations in glossary.items():
        if term in text:
            lines.append(f"{term} -> {translations[lang]}")
    return lines


def build_system_prompt(lang: str, glossary_lines: list[str]) -> str:
    lang_name = LANG_NAMES[lang]
    glossary_block = "\n".join(glossary_lines) if glossary_lines else "(none)"
    return (
        f"You are a professional literary translator. Translate the user's text "
        f"from English to {lang_name}.\n\n"
        f"Rules:\n"
        f"- Translate every paragraph faithfully and completely; do not summarize, skip, or merge paragraphs.\n"
        f"- Preserve the paragraph breaks exactly as in the source (one blank line between paragraphs).\n"
        f"- Use these exact renderings for names/terms whenever they appear, for consistency across chapters:\n"
        f"{glossary_block}\n"
        f"- Keep short French interjections/phrases (e.g. Mon Dieu, Merci, Ça va) in French, as the source does.\n"
        f"- Output ONLY the translated text. No notes, no explanations, no reasoning, no original text."
    )


def translate(text: str, lang: str, glossary: dict, model: str = MODEL) -> str:
    glossary_lines = relevant_glossary_entries(text, glossary, lang)
    system_prompt = build_system_prompt(lang, glossary_lines)
    return chat(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        model=model,
        temperature=0,
    )


def main():
    chapter_index = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    lang = sys.argv[2] if len(sys.argv) > 2 else "ru"

    book = EpubBook(str(ROOT / "epub" / "circle_of_inventability.epub"))
    text = book.get_chapter_text(chapter_index)
    glossary = json.load(open(ROOT / "glossary.json", encoding="utf-8"))

    result = translate(text, lang, glossary)
    print(result)


if __name__ == "__main__":
    main()
