from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import dishka_faststream
from dishka import make_async_container
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from faststream import FastStream
from faststream.rabbit import RabbitBroker

from src.config import Config
from src.controllers.amqp import router as amqp_router
from src.controllers.http import router as http_router
from src.infrastructure.resources.broker import new_broker
from src.ioc import AppProvider

config = Config()
broker = new_broker(config.rabbitmq)

container = make_async_container(
    AppProvider(),
    context={
        Config: config,
        RabbitBroker: broker,
    },
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        await broker.start()
        yield
    finally:
        try:
            await broker.stop()
        finally:
            await container.close()


def get_app() -> FastAPI:
    broker.include_router(amqp_router)

    faststream_app = FastStream(broker)

    dishka_faststream.setup_dishka(
        container,
        faststream_app,
        auto_inject=True,
    )

    fastapi_app = FastAPI(
        title="Crypto API",
        lifespan=lifespan,
    )

    fastapi_app.include_router(http_router)

    setup_dishka(container, fastapi_app)

    return fastapi_app
