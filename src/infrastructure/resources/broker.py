from faststream.rabbit import RabbitBroker
from faststream.security import SASLPlaintext

from src.config import RabbitMQConfig


def new_broker(config: RabbitMQConfig) -> RabbitBroker:
    return RabbitBroker(
        host=config.host,
        port=config.port,
        security=SASLPlaintext(
            username=config.login,
            password=config.password,
        ),
        virtualhost="/",
    )
