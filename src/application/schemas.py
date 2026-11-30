from dataclasses import dataclass
from uuid import UUID

from pydantic import BaseModel


class MarketChartSchema(BaseModel):
    prices: list[list[float]]
    market_caps: list[list[float]]
    total_volumes: list[list[float]]


class MarketChartRequestEvent(BaseModel):
    coin_id: str
    vs_currency: str
    from_timestamp: int
    to_timestamp: int
    interval: str | None = None
    precision: str | None = None


class MarketChartReceivedEvent(BaseModel):
    event_id: UUID
    request: MarketChartRequestEvent
    response: MarketChartSchema


@dataclass(slots=True)
class MarketChartRequest:
    coin_id: str
    vs_currency: str
    from_timestamp: int
    to_timestamp: int
    interval: str | None = None
    precision: str | None = None
