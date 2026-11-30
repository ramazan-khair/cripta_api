from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.persistence.base import Base


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    idempotency_key: Mapped[str] = mapped_column(unique=True, nullable=False)
    response_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class History(Base):
    __tablename__ = "history"

    event_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        unique=True,
        nullable=False,
    )

    coin_id: Mapped[str] = mapped_column(nullable=False)
    vs_currency: Mapped[str] = mapped_column(nullable=False)

    from_timestamp: Mapped[int] = mapped_column(nullable=False)
    to_timestamp: Mapped[int] = mapped_column(nullable=False)

    interval: Mapped[str | None] = mapped_column(nullable=True)
    precision: Mapped[str | None] = mapped_column(nullable=True)

    request_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
    )
    response_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
    )
