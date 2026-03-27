from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class RiskConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RISK_")

    max_drawdown_pct: float = 0.30
    kelly_fraction: float = 0.25
    max_position_pct: float = 0.10
    min_balance_usdc: float = 5.0
    max_open_positions: int = 20
    max_daily_trades: int = 50
    cooldown_after_loss_secs: int = 300


class StrategyConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="STRATEGY_")

    enabled_strategies: list[str] = ["near_resolution"]
    near_resolution_min_prob: float = 0.95
    near_resolution_max_prob: float = 0.99
    near_resolution_max_days: int = 7
    near_resolution_min_volume: float = 1000.0
    arbitrage_min_spread: float = 0.02


class ExchangeConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="POLYMARKET_")

    host: str = "https://clob.polymarket.com"
    private_key: SecretStr = SecretStr("")
    proxy_address: str | None = None
    signature_type: int = 0
    chain_id: int = 137


class MonitoringConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TELEGRAM_")

    bot_token: SecretStr | None = None
    chat_id: str | None = None
    alert_on_trade: bool = True
    alert_on_error: bool = True
    health_report_interval_hours: int = 1


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", env_file=".env", env_file_encoding="utf-8")

    exchange: ExchangeConfig = ExchangeConfig()
    risk: RiskConfig = RiskConfig()
    strategy: StrategyConfig = StrategyConfig()
    monitoring: MonitoringConfig = MonitoringConfig()

    database_url: str = "sqlite+aiosqlite:///data/quant_agent.db"
    data_collection_interval_secs: int = 30
    strategy_evaluation_interval_secs: int = 60
    risk_check_interval_secs: int = 10
    reconciliation_interval_secs: int = 300
    log_level: str = "INFO"
    paper_trading: bool = True


def load_config(yaml_path: str | None = None) -> AppConfig:
    """Load config from YAML file, overlaid with environment variables."""
    overrides: dict = {}

    if yaml_path:
        path = Path(yaml_path)
        if path.exists():
            with open(path) as f:
                raw = yaml.safe_load(f) or {}
            overrides = raw

    nested_keys = ("exchange", "risk", "strategy", "monitoring")
    nested_overrides = {}
    top_overrides = {}

    for k, v in overrides.items():
        if k in nested_keys and isinstance(v, dict):
            nested_overrides[k] = v
        else:
            top_overrides[k] = v

    exchange_cfg = ExchangeConfig(**nested_overrides.get("exchange", {}))
    risk_cfg = RiskConfig(**nested_overrides.get("risk", {}))
    strategy_cfg = StrategyConfig(**nested_overrides.get("strategy", {}))
    monitoring_cfg = MonitoringConfig(**nested_overrides.get("monitoring", {}))

    return AppConfig(
        exchange=exchange_cfg,
        risk=risk_cfg,
        strategy=strategy_cfg,
        monitoring=monitoring_cfg,
        **top_overrides,
    )
