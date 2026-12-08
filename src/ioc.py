from collections.abc import AsyncIterable, AsyncIterator
from uuid import uuid4

import httpx
from dishka import AnyOf, Provider, Scope, provide
from faststream.rabbit import RabbitBroker
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.application import interfaces
from src.application.idempotency import Sha256IdempotencyKeyGenerator
from src.application.interactors import GetMarketChartInteractor, SaveMarketChartHistoryInteractor
from src.application.interfaces import (
    IdempotencyGateway,
    IdempotencyKeyGenerator,
    MarketChartGateway,
    MarketChartHistorySaver,
    MarketChartPublisher,
    TransactionManager,
    UUIDGenerator,
)
from src.config import Config
from src.infrastructure.gateways import (
    CoinGeckoGateway,
    PostgresIdempotencyGateway,
    PostgresMarketChartHistoryGateway,
    RabbitMarketChartPublisher,
)
from src.infrastructure.resources.broker import new_broker
from src.infrastructure.resources.database import new_session_maker


class AppProvider(Provider):
    @provide(scope=Scope.APP)
    def get_rabbit_broker(self, config: Config) -> RabbitBroker:
        return new_broker(config.rabbitmq)

    @provide(scope=Scope.APP)
    async def get_httpx_async_client(self) -> AsyncIterator[httpx.AsyncClient]:
        async with httpx.AsyncClient() as client:
            yield client

    @provide(scope=Scope.APP)
    def get_session_maker(self, config: Config) -> async_sessionmaker[AsyncSession]:
        return new_session_maker(config.postgres)

    @provide(scope=Scope.REQUEST)
    async def get_session(
        self, session_maker: async_sessionmaker[AsyncSession]
    ) -> AsyncIterable[
        AnyOf[
            AsyncSession,
            interfaces.TransactionManager,
        ]
    ]:
        async with session_maker() as session:
            yield session

    @provide(scope=Scope.APP)
    def get_coingecko_gateway(
        self,
        client: httpx.AsyncClient,
        config: Config,
    ) -> interfaces.MarketChartGateway:
        return CoinGeckoGateway(client=client, config=config)

    @provide(scope=Scope.REQUEST)
    def get_postgres_idempotency_gateway(
        self, session: AsyncSession
    ) -> interfaces.IdempotencyGateway:
        return PostgresIdempotencyGateway(session=session)

    @provide(scope=Scope.APP)
    def get_idempotency_key_generator(self) -> interfaces.IdempotencyKeyGenerator:
        return Sha256IdempotencyKeyGenerator()

    @provide(scope=Scope.REQUEST)
    def get_market_chart_interactor(
        self,
        market_chart_gateway: MarketChartGateway,
        idempotency_gateway: IdempotencyGateway,
        market_chart_publisher: MarketChartPublisher,
        uuid_generator: UUIDGenerator,
        idempotency_key_generator: IdempotencyKeyGenerator,
        transaction_manager: interfaces.TransactionManager,
    ) -> GetMarketChartInteractor:
        return GetMarketChartInteractor(
            market_chart_gateway=market_chart_gateway,
            idempotency_gateway=idempotency_gateway,
            market_chart_publisher=market_chart_publisher,
            uuid_generator=uuid_generator,
            idempotency_key_generator=idempotency_key_generator,
            transaction_manager=transaction_manager,
        )

    @provide(scope=Scope.APP)
    def get_uuid_generator(self) -> interfaces.UUIDGenerator:
        return uuid4

    @provide(scope=Scope.APP)
    def get_market_chart_publisher(
        self,
        broker: RabbitBroker,
    ) -> interfaces.MarketChartPublisher:
        return RabbitMarketChartPublisher(broker)

    @provide(scope=Scope.REQUEST)
    def get_market_chart_history_saver(
        self,
        session: AsyncSession,
    ) -> MarketChartHistorySaver:
        return PostgresMarketChartHistoryGateway(
            session=session,
        )

    @provide(scope=Scope.REQUEST)
    def get_save_market_chart_history_interactor(
        self,
        history_saver: MarketChartHistorySaver,
        transaction_manager: TransactionManager,
    ) -> SaveMarketChartHistoryInteractor:
        return SaveMarketChartHistoryInteractor(
            history_saver=history_saver,
            transaction_manager=transaction_manager,
        )
