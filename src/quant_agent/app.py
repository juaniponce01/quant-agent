from __future__ import annotations

import asyncio
import logging
import signal

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from quant_agent.config import AppConfig
from quant_agent.data.cache import PriceCache
from quant_agent.data.collector import DataCollector
from quant_agent.data.store import DataStore
from quant_agent.exchange.base import ExchangeAdapter
from quant_agent.exchange.factory import create_exchange
from quant_agent.execution.engine import ExecutionEngine
from quant_agent.monitoring.alerts import AlertDispatcher
from quant_agent.monitoring.health import send_health_report
from quant_agent.portfolio.tracker import PortfolioTracker
from quant_agent.portfolio.wallet import WalletManager
from quant_agent.risk.manager import RiskManager
from quant_agent.strategy.engine import StrategyEngine

logger = logging.getLogger(__name__)


class QuantAgent:
    """Main orchestrator: wires all components and runs the trading loop."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.running = False

        # Components (initialized in _startup)
        self.exchange: ExchangeAdapter = create_exchange(config)
        self.store = DataStore(config.database_url)
        self.cache = PriceCache()
        self.collector = DataCollector(self.exchange, self.cache, self.store)
        self.risk_manager = RiskManager(config.risk)
        self.strategy_engine = StrategyEngine(config.strategy)
        self.execution_engine = ExecutionEngine(self.exchange, self.store)
        self.portfolio = PortfolioTracker(self.store)
        self.wallet = WalletManager(self.exchange, self.store)
        self.alerts = AlertDispatcher(config.monitoring)
        self.scheduler: AsyncIOScheduler | None = None

    async def run(self) -> None:
        """Main entry point: startup, schedule, run until stopped."""
        await self._startup()
        if not self.running:
            return

        self._setup_scheduler()
        self.scheduler.start()  # type: ignore[union-attr]

        logger.info("Bot is running. Press Ctrl+C to stop.")

        # Set up signal handlers for graceful shutdown
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self._shutdown()))

        # Keep running until stopped
        try:
            while self.running:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        finally:
            await self._shutdown()

    async def _startup(self) -> None:
        """Initialize all components."""
        logger.info("=== Starting Quant Agent ===")
        logger.info(f"Paper trading: {self.config.paper_trading}")

        # 1. Initialize database
        await self.store.initialize()

        # 2. Connect to exchange
        try:
            await self.exchange.connect()
            logger.info("Connected to exchange")
        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            await self.alerts.send_critical(f"Cannot connect to Polymarket: {e}")
            self.running = False
            return

        # 3. Check initial balance
        balance = await self.wallet.get_balance()
        logger.info(f"Initial balance: ${balance:.2f}")

        # 4. Initialize dead man's switch
        triggered = self.risk_manager.update_balance(balance)
        if triggered:
            await self.alerts.send_critical(
                f"Dead man's switch triggered on startup! Balance: ${balance:.2f}"
            )
            self.running = False
            return

        # 5. Load strategies
        self.strategy_engine.load_strategies()

        # 6. Load existing positions
        await self.portfolio.initialize()

        # 7. Notify
        summary = self.portfolio.get_portfolio_summary()
        await self.alerts.send_info(
            f"Bot started.\n"
            f"Balance: ${balance:.2f}\n"
            f"Open positions: {summary['open_positions']}\n"
            f"Paper trading: {self.config.paper_trading}"
        )

        self.running = True

    def _setup_scheduler(self) -> None:
        """Configure periodic tasks."""
        self.scheduler = AsyncIOScheduler()

        self.scheduler.add_job(
            self._task_collect_data,
            IntervalTrigger(seconds=self.config.data_collection_interval_secs),
            id="collect_data",
            name="Data collection",
        )

        self.scheduler.add_job(
            self._task_evaluate_strategies,
            IntervalTrigger(seconds=self.config.strategy_evaluation_interval_secs),
            id="evaluate_strategies",
            name="Strategy evaluation",
        )

        self.scheduler.add_job(
            self._task_risk_check,
            IntervalTrigger(seconds=self.config.risk_check_interval_secs),
            id="risk_check",
            name="Risk check",
        )

        self.scheduler.add_job(
            self._task_health_report,
            IntervalTrigger(
                hours=self.config.monitoring.health_report_interval_hours
            ),
            id="health_report",
            name="Health report",
        )

        self.scheduler.add_job(
            self._task_daily_reset,
            CronTrigger(hour=0, minute=0),
            id="daily_reset",
            name="Daily reset",
        )

    # --- Periodic Tasks ---

    async def _task_collect_data(self) -> None:
        if not self.running:
            return
        try:
            snapshot = await self.collector.collect()
            logger.debug(f"Collected {len(snapshot.markets)} markets")
        except Exception as e:
            logger.error(f"Data collection failed: {e}")

    async def _task_evaluate_strategies(self) -> None:
        """THE CORE TRADING LOOP."""
        if not self.running:
            return

        try:
            # 1. Get latest data
            snapshot = await self.cache.get_latest()
            if snapshot is None:
                logger.warning("No market data available, skipping")
                return

            # 2. Generate signals from all strategies
            signals = await self.strategy_engine.evaluate_all(snapshot)
            if not signals:
                return

            logger.info(f"Generated {len(signals)} signals")

            # 3. Process each signal through risk + execution
            balance = snapshot.balance
            open_positions = self.portfolio.get_open_positions()
            executed = 0

            for sig in signals:
                order = self.risk_manager.check_pre_trade(sig, balance, open_positions)
                if order is None:
                    continue

                result = await self.execution_engine.execute(order)

                if result.success and result.trade:
                    executed += 1
                    self.risk_manager.record_trade()
                    self.portfolio.add_trade(result.trade)

                    if self.config.monitoring.alert_on_trade:
                        await self.alerts.send_trade(result.trade)

                    # Update balance after trade
                    balance -= order.size_usdc
                elif not result.success:
                    logger.warning(f"Execution failed: {result.error}")

            if executed > 0:
                logger.info(f"Executed {executed} trades this cycle")
                await self.portfolio.save_all()

        except Exception as e:
            logger.error(f"Strategy evaluation failed: {e}", exc_info=True)
            if self.config.monitoring.alert_on_error:
                await self.alerts.send_error(f"Strategy evaluation error: {e}")

    async def _task_risk_check(self) -> None:
        if not self.running:
            return

        try:
            balance = await self.wallet.get_balance()
            triggered = self.risk_manager.update_balance(balance)

            if triggered:
                await self._emergency_shutdown()

        except Exception as e:
            logger.error(f"Risk check failed: {e}")

    async def _task_health_report(self) -> None:
        try:
            await send_health_report(
                alerts=self.alerts,
                wallet=self.wallet,
                portfolio=self.portfolio,
                dead_switch=self.risk_manager.dead_switch,
                paper_trading=self.config.paper_trading,
                running=self.running,
            )
        except Exception as e:
            logger.error(f"Health report failed: {e}")

    async def _task_daily_reset(self) -> None:
        self.risk_manager.reset_daily()
        logger.info("Daily counters reset")

    async def _emergency_shutdown(self) -> None:
        """Cancel all orders, stop trading. DO NOT close positions."""
        self.running = False
        logger.critical("=== EMERGENCY SHUTDOWN ===")

        try:
            await self.exchange.cancel_all_orders()
        except Exception as e:
            logger.error(f"Failed to cancel orders: {e}")

        await self.alerts.send_critical(
            f"EMERGENCY SHUTDOWN\n"
            f"Reason: {self.risk_manager.dead_switch.trigger_reason}\n"
            f"All open orders cancelled.\n"
            f"Existing positions left open (may resolve).\n"
            f"Manual restart required."
        )

    async def _shutdown(self) -> None:
        """Graceful shutdown."""
        logger.info("=== Shutting down ===")
        self.running = False

        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=False)

        try:
            await self.exchange.disconnect()
        except Exception:
            pass

        try:
            await self.portfolio.save_all()
        except Exception:
            pass

        try:
            await self.store.close()
        except Exception:
            pass

        logger.info("Shutdown complete")
