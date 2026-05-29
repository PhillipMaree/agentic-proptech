from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from src.utils import logger
from src.utils.config import get_config

log = logger(__name__)


class Checkpointer(AsyncRedisSaver):
    """Redis-backed LangGraph checkpointer. Durable threads enable the
    `input_required` follow-up loop to resume across A2A turns.

    Reuses the platform Redis on a dedicated DB index (cfg.redis.db). NOTE: the
    checkpoint stores the raw conversation (PII masking happens at LiteLLM, not in
    agent memory) — dev-only; set a TTL before any shared use.
    """

    @classmethod
    async def create(cls):
        r = get_config().redis
        redis_url = f"redis://{r.host}:{r.port}/{r.db}"
        self = cls.from_conn_string(redis_url)
        try:
            self._checkpointer = await self.__aenter__()
        except Exception as e:
            log.exception(f"redis __aenter__ exception {e}")
            raise
        return self

    async def __aexit__(self, _exc_type, _exc_val, _exc_tb):
        return await super().__aexit__(_exc_type, _exc_val, _exc_tb)
