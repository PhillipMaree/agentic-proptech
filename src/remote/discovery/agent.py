from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ToolRetryMiddleware
from langgraph.graph import END, StateGraph

from src.remote.discovery.middleware import ReasoningMiddleware, ReportingMiddleware
from src.remote.discovery.models import DiscoveryAnswer
from src.remote.discovery.prompts import REASONING_PROMPT, REPORTING_PROMPT
from src.remote.discovery.tools import get_tools
from src.utils.agent import Agent, AgentBuilder, AgentState, Executor
from src.utils.config import get_config


class DiscoveryAgentBuilder(AgentBuilder):
    def compile(self):
        self.validate()

        reasoning_agent = create_agent(
            state_schema=self._state,
            model=self._model,
            tools=self._tools,
            system_prompt=REASONING_PROMPT,
            middleware=[ReasoningMiddleware(), ToolRetryMiddleware()],
        )

        reporting_agent = create_agent(
            state_schema=self._state,
            model=self._model,
            response_format=DiscoveryAnswer,
            system_prompt=REPORTING_PROMPT,
            middleware=[ReportingMiddleware(), ToolRetryMiddleware()],
        )

        workflow = (
            StateGraph(self._state)
            .add_node("reasoning_agent", reasoning_agent)
            .add_node("reporting_agent", reporting_agent)
            .set_entry_point("reasoning_agent")
            .add_edge("reasoning_agent", "reporting_agent")
            .add_edge("reporting_agent", END)
        )
        return workflow.compile(name=self._name, checkpointer=self._checkpointer)


class DiscoveryAgentState(AgentState):
    state: str
    content: Any


class DiscoveryAgent(Agent):
    async def create_agent(self) -> AgentBuilder:
        cfg = get_config().agent_config_by_name("discovery")
        return (
            DiscoveryAgentBuilder(name=cfg.name)
            .with_state(state=DiscoveryAgentState)
            .with_tools(tools=get_tools())
            .with_model(llm=cfg.llm)
            .with_checkpointer(checkpointer=self.checkpointer)
            .build()
        )


class DiscoveryAgentExecutor(Executor):
    agent_name = "discovery"
    skill_id = "building_discovery"

    async def link_agent(self):
        return await DiscoveryAgent.create()
