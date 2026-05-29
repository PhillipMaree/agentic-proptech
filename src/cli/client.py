"""Terminal driver for the agents — bypasses the frontend.

Talks A2A to the orchestrator (default) or discovery directly, and handles the
clarifying-question (`input-required`) loop interactively. Set breakpoints in the
agent code and step through while this drives requests.

Examples (with the stack up in Compose, PROPTECH_DEV_NOAUTH=1):
    uv run python -m src.cli.client "how many office buildings in Berlin?"
    uv run python -m src.cli.client --target discovery "tell me about ACM-001"

Auth: with PROPTECH_DEV_NOAUTH=1 no token is needed. Otherwise pass a real bearer
via PROPTECH_TOKEN=<access_token>.
"""

from __future__ import annotations

import asyncio
import os
from uuid import uuid4

import click

from src.utils.a2a_client import A2AClient
from src.utils.config import get_config
from src.utils.debug import BColors, verbose


async def drive(target: str, query: str) -> None:
    cfg = get_config().agent_config_by_name(target)
    base_url = f"http://localhost:{cfg.port}"
    token = os.environ.get("PROPTECH_TOKEN")
    session = str(uuid4())

    user_input: str | None = None
    while True:
        last: dict | None = None
        async with A2AClient(base_url=base_url, session_id=session, bearer=token, thread_id=session) as client:
            async for evt in client.astream(query=query, user_input=user_input):
                verbose(msg=f"[{evt['state']}] {evt['message']}", color=BColors.CYAN)
                last = evt

        if last and last["state"] == "input-required":
            user_input = await asyncio.to_thread(input, "?> ")
            query = ""  # resume: the agent uses user_input, not query
            continue
        break

    verbose(msg=f"final: {last}", color=BColors.GREEN)


@click.command(help="Drive the proptech agents from the terminal.")
@click.argument("query", default="how many office buildings in Berlin?")
@click.option(
    "--target",
    default="orchestrator",
    type=click.Choice(["orchestrator", "discovery"]),
    show_default=True,
    help="which agent to call",
)
def main(query: str, target: str) -> None:
    asyncio.run(drive(target, query))


if __name__ == "__main__":
    main()
