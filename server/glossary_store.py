"""Postgres-backed glossary storage (one row per book_id + term), so a
future manual-edit page can list/add/update/delete individual entries
instead of overwriting a whole JSON blob.

Each book's glossary is independent - there is no cross-book default/seed,
since one book's character names and lore terms are meaningless for a
different book. A new upload starts with an empty glossary; use
`replace_glossary` (bulk import, e.g. from scripts/curate_terms.py output)
or `upsert_term` to populate it for that specific book.
"""

from sqlalchemy import delete, select

from server.db import SessionLocal
from server.models import GlossaryTerm


def get_glossary(book_id: str) -> dict:
    with SessionLocal() as session:
        rows = session.scalars(select(GlossaryTerm).where(GlossaryTerm.book_id == book_id)).all()
        return {row.term: {"ru": row.ru, "uk": row.uk} for row in rows}


def replace_glossary(book_id: str, glossary: dict) -> None:
    with SessionLocal() as session:
        session.execute(delete(GlossaryTerm).where(GlossaryTerm.book_id == book_id))
        for term, translations in glossary.items():
            session.add(
                GlossaryTerm(
                    book_id=book_id,
                    term=term,
                    ru=translations.get("ru", ""),
                    uk=translations.get("uk", ""),
                )
            )
        session.commit()


def upsert_term(book_id: str, term: str, ru: str, uk: str) -> None:
    with SessionLocal() as session:
        row = session.scalar(
            select(GlossaryTerm).where(GlossaryTerm.book_id == book_id, GlossaryTerm.term == term)
        )
        if row is None:
            session.add(GlossaryTerm(book_id=book_id, term=term, ru=ru, uk=uk))
        else:
            row.ru = ru
            row.uk = uk
        session.commit()


def delete_term(book_id: str, term: str) -> bool:
    with SessionLocal() as session:
        row = session.scalar(
            select(GlossaryTerm).where(GlossaryTerm.book_id == book_id, GlossaryTerm.term == term)
        )
        if row is None:
            return False
        session.delete(row)
        session.commit()
        return True
