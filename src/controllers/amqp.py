from dishka import FromDishka
from faststream.rabbit import RabbitRouter

from src.application.interactors import SaveMarketChartHistoryInteractor
from src.application.schemas import MarketChartReceivedEvent

router = RabbitRouter()


@router.subscriber("market_chart_received")
async def handle_market_chart_received(
    event: MarketChartReceivedEvent, interactor: FromDishka[SaveMarketChartHistoryInteractor]
) -> None:
    await interactor(event)
