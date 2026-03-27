from enum import Enum


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class Platform(str, Enum):
    POLYMARKET = "polymarket"


class OrderStatus(str, Enum):
    PENDING = "pending"
    OPEN = "open"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class SignalAction(str, Enum):
    OPEN_LONG = "open_long"
    CLOSE_LONG = "close_long"
    OPEN_SHORT = "open_short"
    CLOSE_SHORT = "close_short"


class StrategyType(str, Enum):
    NEAR_RESOLUTION = "near_resolution"
    INTRA_PLATFORM_ARBITRAGE = "intra_platform_arbitrage"
    MARKET_MAKING = "market_making"
