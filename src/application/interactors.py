from src.application.exceptions import IdempotencyRequestInProgress
from src.application.interfaces import (
    IdempotencyGateway,
    IdempotencyKeyGenerator,
    MarketChartGateway,
    MarketChartHistorySaver,
    MarketChartPublisher,
    TransactionManager,
    UUIDGenerator,
)
from src.application.schemas import (
    MarketChartReceivedEvent,
    MarketChartRequest,
    MarketChartRequestEvent,
    MarketChartSchema,
)


class GetMarketChartInteractor:
    def __init__(
        self,
        market_chart_gateway: MarketChartGateway,
        idempotency_gateway: IdempotencyGateway,
        market_chart_publisher: MarketChartPublisher,
        uuid_generator: UUIDGenerator,
        idempotency_key_generator: IdempotencyKeyGenerator,
        transaction_manager: TransactionManager,
    ) -> None:
        self.market_chart_gateway = market_chart_gateway
        self.idempotency_gateway = idempotency_gateway
        self.market_chart_publisher = market_chart_publisher
        self.uuid_generator = uuid_generator
        self.idempotency_key_generator = idempotency_key_generator
        self.transaction_manager = transaction_manager

    async def __call__(self, data: MarketChartRequest) -> MarketChartSchema:
        key = self.idempotency_key_generator(data)

        created = await self.idempotency_gateway.create(key)

        if not created:
            saved_response = await self.idempotency_gateway.get(key)

            if saved_response is None:
                raise IdempotencyRequestInProgress(
                    "A request with this key is still being processed"
                )

            return saved_response

        response = await self.market_chart_gateway.get_market_chart(data)

        await self.idempotency_gateway.save(key, response)

        await self.transaction_manager.commit()

        event = MarketChartReceivedEvent(
            event_id=self.uuid_generator(),
            request=MarketChartRequestEvent(
                coin_id=data.coin_id,
                vs_currency=data.vs_currency,
                from_timestamp=data.from_timestamp,
                to_timestamp=data.to_timestamp,
                interval=data.interval,
                precision=data.precision,
            ),
            response=response,
        )

        await self.market_chart_publisher.publish(event)

        return response


class SaveMarketChartHistoryInteractor:
    def __init__(
        self,
        history_saver: MarketChartHistorySaver,
        transaction_manager: TransactionManager,
    ) -> None:
        self.history_saver = history_saver
        self.transaction_manager = transaction_manager

    async def __call__(
        self,
        event: MarketChartReceivedEvent,
    ) -> None:
        await self.history_saver.save(event)

        await self.transaction_manager.commit()
