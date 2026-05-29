from src.remote._common.server import serve
from src.remote.orchestrator.agent import OrchestratorAgentExecutor
from src.remote.orchestrator.skills import agent_card


async def run() -> None:
    executor = await OrchestratorAgentExecutor.create()
    await serve(executor, agent_card, agent_name="orchestrator", service_name="proptech-orchestrator")
