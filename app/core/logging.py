import logging
import os
from logging.handlers import RotatingFileHandler
from ..config.settings import settings

def setup_logging():
    os.makedirs("logs", exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, settings.LOG_LEVEL),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            RotatingFileHandler(settings.LOG_FILE, maxBytes=10485760, backupCount=5),
            logging.StreamHandler()
        ]
    )