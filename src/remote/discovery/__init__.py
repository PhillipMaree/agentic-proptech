from src.remote._common.server import serve
from src.remote.discovery.agent import DiscoveryAgentExecutor
from src.remote.discovery.skills import agent_card


async def run() -> None:
    executor = await DiscoveryAgentExecutor.create()
    await serve(executor, agent_card, agent_name="discovery", service_name="proptech-discovery")
