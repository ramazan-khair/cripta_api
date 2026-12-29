import asyncio
from dataclasses import asdict
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.application.idempotency import Sha256IdempotencyKeyGenerator
from src.application.schemas import MarketChartRequest, MarketChartSchema
from src.infrastructure.persistence.models import History, HistoryPoint, IdempotencyRecord


@pytest.mark.asyncio
async def test_market_chart_request_is_saved_to_idempotency_and_history(
    api_app: FastAPI,
    session_maker: async_sessionmaker[AsyncSession],
    market_chart_request: MarketChartRequest,
    market_chart_response: MarketChartSchema,
) -> None:
    request_data = asdict(market_chart_request)
    request_data["from_timestamp"] += uuid4().int % 1_000_000
    request_data["to_timestamp"] = request_data["from_timestamp"] + 86_400

    unique_request = MarketChartRequest(**request_data)

    idempotency_key = Sha256IdempotencyKeyGenerator()(unique_request)

    history_filter = (
        (History.coin_id == unique_request.coin_id)
        & (History.from_timestamp == unique_request.from_timestamp)
        & (History.to_timestamp == unique_request.to_timestamp)
    )

    async with session_maker() as session:
        await session.execute(delete(History).where(history_filter))
        await session.execute(
            delete(IdempotencyRecord).where(IdempotencyRecord.idempotency_key == idempotency_key)
        )
        await session.commit()

    try:
        query_params = asdict(unique_request)
        query_params.pop("coin_id")

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api_app),
            base_url="http://test",
        ) as client:
            response = await client.get(
                f"/coins/{unique_request.coin_id}/market-chart",
                params=query_params,
            )

        assert response.status_code == 200
        assert response.json() == market_chart_response.model_dump(mode="json")

        async with session_maker() as session:
            idempotency_record = await session.scalar(
                select(IdempotencyRecord).where(
                    IdempotencyRecord.idempotency_key == idempotency_key
                )
            )

        assert idempotency_record is not None
        assert idempotency_record.response_data == market_chart_response.model_dump(mode="json")

        history_record = None
        deadline = asyncio.get_running_loop().time() + 10

        while asyncio.get_running_loop().time() < deadline:
            async with session_maker() as session:
                history_record = await session.scalar(select(History).where(history_filter))

            if history_record is not None:
                break

            await asyncio.sleep(0.1)

        assert history_record is not None, "Consumer не сохранил событие в таблицу history"

        assert history_record.coin_id == unique_request.coin_id
        assert history_record.vs_currency == unique_request.vs_currency
        assert history_record.from_timestamp == unique_request.from_timestamp
        assert history_record.to_timestamp == unique_request.to_timestamp
        assert history_record.interval == unique_request.interval
        assert history_record.precision == unique_request.precision

        async with session_maker() as session:
            result = await session.execute(
                select(HistoryPoint)
                .where(
                    HistoryPoint.history_id == history_record.id,
                )
                .order_by(
                    HistoryPoint.metric,
                    HistoryPoint.position,
                )
            )

            points = result.scalars().all()

        restored_response: dict[str, list[list[float]]] = {
            "prices": [],
            "market_caps": [],
            "total_volumes": [],
        }

        for point in points:
            restored_response[point.metric].append(
                [
                    point.timestamp_ms,
                    float(point.value),
                ]
            )

        assert restored_response == market_chart_response.model_dump(mode="json")

    finally:
        async with session_maker() as session:
            await session.execute(delete(History).where(history_filter))
            await session.execute(
                delete(IdempotencyRecord).where(
                    IdempotencyRecord.idempotency_key == idempotency_key
                )
            )
            await session.commit()
