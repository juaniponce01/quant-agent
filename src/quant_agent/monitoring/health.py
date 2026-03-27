from __future__ import annotations

import logging

from quant_agent.monitoring.alerts import AlertDispatcher
from quant_agent.portfolio.tracker import PortfolioTracker
from quant_agent.portfolio.wallet import WalletManager
from quant_agent.risk.dead_switch import DeadSwitch

logger = logging.getLogger(__name__)


async def send_health_report(
    alerts: AlertDispatcher,
    wallet: WalletManager,
    portfolio: PortfolioTracker,
    dead_switch: DeadSwitch,
    paper_trading: bool,
    running: bool,
) -> None:
    """Compile and send a health report."""
    balance = await wallet.get_balance()
    summary = portfolio.get_portfolio_summary()
    switch = dead_switch.get_status()

    report = (
        f"=== Health Report ===\n"
        f"Status: {'RUNNING' if running else 'STOPPED'}\n"
        f"Balance: ${balance:.2f}\n"
        f"Open positions: {summary['open_positions']}\n"
        f"Locked: ${summary['total_locked_usdc']:.2f}\n"
        f"Unrealized P&L: ${summary['unrealized_pnl']:.2f}\n"
        f"Realized P&L: ${summary['realized_pnl']:.2f}\n"
        f"Total P&L: ${summary['total_pnl']:.2f}\n"
        f"Dead switch: {'TRIGGERED' if switch['triggered'] else 'OK'}\n"
        f"Peak balance: ${switch['peak_balance']:.2f}\n"
        f"Drawdown: {switch['drawdown_pct']:.1%}\n"
        f"Paper trading: {paper_trading}"
    )

    await alerts.send_info(report)
