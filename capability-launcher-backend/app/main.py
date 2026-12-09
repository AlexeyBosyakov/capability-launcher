import logging

import uvicorn

from app.entrypoints.http import create_app
from app.infra.app_logging import setup_logging
from app.infra.settings import ServiceSettings

if __name__ == "__main__":
    settings = ServiceSettings.setup()
    setup_logging(logging.getLevelNamesMapping()[settings.log_level.upper()], settings.debug)
    app = create_app(settings)
    uvicorn.run(app, host=settings.host, port=settings.port, log_config=None, access_log=False)
