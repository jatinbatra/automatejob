import logging
import random
import time
from collections import defaultdict
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class RateLimiter:
    """Per-platform rate limiter with jitter to avoid detection."""

    # Default limits per platform
    DEFAULTS = {
        "greenhouse": {"max_per_hour": 30, "max_per_day": 200, "delay_range": (5, 10)},
        "lever": {"max_per_hour": 30, "max_per_day": 200, "delay_range": (5, 10)},
        "linkedin": {"max_per_hour": 5, "max_per_day": 25, "delay_range": (120, 300)},
        "climatebase": {"max_per_hour": 10, "max_per_day": 50, "delay_range": (30, 60)},
        "climatetechlist": {"max_per_hour": 10, "max_per_day": 50, "delay_range": (30, 60)},
    }

    def __init__(self):
        self._hourly_counts = defaultdict(list)  # platform -> [timestamps]
        self._daily_counts = defaultdict(list)

    def can_proceed(self, platform: str) -> bool:
        """Check if we can make another request for this platform."""
        limits = self.DEFAULTS.get(platform, {"max_per_hour": 10, "max_per_day": 50})
        now = datetime.now(timezone.utc)

        # Clean old entries
        hour_ago = now.timestamp() - 3600
        day_ago = now.timestamp() - 86400
        self._hourly_counts[platform] = [t for t in self._hourly_counts[platform] if t > hour_ago]
        self._daily_counts[platform] = [t for t in self._daily_counts[platform] if t > day_ago]

        if len(self._hourly_counts[platform]) >= limits["max_per_hour"]:
            logger.warning(f"Rate limit: {platform} hourly limit reached ({limits['max_per_hour']}/hr)")
            return False
        if len(self._daily_counts[platform]) >= limits["max_per_day"]:
            logger.warning(f"Rate limit: {platform} daily limit reached ({limits['max_per_day']}/day)")
            return False
        return True

    def record(self, platform: str):
        """Record a request for rate limiting."""
        now = datetime.now(timezone.utc).timestamp()
        self._hourly_counts[platform].append(now)
        self._daily_counts[platform].append(now)

    def wait(self, platform: str):
        """Wait the appropriate delay for a platform (with random jitter)."""
        limits = self.DEFAULTS.get(platform, {"delay_range": (5, 10)})
        delay_min, delay_max = limits["delay_range"]
        delay = random.uniform(delay_min, delay_max)
        logger.debug(f"Rate limiter: waiting {delay:.1f}s for {platform}")
        time.sleep(delay)

    def get_daily_count(self, platform: str) -> int:
        day_ago = datetime.now(timezone.utc).timestamp() - 86400
        self._daily_counts[platform] = [t for t in self._daily_counts[platform] if t > day_ago]
        return len(self._daily_counts[platform])

    def get_stats(self) -> dict:
        """Get current rate limit stats for all platforms."""
        stats = {}
        for platform in self.DEFAULTS:
            stats[platform] = {
                "hourly": len(self._hourly_counts.get(platform, [])),
                "daily": self.get_daily_count(platform),
                "max_hourly": self.DEFAULTS[platform]["max_per_hour"],
                "max_daily": self.DEFAULTS[platform]["max_per_day"],
            }
        return stats
