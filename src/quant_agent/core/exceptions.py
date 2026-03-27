class QuantAgentError(Exception):
    """Base exception for quant-agent."""


class ExchangeError(QuantAgentError):
    """Error communicating with an exchange."""


class InsufficientBalanceError(QuantAgentError):
    """Not enough funds to execute an order."""


class RiskLimitExceeded(QuantAgentError):
    """A risk check failed."""


class DeadSwitchTriggered(QuantAgentError):
    """The dead man's switch has been triggered."""


class ConfigError(QuantAgentError):
    """Invalid configuration."""


class OrderRejected(QuantAgentError):
    """Order was rejected by risk checks or exchange."""
