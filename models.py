from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text, create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from config import settings


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class PatronIntake(Base):
    __tablename__ = "patron_intakes"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    created_at = Column(DateTime, default=lambda: dt.datetime.now(dt.UTC).replace(tzinfo=None), nullable=False, index=True)
    name = Column(String(120), nullable=False, index=True)
    age = Column(Integer, nullable=False)
    email = Column(String(254), nullable=False, index=True)
    zip_code = Column(String(16), nullable=False, index=True)
    favorite_costume = Column(String(120), nullable=False)
    scare_level = Column(String(24), default="MEDIUM", nullable=False)
    marketing_consent = Column(Boolean, default=True, nullable=False)
    station = Column(String(80), nullable=True)
    source = Column(String(32), default="kiosk", nullable=False)
    user_agent = Column(Text, nullable=True)

    hunt_level = Column(String(24), nullable=False)
    hunt_items = Column(JSON, nullable=False)
    haunt_title = Column(String(120), nullable=False)
    ticket_code = Column(String(32), nullable=False, unique=True, index=True)

    original_photo_path = Column(Text, nullable=True)
    generated_photo_path = Column(Text, nullable=True)
    dithered_photo_path = Column(Text, nullable=True)
    receipt_path = Column(Text, nullable=True)

    ai_model = Column(String(120), nullable=True)
    ai_status = Column(String(32), default="pending", nullable=False)
    ai_error = Column(Text, nullable=True)
    print_status = Column(String(32), default="pending", nullable=False)
    print_message = Column(Text, nullable=True)
    checkpoint_status = Column(String(32), default="pending", nullable=False)
    printed_at = Column(DateTime, nullable=True)
    house_status = Column(String(32), default="registered", nullable=False, index=True)
    checked_in_at = Column(DateTime, nullable=True)
    checked_out_at = Column(DateTime, nullable=True)
    staff_notes = Column(Text, default="", nullable=False)
    prize_awarded_at = Column(DateTime, nullable=True)


class ScavengerProof(Base):
    __tablename__ = "scavenger_proofs"

    id = Column(String, primary_key=True, default=lambda: uuid.uuid4().hex)
    created_at = Column(DateTime, default=lambda: dt.datetime.now(dt.UTC).replace(tzinfo=None), nullable=False, index=True)
    intake_id = Column(String, ForeignKey("patron_intakes.id"), nullable=False, index=True)
    item_index = Column(Integer, nullable=False)
    item_title = Column(String(180), nullable=False)
    item_description = Column(Text, nullable=False)
    photo_path = Column(Text, nullable=True)
    status = Column(String(24), default="pending", nullable=False)
    confidence = Column(Integer, nullable=True)
    ai_model = Column(String(120), nullable=True)
    ai_response = Column(Text, nullable=True)
    ai_error = Column(Text, nullable=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_columns()


def _ensure_columns() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(patron_intakes)"))}
        if "scare_level" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN scare_level VARCHAR(24) NOT NULL DEFAULT 'MEDIUM'"))
        if "source" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN source VARCHAR(32) NOT NULL DEFAULT 'kiosk'"))
        if "checkpoint_status" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN checkpoint_status VARCHAR(32) NOT NULL DEFAULT 'pending'"))
        if "printed_at" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN printed_at DATETIME"))
        if "house_status" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN house_status VARCHAR(32) NOT NULL DEFAULT 'registered'"))
        if "checked_in_at" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN checked_in_at DATETIME"))
        if "checked_out_at" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN checked_out_at DATETIME"))
        if "staff_notes" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN staff_notes TEXT NOT NULL DEFAULT ''"))
        if "prize_awarded_at" not in columns:
            conn.execute(text("ALTER TABLE patron_intakes ADD COLUMN prize_awarded_at DATETIME"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
