import json
import traceback
from typing import Any

from langchain.agents.middleware import AgentMiddleware, AgentState, hook_config
from langchain.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from src.remote.discovery.models import DiscoveryAnswer
from src.utils import logger

log = logger(__name__)


class ReasoningMiddleware(AgentMiddleware):
    def parse_content(self, content: Any) -> dict:
        try:
            data = json.loads(content if isinstance(content, str) else json.dumps(content))
            return {"state": data["state"], "content": data["content"]}
        except (json.JSONDecodeError, KeyError, TypeError):
            # Not the structured envelope (e.g. an intermediate tool-calling turn).
            return {"state": "working", "content": content}

    @hook_config(can_jump_to=["model", "end"])
    def after_model(self, state: AgentState, runtime: Runtime, config: RunnableConfig | None = None) -> dict[str, Any] | None:
        message = state["messages"][-1]
        if not message.content:
            return None
        response = self.parse_content(message.content)
        if response["state"] == "input_required":
            user_input = interrupt(response["content"])
            return {"messages": [HumanMessage(content=user_input)], "state": response["state"], "content": user_input, "jump_to": "model"}
        if response["state"] == "completed":
            return {"state": response["state"], "jump_to": "end"}
        return None


class ReportingMiddleware(AgentMiddleware):
    @hook_config(can_jump_to=["end"])
    def after_agent(self, state: AgentState, runtime: Runtime, config: RunnableConfig | None = None) -> dict[str, Any] | None:
        try:
            if not isinstance(state.get("structured_response"), DiscoveryAnswer):
                return None
            result: DiscoveryAnswer = state["structured_response"]
            data = json.loads(json.dumps(result.model_dump(), default=str))
            return {"state": "completed", "content": data}
        except Exception:
            log.exception("discovery reporting failed")
            return {"state": "failed", "content": {"error": traceback.format_exc()}}
