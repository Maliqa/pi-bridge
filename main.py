"""
PI Bridge - Universal Industrial Protocol Gateway
Entry point

Run:
  python main.py
  python main.py --config config/tags_simulator.yaml
  python main.py --config config/tags_simulator.yaml --port 8000
"""

import asyncio
import argparse
import uvicorn
from core.engine import UniversalBridge
from core.logger import get_logger
from dashboard.app import app, set_bridge

logger = get_logger("main")


def parse_args():
    parser = argparse.ArgumentParser(description="PI Bridge")
    parser.add_argument("--config", default="config/tags.yaml")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0")
    return parser.parse_args()


async def main():
    args = parse_args()

    logger.info("=" * 55)
    logger.info("  PI Bridge — Universal Industrial Gateway v1.0.0")
    logger.info(f"  Config : {args.config}")
    logger.info(f"  API    : http://localhost:{args.port}")
    logger.info("=" * 55)

    bridge = UniversalBridge(config_path=args.config)
    set_bridge(bridge)

    engine_task = asyncio.create_task(bridge.run())

    config = uvicorn.Config(
        app=app,
        host=args.host,
        port=args.port,
        log_level="warning",
    )
    server = uvicorn.Server(config)

    try:
        await server.serve()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        engine_task.cancel()
        await bridge.stop()


if __name__ == "__main__":
    asyncio.run(main())
