from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from server.db import Base


class GlossaryTerm(Base):
    __tablename__ = "glossary_terms"
    __table_args__ = (UniqueConstraint("book_id", "term", name="uq_glossary_book_term"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(String, index=True)
    term: Mapped[str] = mapped_column(String, index=True)
    ru: Mapped[str] = mapped_column(String, default="")
    uk: Mapped[str] = mapped_column(String, default="")
