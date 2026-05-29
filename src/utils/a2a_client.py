from typing import Any
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.types import Message, Part, Role, Task, TaskState, TextPart
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH

from src.utils import logger
from src.utils.debug import BColors, verbose

log = logger(__name__)


class A2AClient:
    """Thin A2A client. Attaches a Bearer token (audience-bound, from token
    exchange) and a thread id on every call — tenant rides inside the token."""

    def __init__(
        self,
        base_url: str,
        session_id: str,
        bearer: str | None = None,
        thread_id: str | None = None,
        timeout_s: float = 600.0,
        streaming: bool = True,
    ):
        self._base_url = base_url
        self._timeout_s = timeout_s
        self._session_id = session_id
        self._streaming = streaming
        self._bearer = bearer
        self._thread_id = thread_id or session_id
        self._client: Any = None
        self._httpx_client: httpx.AsyncClient | None = None

    def _headers(self) -> dict[str, str]:
        headers = {"x-thread-id": self._thread_id}
        if self._bearer:
            headers["Authorization"] = f"Bearer {self._bearer}"
        return headers

    async def __aenter__(self):
        self._httpx_client = httpx.AsyncClient(timeout=self._timeout_s, headers=self._headers())

        verbose(msg="#-----------Fetch Agent Card------------#", color=BColors.BG_MAGENTA)
        resolver = A2ACardResolver(httpx_client=self._httpx_client, base_url=self._base_url)
        agent_card = await resolver.get_agent_card(relative_card_path=AGENT_CARD_WELL_KNOWN_PATH)
        verbose(msg="#---------------------------------------#", color=BColors.BG_MAGENTA)

        config = ClientConfig(streaming=self._streaming, httpx_client=self._httpx_client)
        factory = ClientFactory(config=config)
        self._client = factory.create(card=agent_card)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._httpx_client is not None:
            await self._httpx_client.aclose()
            self._httpx_client = None
        self._client = None

    def request(self, query: str, message_id: str | None = None, user_input: str | None = None) -> Message:
        if message_id is None:
            message_id = str(uuid4())
        # access_token is also carried in metadata as a reliable fallback to the
        # Authorization header across the server's streaming task boundary.
        return Message(
            role=Role.user,
            context_id=self._session_id,
            message_id=message_id,
            parts=[Part(root=TextPart(text=query))],
            metadata={"user_input": user_input, "access_token": self._bearer},
        )

    def handler(self, event: Any) -> dict:
        state = event.status.state.value if hasattr(event, "status") else TaskState.unknown

        if hasattr(event.status, "message") and event.status.message:
            root = event.status.message.parts[0].root
            message = root.text if isinstance(root, TextPart) else root.data
        else:
            message = f"task {getattr(event, 'id', None)} {event.status.state.value}"

        return {"state": state, "message": message}

    async def astream(self, query: str, message_id: str | None = None, user_input: str | None = None):
        request = self.request(query=query, message_id=message_id, user_input=user_input)
        if self._streaming:
            async for events in self._client.send_message(request=request):
                for event in events:
                    if isinstance(event, Task):
                        yield self.handler(event=event)
