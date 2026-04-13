import logging
import os

logger = logging.getLogger(__name__)


def notify(message: str, level: str = "info"):
    """Send notification about an application event.

    For now, just logs. Can be extended with:
    - Telegram bot notifications
    - Email notifications
    - Desktop notifications
    """
    if level == "error":
        logger.error(f"[NOTIFY] {message}")
    elif level == "warning":
        logger.warning(f"[NOTIFY] {message}")
    else:
        logger.info(f"[NOTIFY] {message}")

    # TODO: Add Telegram/email integration when needed
    # telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    # telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
