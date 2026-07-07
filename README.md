# EPUB Translator

Translates large EPUB novels (thousands of chapters) into Russian or
Ukrainian using a local LLM, and produces a parallel-text EPUB (original
English + translation per chapter) so you can read in English with a
translation available as a backup.

Everything runs locally: translation goes through [LM Studio](https://lmstudio.ai)
on your own machine, not a paid API - which is the point, since translating
a full book chapter-by-chapter would be too many calls for a free API tier.

## Prerequisites

**1. LM Studio, with a model loaded and its local server running.**

- Install [LM Studio](https://lmstudio.ai) and download a model. This
  project was built and tested against `qwen/qwen3-30b-a3b-2507` - a
  mixture-of-experts model (~3B active params) that's fast on Apple
  Silicon and fits in 32GB of RAM while still handling Russian/Ukrainian
  reasonably well. If you use a different model, update `MODEL` in
  `server/translate_chapter.py`.
- In LM Studio's Local Server tab, set:
  - **Context length: 8192.** Do not set this much higher - a very large
    context window can exhaust RAM and freeze the machine, since KV cache
    memory scales with context length regardless of model size.
  - **Temperature: 0**, for consistent, repeatable translations.
  - If your model has a "thinking" mode (Qwen3 does, by default), turn it
    off in the prompt template settings - reasoning traces waste tokens
    and slow down bulk translation for no benefit here.
- Start the local server. It must be reachable at `http://127.0.0.1:1234`
  on the host (this is LM Studio's default port).

**2. Docker + Docker Compose.** Runs Postgres (glossary storage) and the
backend API.

**3. (Optional) [Task](https://taskfile.dev)** for the `task dev:*`
shortcuts below. Not required - the plain `docker compose` commands work
too.

**4. (Optional) Python 3.9+ with a venv**, only needed if you want to
re-run the standalone bootstrap scripts in `scripts/` (see below) outside
Docker.

## Quick start

```bash
# 1. Make sure LM Studio's local server is running (see above).

# 2. Bring up Postgres + the backend API.
task dev:start          # or: docker compose up -d --build

# 3. Open the app.
open http://127.0.0.1:8000
```

From there: upload an epub, edit the glossary if needed, translate
chapters (single chapter, a range, or all remaining), and export/download
a parallel-text epub from whatever's translated so far.

## How it works

- **`server/epub_parser.py`** - reads an epub via `ebooklib`, exposes
  chapters in spine (reading) order and plaintext by index.
- **`server/glossary_store.py`** - a Postgres-backed glossary
  (`term -> {ru, uk}`) per book, so recurring names/places/terms get
  translated the same way in every chapter instead of drifting between
  LLM calls. Editable via the UI or the API.
- **`server/translate_chapter.py`** - sends one chapter's text to LM
  Studio, with the glossary terms that appear in that chapter injected
  into the system prompt for consistency.
- **`server/jobs.py`** - runs bulk translation (all remaining chapters, or
  an index range) as a background thread, with progress pollable via the
  API.
- **`server/exporter.py`** - rebuilds the epub with each chapter showing
  English followed by its translation (or a "not yet translated" note),
  from whatever's been translated so far.
- **`static/`** - a small vanilla HTML/JS frontend, served directly by the
  FastAPI app (no build step, no separate frontend server).

### Data storage

- **Postgres** - glossary terms, one row per `(book_id, term)`, so the
  manual-edit UI can do granular add/update/delete. Each book's glossary
  is independent - there is no cross-book default or shared seed data,
  since one book's character names and lore terms are meaningless for a
  different book. A newly-uploaded book simply starts with an empty
  glossary.
- **Filesystem** (`data/books/{book_id}/`, gitignored) - the uploaded
  epub, chapter metadata, and translated chapter text
  (`translations/{lang}/{index}.txt`). Survives `docker compose down`;
  only wiped if you delete the folder yourself.

### `scripts/` - one-off bootstrap tools

Not used by the running server. Use these to build a *new* book's initial
glossary:

- `extract_terms.py` - scans a whole epub for candidate proper nouns
  (capitalized phrases) via heuristics, ranked by frequency.
- `curate_terms.py` - drops obvious non-name noise (pronouns, function
  words, sentence fragments) from that candidate list.

The result still needs a human/LLM pass to assign actual translations,
then import it for that specific book via
`PUT /books/{book_id}/glossary` (bulk) or one-by-one via
`POST /books/{book_id}/glossary/terms`.

## Dev tasks (Taskfile)

| Task | What it does |
|---|---|
| `task dev:start` | `docker compose up -d` |
| `task dev:rebuild` | `docker compose up -d --build` - rebuild the backend image and restart |
| `task dev:clean` | `docker compose down -v --remove-orphans` - stops everything and wipes the Postgres volume (glossary data). Does **not** touch `./data` or `./epub` on the host - uploaded books and translated chapters are untouched. |

## API

Interactive docs at `http://127.0.0.1:8000/docs` once running. Summary:

| Method | Path | Purpose |
|---|---|---|
| POST | `/books` | Upload epub (multipart `file`) -> `book_id` |
| GET | `/books` | List uploaded books |
| GET | `/books/{id}` | Book metadata + translation progress |
| GET | `/books/{id}/chapters/{index}` | Original chapter text |
| POST | `/books/{id}/chapters/{index}/translate?lang=ru` | Translate one chapter |
| POST | `/books/{id}/translate-all?lang=ru&start=&end=` | Bulk-translate all remaining chapters, or an index range |
| GET | `/books/{id}/jobs/{lang}` | Poll bulk-translation progress |
| GET/PUT | `/books/{id}/glossary` | Read/bulk-replace the glossary |
| POST | `/books/{id}/glossary/terms` | Add/update one glossary term |
| DELETE | `/books/{id}/glossary/terms/{term}` | Remove one glossary term |
| POST | `/books/{id}/export?lang=ru` | Build a parallel EN/target epub from what's translated so far |
| GET | `/books/{id}/export/{lang}/download` | Download the exported epub |

## Notes

- LM Studio can't be containerized here - it needs GPU (Metal) access on
  the host - so it must be running natively on your Mac. The backend
  container reaches it via `host.docker.internal`, configurable through
  the `LM_STUDIO_URL` env var if needed.
- Bulk-translating a full book is slow: expect roughly 60-90 seconds per
  chapter with a ~30B-class local model, so a 700-chapter book can take
  most of a day. Use the index-range option to translate incrementally.
- `epub/` and `data/` are gitignored - the source book is likely
  copyrighted, and translation output is regenerable/large.
