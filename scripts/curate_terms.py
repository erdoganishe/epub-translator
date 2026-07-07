"""Drop obvious non-proper-noun noise from glossary_candidates.json:
function words, pronouns, interjections, verb forms, and single stray
letters (truncated middle initials like 'Guillaume B'). What's left still
needs a human/LLM judgment pass for near-duplicates (typos, truncated
forms) but this removes the bulk of the mechanical noise.
"""

import json
import re
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

BLOCKLIST = {
    "i", "he", "she", "it", "they", "we", "you", "him", "her", "his", "its",
    "my", "your", "their", "our", "me", "us", "them",
    "do", "did", "does", "don't", "didn't", "doesn't", "can't", "won't",
    "haven't", "isn't", "wasn't", "aren't", "couldn't", "wouldn't", "shouldn't",
    "is", "are", "was", "were", "am", "be", "been", "being",
    "has", "have", "had", "can", "could", "should", "would", "will", "shall",
    "let", "lie", "look", "looks", "come", "go", "keep", "take", "stay",
    "get", "got", "give", "find", "tell", "try", "follow", "forget",
    "help", "hold", "steal", "consider", "considering", "bring", "watch",
    "yes", "no", "okay", "alright", "haha", "heh", "hmph", "huh", "oh", "ah",
    "harrumph", "dammit", "damn",
    "since", "before", "after", "while", "with", "for", "not", "just",
    "perhaps", "maybe", "wait", "remember", "according", "awe", "honor",
    "well", "many", "based", "were", "was", "even", "also", "besides",
    "indeed", "any", "all", "of", "from", "to", "now", "once", "very",
    "regardless", "fortunately", "unfortunately", "thankfully", "nevertheless",
    "furthermore", "moreover", "otherwise", "however", "coincidentally",
    "firstly", "actually", "probably", "seems", "think", "guess", "quite",
    "really", "absolutely", "luckily", "directly", "given", "such", "some",
    "someone", "something", "anything", "nothing", "another", "other",
    "most", "first", "last", "next", "short", "long", "low", "high", "young",
    "good", "fine", "sure", "yet", "again", "always", "among", "without",
    "within", "under", "back", "by", "am i", "having", "judging", "look",
    "please", "thank", "thanks", "should", "would", "could", "must",
    "stars", "building", "member", "town", "village", "capital", "city",
    "nation", "people", "man", "men", "boy", "youth", "child", "children",
    "guy", "lord", "lady", "sir", "madam", "madame", "monsieur", "miss",
    "mister", "doctor", "father", "mother", "son", "sow",
}

# single stray letters (truncated middle initials, OCR artifacts)
SINGLE_LETTER_RE = re.compile(r"^[A-Za-z]$")


def is_noise(term: str) -> bool:
    words = term.replace("’", "'").split()
    if not words:
        return True
    if all(w.lower().strip("'") in BLOCKLIST for w in words):
        return True
    if SINGLE_LETTER_RE.match(term):
        return True
    return False


def main():
    candidates = json.load(open(SCRIPT_DIR / "glossary_candidates.json", encoding="utf-8"))
    kept = {term: count for term, count in candidates.items() if not is_noise(term)}
    dropped = {term: count for term, count in candidates.items() if is_noise(term)}

    json.dump(kept, open(SCRIPT_DIR / "glossary_curated.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"kept {len(kept)} / {len(candidates)} (dropped {len(dropped)} as noise)")


if __name__ == "__main__":
    main()
