"""
Rate Limiter — shared limiter instance for the ACEA API.

Separated into its own module to avoid circular imports
(main.py imports endpoints, endpoints needs the limiter).
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings


# Rate limiter keyed by client IP address.
# Default limits use the values from config.
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.MAX_REQUESTS_PER_HOUR}/hour"],
)
