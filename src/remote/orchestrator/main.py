import asyncio

from src.remote.orchestrator import run


async def main() -> None:
    await run()


if __name__ == "__main__":
    asyncio.run(main())
