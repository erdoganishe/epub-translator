"""Scan the whole book for candidate proper nouns (names, places, etc.)
using capitalization heuristics. Output is a frequency-ranked candidate
list for a human/LLM pass to turn into a real glossary — not a glossary
itself.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # for `from server.epub_parser import ...`

from server.epub_parser import EpubBook

STOPWORDS = {
    "I", "The", "A", "An", "In", "On", "At", "As", "But", "And", "Or", "So", "If",
    "He", "She", "It", "They", "We", "You", "His", "Her", "Their", "Its",
    "This", "That", "These", "Those", "Then", "There", "Here", "What", "When",
    "Where", "Why", "How", "Who", "Which",
    "Chapter", "Mr", "Mrs", "Ms", "Dr",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
}

SENTENCE_END = {".", "!", "?"}
PUNCT = {",", ";", ":"}

WORD_RE = re.compile(r"[A-Za-z'’]+|[.,!?;:]")

CONTRACTION_SUFFIXES = [
    "’re", "’ve", "’ll", "’m", "’d", "’s",
    "'re", "'ve", "'ll", "'m", "'d", "'s",
]


def strip_contraction(tok: str) -> str:
    """'Lumian's' -> 'Lumian', 'I'm' -> 'I' — so possessives merge with the
    base name and pronoun contractions get caught by the stopword list."""
    for suf in CONTRACTION_SUFFIXES:
        if tok.endswith(suf) and len(tok) > len(suf):
            return tok[: -len(suf)]
    return tok


def extract_candidates(text: str) -> Counter:
    counter = Counter()
    for paragraph in text.split("\n\n"):
        tokens = [strip_contraction(t) for t in WORD_RE.findall(paragraph)]
        sentence_start = True
        i, n = 0, len(tokens)
        while i < n:
            tok = tokens[i]
            if tok in SENTENCE_END:
                sentence_start = True
                i += 1
                continue
            if tok in PUNCT or not tok:
                i += 1
                continue

            is_cap = tok[0].isupper() and tok.lower() != tok
            if is_cap and not sentence_start and tok not in STOPWORDS:
                phrase = [tok]
                j = i + 1
                while (
                    j < n
                    and tokens[j]
                    and tokens[j][0].isupper()
                    and tokens[j].lower() != tokens[j]
                    and tokens[j] not in STOPWORDS
                    and tokens[j] not in SENTENCE_END
                    and tokens[j] not in PUNCT
                ):
                    phrase.append(tokens[j])
                    j += 1
                counter[" ".join(phrase)] += 1
                i = j
                sentence_start = False
            else:
                sentence_start = False
                i += 1
    return counter


def main():
    default_epub = ROOT / "epub" / "circle_of_inventability.epub"
    epub_path = sys.argv[1] if len(sys.argv) > 1 else str(default_epub)
    min_count = int(sys.argv[2]) if len(sys.argv) > 2 else 3

    book = EpubBook(epub_path)
    total = Counter()
    for chapter in book.list_chapters():
        if "Chapter" not in chapter.title:
            continue  # skip cover/info/toc pages
        total.update(extract_candidates(book.get_chapter_text(chapter.index)))

    filtered = {term: count for term, count in total.items() if count >= min_count}
    ranked = dict(sorted(filtered.items(), key=lambda kv: -kv[1]))

    out_path = Path(__file__).resolve().parent / "glossary_candidates.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(ranked, f, ensure_ascii=False, indent=2)

    print(f"{len(total)} raw candidates, {len(ranked)} kept (count >= {min_count})")
    print(f"saved to {out_path}\n")
    print("top 30:")
    for term, count in list(ranked.items())[:30]:
        print(f"  {count:>4}  {term}")


if __name__ == "__main__":
    main()
