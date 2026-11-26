"""Provider health tracking with a small circuit breaker."""

from __future__ import annotations

import time
from threading import Lock

from .config import SearchConfig
from .errors import ProviderError, ProviderRateLimited, ProviderTimeout
from .models import ProviderHealth


class HealthTracker:
    def __init__(self, config: SearchConfig) -> None:
        self.config = config
        self._health: dict[str, ProviderHealth] = {}
        self._opened_at: dict[str, float] = {}
        self._recent: dict[str, list[bool]] = {}
        self._lock = Lock()

    def get(self, name: str) -> ProviderHealth:
        with self._lock:
            return self._health.setdefault(name, ProviderHealth(name=name))

    def is_available(self, name: str) -> bool:
        health = self.get(name)
        now = time.monotonic()
        with self._lock:
            if health.state == "open":
                opened = self._opened_at.get(name, now)
                if now - opened >= self.config.circuit_cooldown:
                    health.state = "half_open"
                    return True
                return False
            return True

    def record_success(self, name: str, latency_ms: float, result_count: int) -> None:
        health = self.get(name)
        with self._lock:
            health.requests += 1
            health.successes += 1
            recent = self._recent.setdefault(name, [])
            recent.append(False)
            del recent[:-self.config.failure_threshold]
            health.latencies.append(latency_ms)
            health.last_success = time.time()
            if result_count == 0:
                health.empty_results += 1
            if health.state in {"degraded", "half_open", "open"}:
                health.state = "healthy"
                self._opened_at.pop(name, None)

    def record_failure(self, name: str, error: Exception) -> None:
        health = self.get(name)
        with self._lock:
            health.requests += 1
            health.failures += 1
            health.last_failure = time.time()
            if isinstance(error, ProviderTimeout):
                health.timeouts += 1
            if isinstance(error, ProviderRateLimited):
                health.rate_limited += 1
            recent = self._recent.setdefault(name, [])
            recent.append(True)
            del recent[:-self.config.failure_threshold]
            if len(recent) >= self.config.failure_threshold and all(recent):
                health.state = "open"
                self._opened_at[name] = time.monotonic()
            elif health.state == "healthy":
                health.state = "degraded"

    def snapshot(self, names: list[str]) -> dict[str, dict[str, object]]:
        return {name: self.get(name).to_dict() for name in names}
