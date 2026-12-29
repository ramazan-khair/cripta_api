from decimal import Decimal
from math import isfinite

import httpx
from faststream.rabbit import RabbitBroker
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.schemas import MarketChartReceivedEvent, MarketChartRequest, MarketChartSchema
from src.config import Config
from src.infrastructure.persistence.models import History, HistoryPoint, IdempotencyRecord


class CoinGeckoGateway:
    def __init__(self, client: httpx.AsyncClient, config: Config) -> None:
        self.client = client
        self.api_key = config.coingecko_api_key
        self.base_url = config.coingecko_base_url

    async def get_market_chart(self, data: MarketChartRequest) -> MarketChartSchema:

        url = f"{self.base_url}/coins/{data.coin_id}/market_chart/range"

        params: dict[str, str | int | float | bool | None] = {
            "vs_currency": data.vs_currency,
            "from": data.from_timestamp,
            "to": data.to_timestamp,
        }

        if data.interval is not None:
            params["interval"] = data.interval

        if data.precision is not None:
            params["precision"] = data.precision

        headers = {"x-cg-demo-api-key": self.api_key}

        response = await self.client.get(url, params=params, headers=headers)

        response.raise_for_status()

        response_data = response.json()

        return MarketChartSchema(
            prices=response_data["prices"],
            market_caps=response_data["market_caps"],
            total_volumes=response_data["total_volumes"],
        )


class PostgresIdempotencyGateway:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, key: str) -> bool:
        statement = (
            insert(IdempotencyRecord)
            .values(idempotency_key=key, response_data=None)
            .on_conflict_do_nothing(index_elements=[IdempotencyRecord.idempotency_key])
            .returning(IdempotencyRecord.idempotency_key)
        )

        result = await self.session.execute(statement)
        created_key = result.scalar_one_or_none()

        return created_key is not None

    async def get(self, key: str) -> MarketChartSchema | None:
        statement = select(IdempotencyRecord).where(IdempotencyRecord.idempotency_key == key)

        result = await self.session.execute(statement)

        record = result.scalar_one_or_none()

        if record is None or record.response_data is None:
            return None

        return MarketChartSchema.model_validate(record.response_data)

    async def save(self, key: str, response: MarketChartSchema) -> None:
        statement = (
            update(IdempotencyRecord)
            .where(IdempotencyRecord.idempotency_key == key)
            .values(response_data=response.model_dump(mode="json"))
        )

        await self.session.execute(statement)

    async def delete(self, key: str) -> None:
        statement = delete(IdempotencyRecord).where(IdempotencyRecord.idempotency_key == key)

        await self.session.execute(statement)


class RabbitMarketChartPublisher:
    def __init__(self, broker: RabbitBroker) -> None:
        self.broker = broker

    async def publish(
        self,
        event: MarketChartReceivedEvent,
    ) -> None:
        await self.broker.publish(
            event.model_dump(mode="json"),
            queue="market_chart_received",
        )


class PostgresMarketChartHistoryGateway:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(
        self,
        event: MarketChartReceivedEvent,
    ) -> None:
        statement = (
            insert(History)
            .values(
                event_id=event.event_id,
                coin_id=event.request.coin_id,
                vs_currency=event.request.vs_currency,
                from_timestamp=event.request.from_timestamp,
                to_timestamp=event.request.to_timestamp,
                interval=event.request.interval,
                precision=event.request.precision,
            )
            .on_conflict_do_nothing(
                index_elements=[History.event_id],
            )
            .returning(History.id)
        )
        result = await self.session.execute(statement)

        history_id = result.scalar_one_or_none()

        if history_id is None:
            return

        metrics = {
            "prices": event.response.prices,
            "market_caps": event.response.market_caps,
            "total_volumes": event.response.total_volumes,
        }

        points = []

        for metric, values in metrics.items():
            for position, point in enumerate(values, start=1):
                timestamp, value = point

                if not isfinite(timestamp) or not timestamp.is_integer() or not isfinite(value):
                    raise ValueError(f"Invalid history point: {metric}")

                points.append(
                    {
                        "history_id": history_id,
                        "metric": metric,
                        "position": position,
                        "timestamp_ms": int(timestamp),
                        "value": Decimal(str(value)),
                    }
                )

        if points:
            await self.session.execute(
                insert(HistoryPoint),
                points,
            )
