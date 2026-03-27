import asyncio
import sys

from quant_agent.config import load_config
from quant_agent.app import QuantAgent
from quant_agent.utils.logging_setup import setup_logging


def main() -> None:
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config/default.yaml"
    config = load_config(config_path)

    setup_logging(config.log_level)

    agent = QuantAgent(config)
    asyncio.run(agent.run())


if __name__ == "__main__":
    main()
