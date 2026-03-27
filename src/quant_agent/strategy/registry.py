from __future__ import annotations

from quant_agent.strategy.base import Strategy

_REGISTRY: dict[str, type[Strategy]] = {}


def register_strategy(cls: type[Strategy]) -> type[Strategy]:
    """Decorator to register a strategy class."""
    _REGISTRY[cls.name.fget(cls)] = cls  # type: ignore[attr-defined]
    return cls


def get_strategy_class(name: str) -> type[Strategy] | None:
    return _REGISTRY.get(name)


def get_all_registered() -> dict[str, type[Strategy]]:
    return dict(_REGISTRY)
