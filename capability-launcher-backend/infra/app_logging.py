import logging
import sys

import structlog
import structlog.tracebacks
from structlog.types import Processor

from app.infra.config import ServiceConfig


# Tracebacks as structured data, without each frame's local variables: a
# password or token held in a local would otherwise be logged with it.
_tracebacks_without_locals = structlog.processors.ExceptionRenderer(
    structlog.tracebacks.ExceptionDictTransformer(show_locals=False)
)


def setup_logging(log_level: int = logging.INFO) -> None:
    debug = ServiceConfig.setup().debug
    shared_processors: list[Processor] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    renderer = structlog.dev.ConsoleRenderer() if debug else structlog.processors.JSONRenderer(ensure_ascii=False)
    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
        foreign_pre_chain=shared_processors + [structlog.processors.format_exc_info],
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()

    stdout_handler = logging.StreamHandler(stream=sys.stdout)
    stdout_handler.setFormatter(formatter)
    root_logger.addHandler(stdout_handler)

    # httpx logs every request URL at INFO, and httpcore every step at DEBUG.
    # A URL can carry a secret - proxycheck's key travels as a query
    # parameter - so the HTTP client speaks only of warnings and errors,
    # whatever level the service runs at.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)

    logging.getLogger("uvicorn.access").handlers.clear()
    logging.getLogger("uvicorn.access").propagate = False

    structlog.configure(
        processors=[structlog.contextvars.merge_contextvars]
        + shared_processors
        + [
            structlog.stdlib.PositionalArgumentsFormatter(),
            _tracebacks_without_locals,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )
