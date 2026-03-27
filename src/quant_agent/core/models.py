from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from quant_agent.core.enums import OrderStatus, Platform, Side


@dataclass(frozen=True)
class Outcome:
    outcome_id: str
    label: str
    price: float
    token_id: str | None = None


@dataclass(frozen=True)
class OrderBookLevel:
    price: float
    size: float


@dataclass(frozen=True)
class OrderBook:
    outcome_id: str
    bids: tuple[OrderBookLevel, ...]
    asks: tuple[OrderBookLevel, ...]
    timestamp: datetime = field(default_factory=datetime.utcnow)

    @property
    def best_bid(self) -> float:
        return self.bids[0].price if self.bids else 0.0

    @property
    def best_ask(self) -> float:
        return self.asks[0].price if self.asks else 1.0

    @property
    def mid_price(self) -> float:
        return (self.best_bid + self.best_ask) / 2

    @property
    def spread(self) -> float:
        return self.best_ask - self.best_bid


@dataclass(frozen=True)
class Market:
    market_id: str
    platform: Platform
    title: str
    outcomes: tuple[Outcome, ...]
    volume_24h: float
    liquidity: float
    end_date: datetime | None
    url: str
    slug: str = ""
    condition_id: str = ""


@dataclass(frozen=True)
class Signal:
    """A trading signal produced by a strategy."""

    strategy_name: str
    market: Market
    outcome: Outcome
    side: Side
    confidence: float
    target_price: float
    raw_edge: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict = field(default_factory=dict)


@dataclass
class OrderRequest:
    """A risk-approved, sized order ready for execution."""

    signal: Signal
    size_usdc: float
    size_shares: float
    limit_price: float
    order_type: str = "limit"


@dataclass
class Trade:
    """A completed trade record."""

    trade_id: str
    order_id: str
    strategy: str
    platform: Platform
    market_id: str
    market_title: str
    outcome_id: str
    outcome_label: str
    side: Side
    price: float
    size_usdc: float
    shares: float
    fee_usdc: float
    status: OrderStatus
    created_at: datetime
    filled_at: datetime | None = None


@dataclass
class Position:
    """A current holding."""

    position_id: str
    platform: Platform
    market_id: str
    market_title: str
    outcome_id: str
    outcome_label: str
    side: Side
    shares: float
    avg_entry_price: float
    current_price: float
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    is_open: bool = True
    opened_at: datetime = field(default_factory=datetime.utcnow)
    closed_at: datetime | None = None

    def update_pnl(self) -> None:
        if self.side == Side.BUY:
            self.unrealized_pnl = (self.current_price - self.avg_entry_price) * self.shares
        else:
            self.unrealized_pnl = (self.avg_entry_price - self.current_price) * self.shares
