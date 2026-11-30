from typing import Protocol
from uuid import UUID

from src.application.schemas import MarketChartReceivedEvent, MarketChartRequest, MarketChartSchema


class MarketChartPublisher(Protocol):
    async def publish(self, event: MarketChartReceivedEvent) -> None: ...


class MarketChartHistorySaver(Protocol):
    async def save(
        self,
        event: MarketChartReceivedEvent,
    ) -> None: ...


class MarketChartGateway(Protocol):
    async def get_market_chart(self, data: MarketChartRequest) -> MarketChartSchema: ...


class TransactionManager(Protocol):
    async def commit(self) -> None: ...


class IdempotencyGateway(Protocol):
    async def create(self, key: str) -> bool: ...

    async def get(
        self,
        key: str,
    ) -> MarketChartSchema | None: ...

    async def save(
        self,
        key: str,
        response: MarketChartSchema,
    ) -> None: ...

    async def delete(self, key: str) -> None: ...


class UUIDGenerator(Protocol):
    def __call__(self) -> UUID: ...


class IdempotencyKeyGenerator(Protocol):
    def __call__(self, data: MarketChartRequest) -> str: ...
