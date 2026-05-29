import asyncio
from abc import ABC, abstractmethod
from collections.abc import AsyncIterable
from typing import Any, Self

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import DataPart, Part, TaskState, TextPart, UnsupportedOperationError
from a2a.utils import new_agent_parts_message, new_agent_text_message, new_task
from a2a.utils.errors import ServerError
from langchain.agents import AgentState as _AgentState
from langchain.chat_models import init_chat_model
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from src.utils import logger
from src.utils.audit import audit_a2a
from src.utils.auth import DEV_NOAUTH, AuthError, dev_principal, validate_token
from src.utils.authz import allow_invoke
from src.utils.config import Llm, get_config
from src.utils.debug import BColors, verbose
from src.utils.redis_db import Checkpointer
from src.utils.request_context import get_bearer, set_bearer, set_principal, set_thread

log = logger(__name__)


class AgentBuilder(ABC):
    def __init__(self, name: str):
        self._name = name
        self._state: Any = None
        self._tools: Any = None
        self._model: Any = None
        self._checkpointer: Any = None
        self._compiled_graph: Any = None

    def with_state(self, state: Any):
        self._state = state
        return self

    def with_tools(self, tools: list):
        self._tools = tools
        return self

    def with_model(self, llm: Llm):
        """Bind the model to the platform LiteLLM proxy (OpenAI-compatible).

        Routing is by model name; auth is the LiteLLM master key. All PII masking
        and token/spend tracking happen inside LiteLLM — agents never hold a
        provider key.
        """
        gw = get_config().gateway
        self._model = init_chat_model(
            model=llm.model,
            model_provider="openai",
            temperature=llm.temperature,
            base_url=f"{gw.url}/v1",
            api_key=gw.api_key.get_secret_value(),
        )
        return self

    def with_checkpointer(self, checkpointer: Any = None):
        self._checkpointer = InMemorySaver() if checkpointer is None else checkpointer
        return self

    def validate(self):
        if not self._state:
            raise ValueError(404, "State must be defined")
        if not self._model:
            raise ValueError(404, "Model not configured")

    def build(self):
        self._compiled_graph = self.compile()
        return self._compiled_graph

    @abstractmethod
    def compile(self):
        """Subclasses construct nodes/edges and return the compiled graph."""
        ...


class AgentState(_AgentState): ...


class Agent(ABC):
    agent: Any
    callback: Any

    def __init__(self):
        super().__init__()
        self._redis_cm: Any = None

    @classmethod
    async def create(cls) -> Self:
        self = cls()
        self._redis_cm = await Checkpointer.create()
        self.agent = await self.create_agent()
        self.callback = UsageMetadataCallbackHandler()
        return self

    @property
    def checkpointer(self):
        return self._redis_cm._checkpointer

    @abstractmethod
    async def create_agent(self) -> AgentBuilder:
        """Subclasses implement graph construction."""
        ...

    async def astream(self, query: str, session_id: str, user_input: str | None = None) -> AsyncIterable[dict[str, Any]]:
        inputs: Any = Command(resume=user_input) if user_input else {"messages": [HumanMessage(content=query)]}
        config = {"configurable": {"thread_id": session_id}, "callbacks": [self.callback]}

        async for ns, _, chunk in self.agent.astream(inputs, config, stream_mode=["values"], subgraphs=True):
            node = next(iter(chunk))
            payload = chunk[node]
            if payload is None:
                continue

            if "__interrupt__" in chunk:
                yield {"is_task_complete": False, "require_user_input": True, "message": chunk["__interrupt__"][0].value}
                continue

            if ns and (isinstance(payload, list) or payload.get("messages")):
                message = payload[-1] if isinstance(payload, list) else payload.get("messages")[-1]
                if isinstance(message, AIMessage) and message.tool_calls:
                    names = "; ".join(tc["name"] for tc in message.tool_calls)
                    yield {"is_task_complete": False, "require_user_input": False, "message": f"calling tools: [{names}]"}
                elif isinstance(message, ToolMessage):
                    yield {"is_task_complete": False, "require_user_input": False, "message": f"processing tool result: [{message.name}]"}

        yield await self.get_agent_response(config)

    async def get_agent_response(self, config: dict[str, Any]) -> dict[str, Any]:
        checkpoint = await self.checkpointer.aget_tuple(config)
        channel_values = checkpoint.checkpoint["channel_values"]
        state = channel_values.get("state")
        content = channel_values.get("content")
        return {
            "is_task_complete": state == "completed",
            "require_user_input": False,
            "message": {"result": content},
        }


