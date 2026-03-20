"""
Alert/notification helpers.

This is a minimal stub to keep the repo coherent with README expectations.
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


def send_alert(message: str, destination: Optional[str] = None) -> None:
    """Send an alert (default: log only)."""
    prefix = f"[{destination}] " if destination else ""
    logger.info("%s%s", prefix, message)
