#!/usr/bin/env python3
"""Export trade history to CSV."""

import asyncio
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from quant_agent.config import load_config
from quant_agent.data.store import DataStore


async def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config/default.yaml"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "trades_export.csv"
    config = load_config(config_path)

    store = DataStore(config.database_url)
    await store.initialize()

    trades = await store.get_trades(limit=10000)

    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "trade_id", "created_at", "strategy", "platform", "market_title",
            "outcome_label", "side", "price", "shares", "size_usdc",
            "fee_usdc", "status",
        ])
        for t in trades:
            writer.writerow([
                t.trade_id, t.created_at, t.strategy, t.platform.value,
                t.market_title, t.outcome_label, t.side.value, t.price,
                t.shares, t.size_usdc, t.fee_usdc, t.status.value,
            ])

    print(f"Exported {len(trades)} trades to {output_path}")
    await store.close()


if __name__ == "__main__":
    asyncio.run(main())
