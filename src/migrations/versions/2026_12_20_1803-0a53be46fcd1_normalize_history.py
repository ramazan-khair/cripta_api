"""normalize history

Revision ID: 0a53be46fcd1
Revises: 532f917c70ed
Create Date: 2026-12-20 18:03:48.870708

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0a53be46fcd1"
down_revision: str | Sequence[str] | None = "532f917c70ed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


REQUEST_JSON = """
jsonb_build_object(
    'coin_id', h.coin_id,
    'vs_currency', h.vs_currency,
    'from_timestamp', h.from_timestamp,
    'to_timestamp', h.to_timestamp,
    'interval', h.interval,
    'precision', h.precision
)
"""


RESPONSE_JSON = """
(
    SELECT jsonb_build_object(
        'prices',
        COALESCE(
            jsonb_agg(
                jsonb_build_array(p.timestamp_ms, p.value)
                ORDER BY p.position
            ) FILTER (WHERE p.metric = 'prices'),
            '[]'::jsonb
        ),
        
        'market_caps',
        COALESCE(
            jsonb_agg(
                jsonb_build_array(p.timestamp_ms, p.value)
                ORDER BY p.position
            ) FILTER (WHERE p.metric = 'market_caps'),
            '[]'::jsonb
        ),
        
        'total_volumes',
        COALESCE(
            jsonb_agg(
                jsonb_build_array(p.timestamp_ms, p.value)
                ORDER BY p.position
            ) FILTER (WHERE p.metric = 'total_volumes'),
            '[]'::jsonb
        )
    )
    FROM history_points AS p
    WHERE p.history_id = h.id
)
"""


def upgrade() -> None:
    op.execute("LOCK TABLE history IN ACCESS EXCLUSIVE MODE")

    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM history AS h
                WHERE h.request_data
                    IS DISTINCT FROM {REQUEST_JSON}
            ) THEN
                RAISE EXCEPTION
                    'request_data differs from history columns';
            END IF;
        END
        $$
        """
    )

    op.create_table(
        "history_points",
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "history_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "metric",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "position",
            sa.BigInteger(),
            nullable=False,
        ),
        sa.Column(
            "timestamp_ms",
            sa.BigInteger(),
            nullable=False,
        ),
        sa.Column(
            "value",
            sa.Numeric(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["history_id"],
            ["history.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "history_id",
            "metric",
            "position",
            name="uq_history_points_history_metric_position",
        ),
        sa.CheckConstraint(
            "metric IN ('prices', 'market_caps', 'total_volumes')",
            name="ck_history_points_metric",
        ),
        sa.CheckConstraint(
            "position > 0",
            name="ck_history_points_position",
        ),
    )

    op.execute(
        """
        INSERT INTO history_points (
            history_id,
            metric,
            position,
            timestamp_ms,
            value
        )
        SELECT
            h.id,
            m.metric,
            point.position,
            (point.data ->> 0)::numeric::bigint,
            (point.data ->> 1)::numeric
            
        FROM history AS h
        
        CROSS JOIN (
            VALUES
                ('prices'),
                ('market_caps'),
                ('total_volumes')
        ) AS m(metric)
        
        CROSS JOIN LATERAL
            jsonb_array_elements(
                h.response_data -> m.metric
            )
            WITH ORDINALITY AS point(data, position)
        """
    )

    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM history AS h
                WHERE h.response_data
                    IS DISTINCT FROM {RESPONSE_JSON}
            ) THEN
                RAISE EXCEPTION
                    'History response migration lost or changed data';
            END IF;
        END
        $$;
        """
    )

    op.drop_column("history", "request_data")
    op.drop_column("history", "response_data")


def downgrade() -> None:
    op.execute(
        """
        LOCK TABLE history, history_points
        IN ACCESS EXCLUSIVE MODE
        """
    )

    op.add_column(
        "history",
        sa.Column(
            "request_data",
            postgresql.JSONB(),
            nullable=True,
        ),
    )

    op.add_column(
        "history",
        sa.Column(
            "response_data",
            postgresql.JSONB(),
            nullable=True,
        ),
    )

    op.execute(
        f"""
        UPDATE history AS h
        SET 
            request_data = {REQUEST_JSON},
            response_data = {RESPONSE_JSON}
        """
    )

    op.alter_column(
        "history",
        "request_data",
        existing_type=postgresql.JSONB(),
        nullable=False,
    )

    op.alter_column(
        "history",
        "response_data",
        existing_type=postgresql.JSONB(),
        nullable=False,
    )

    op.drop_table("history_points")