class Executor(AgentExecutor, ABC):
    """Base A2A executor. Enforces inbound auth (validate bearer for THIS agent's
    audience + OPA skill check) before running the agent, and stashes the Principal
    so downstream hops can mint narrowed tokens."""

    agent_name: str = ""
    skill_id: str = ""

    def __init__(self):
        self.agent = None

    @classmethod
    async def create(cls) -> Self:
        self = cls()
        self.agent = await self.link_agent()
        return self

    @abstractmethod
    async def link_agent(self): ...

    def _realm(self) -> str:
        return get_config().keycloak.issuer.rsplit("/realms/", 1)[-1]

    async def _authenticate(self, updater: TaskUpdater, task) -> bool:
        if DEV_NOAUTH:
            set_principal(dev_principal())
            return True
        audience = get_config().agent_config_by_name(self.agent_name).audience
        try:
            principal = validate_token(get_bearer() or "", audience=audience)
            allowed, reason = await allow_invoke(principal, self.skill_id)
            audit_a2a(principal, self._realm(), self.agent_name, self.skill_id, allowed, reason)
            if not allowed:
                await updater.update_status(
                    TaskState.failed,
                    new_agent_text_message(f"authorization denied: {reason}", task.context_id, task.id),
                    final=True,
                )
                return False
            set_principal(principal)
            return True
        except AuthError as e:
            verbose(msg=f"auth rejected: {e}", color=BColors.RED)
            await updater.update_status(
                TaskState.failed,
                new_agent_text_message(f"unauthenticated: {e}", task.context_id, task.id),
                final=True,
            )
            return False

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task
        if not task:
            task = new_task(context.message)  # type: ignore[arg-type]
            await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)

        set_thread(task.context_id)
        # Primary: bearer captured from the Authorization header by the HTTP
        # middleware. Fallback: token carried in message metadata (survives task
        # boundaries the contextvar may not).
        if not get_bearer() and context.message and context.message.metadata:
            set_bearer(context.message.metadata.get("access_token"))
        if not await self._authenticate(updater, task):
            return

        session_id = task.context_id
        query = context.get_user_input()
        user_input = context.message.metadata.get("user_input") if context.message and context.message.metadata else None

        try:
            async for item in self.agent.astream(query=query, session_id=session_id, user_input=user_input):
                message = item["message"]
                if item["is_task_complete"]:
                    verbose(msg=f"TaskState.completed: {message}", color=BColors.YELLOW)
                    await updater.update_status(
                        TaskState.completed,
                        new_agent_parts_message([Part(root=DataPart(data=message))], task.context_id, task.id),
                        final=True,
                    )
                    break
                if item["require_user_input"]:
                    verbose(msg=f"TaskState.input_required: {message}", color=BColors.YELLOW)
                    await updater.update_status(
                        TaskState.input_required,
                        new_agent_parts_message([Part(root=TextPart(text=str(message)))], task.context_id, task.id),
                    )
                    break
                await updater.update_status(TaskState.working, new_agent_text_message(str(message), task.context_id, task.id))
        except (asyncio.CancelledError, GeneratorExit):
            raise
        except Exception as e:
            log.exception(f"error while streaming the response: {e}")
            raise

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise ServerError(error=UnsupportedOperationError())
