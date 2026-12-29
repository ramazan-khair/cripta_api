from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    UniqueConstraint,
    func,
)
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


class HistoryPoint(Base):
    __tablename__ = "history_points"

    __table_args__ = (
        UniqueConstraint(
            "history_id",
            "metric",
            "position",
            name="uq_history_points_history_metric_position",
        ),
        CheckConstraint(
            "metric IN ('prices', 'market_caps', 'total_volumes')",
            name="ch_history_points_metric",
        ),
        CheckConstraint(
            "position > 0",
            name="ck_history_points_position",
        ),
    )

    history_id: Mapped[int] = mapped_column(
        ForeignKey(
            "history.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    metric: Mapped[str] = mapped_column(nullable=False)

    position: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    timestamp_ms: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    value: Mapped[Decimal] = mapped_column(
        Numeric,
        nullable=False,
    )
