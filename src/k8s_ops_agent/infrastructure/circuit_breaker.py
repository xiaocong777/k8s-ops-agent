from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

_breakers: dict[str, "CircuitBreaker"] = {}


@dataclass
class CircuitBreaker:
    scope: str
    failure_threshold: int = 3
    recovery_seconds: int = 60
    failure_count: int = 0
    opened_at: datetime | None = None

    def allow_request(self) -> bool:
        if self.opened_at is None:
            return True
        return datetime.utcnow() - self.opened_at >= timedelta(seconds=self.recovery_seconds)

    def record_success(self) -> None:
        self.failure_count = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.opened_at = datetime.utcnow()


def get_circuit_breaker(
    scope: str,
    failure_threshold: int = 3,
    recovery_seconds: int = 60,
) -> CircuitBreaker:
    breaker = _breakers.get(scope)
    if breaker is None:
        breaker = CircuitBreaker(
            scope=scope,
            failure_threshold=failure_threshold,
            recovery_seconds=recovery_seconds,
        )
        _breakers[scope] = breaker
    return breaker


def reset_circuit_breakers() -> None:
    _breakers.clear()
