#!/usr/bin/env python3
"""Quick script to check the bot's current balance and position status."""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from quant_agent.config import load_config
from quant_agent.data.store import DataStore
from quant_agent.exchange.factory import create_exchange


async def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config/default.yaml"
    config = load_config(config_path)

    # Force real exchange (not paper) for balance check
    config.paper_trading = False

    exchange = create_exchange(config)
    store = DataStore(config.database_url)

    try:
        await store.initialize()
        await exchange.connect()

        balance = await exchange.get_balance()
        positions = await store.get_open_positions()
        trades = await store.get_trades(limit=10)

        print(f"\n{'='*50}")
        print(f"  QUANT AGENT - Balance Report")
        print(f"{'='*50}")
        print(f"  Available USDC: ${balance:.2f}")
        print(f"  Open positions: {len(positions)}")

        if positions:
            total_locked = sum(p.avg_entry_price * p.shares for p in positions)
            total_unrealized = sum(p.unrealized_pnl for p in positions)
            print(f"  Locked in positions: ${total_locked:.2f}")
            print(f"  Unrealized P&L: ${total_unrealized:.2f}")
            print(f"  Estimated total: ${balance + total_locked:.2f}")

            print(f"\n  Open Positions:")
            for p in positions:
                print(
                    f"    {p.side.value.upper()} {p.shares:.2f} @ ${p.avg_entry_price:.4f} "
                    f"| {p.market_title[:40]} ({p.outcome_label})"
                )

        if trades:
            print(f"\n  Recent Trades (last {len(trades)}):")
            for t in trades:
                print(
                    f"    [{t.created_at:%Y-%m-%d %H:%M}] "
                    f"{t.side.value.upper()} {t.shares:.2f} @ ${t.price:.4f} "
                    f"| {t.strategy} | ${t.size_usdc:.2f}"
                )

        print(f"{'='*50}\n")

    finally:
        await exchange.disconnect()
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
