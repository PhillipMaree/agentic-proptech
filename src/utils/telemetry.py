from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from src.utils import logger
from src.utils.config import get_config

log = logger(__name__)
__configured__ = False


def configure_telemetry(service_name: str | None = None) -> None:
    """Wire an OTLP tracer to the platform OTel collector. Idempotent.

    NOTE: spans carry latency/flow only — never prompt or message bodies — so PII
    does not leak into Tempo. PII masking happens at the LiteLLM boundary.
    """
    global __configured__
    if __configured__:
        return

    cfg = get_config().otel
    name = service_name or cfg.service_name
    resource = Resource.create({SERVICE_NAME: name})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=cfg.endpoint, insecure=True)))
    trace.set_tracer_provider(provider)

    HTTPXClientInstrumentor().instrument()
    __configured__ = True
    log.info("telemetry configured: service=%s endpoint=%s", name, cfg.endpoint)
