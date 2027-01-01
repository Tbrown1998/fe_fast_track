# logging_config.py
import logging
import os

from config.config import LOG_FILE

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def configure_logging():
    log_path = LOG_FILE if os.path.isabs(LOG_FILE) else os.path.join(PROJECT_ROOT, LOG_FILE)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s — %(levelname)s — %(message)s',
        handlers=[
            logging.FileHandler(log_path, encoding='utf-8'),
            logging.StreamHandler()
        ],
        force=True
    )
