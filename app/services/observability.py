"""Observability: uses Google ADK's native OpenTelemetry instrumentation
(spec section 17 explicitly prefers this over redundant custom
infrastructure) — every agent invocation and tool call is already
traced by ADK via `google.adk.telemetry.tracer` using GenAI semantic
conventions (gen_ai.agent.name, gen_ai.tool.name,
gen_ai.operation.name, error.type). All this module does is attach a
compact exporter so those spans become one readable log line each,
instead of requiring an external OTel collector to see them.

By default ADK does NOT attach prompt/response content to spans
(gcp.vertex.agent.llm_request/llm_response are stubbed to "{}" unless
content capturing is explicitly enabled), so secrets/PII aren't logged
by this instrumentation without deliberately opting in — we don't.
"""
from __future__ import annotations

import logging

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import StatusCode

from app.config.settings import settings

GEN_AI_AGENT_NAME = "gen_ai.agent.name"
GEN_AI_TOOL_NAME = "gen_ai.tool.name"
GEN_AI_OPERATION_NAME = "gen_ai.operation.name"
ERROR_TYPE = "error.type"

logger = logging.getLogger("ai_engineering_intelligence.trace")

_configured = False


class CompactSpanExporter(SpanExporter):
    """One readable log line per span: operation, agent/tool name,
    duration, success/failure — the exact fields spec section 17 asks
    for (trace/session ID, agent name, timestamp, duration, tool name,
    success/failure), read off ADK's own spans rather than re-derived."""

    def export(self, spans: list[ReadableSpan]) -> SpanExportResult:
        for span in spans:
            attrs = span.attributes or {}
            operation = attrs.get(GEN_AI_OPERATION_NAME, span.name)
            actor = attrs.get(GEN_AI_AGENT_NAME) or attrs.get(GEN_AI_TOOL_NAME) or "?"
            duration_ms = (span.end_time - span.start_time) / 1e6 if span.end_time and span.start_time else None
            ok = span.status.status_code != StatusCode.ERROR
            error_type = attrs.get(ERROR_TYPE)
            trace_id = format(span.context.trace_id, "032x") if span.context else "?"

            logger.info(
                "%s actor=%s duration_ms=%s status=%s%s trace_id=%s",
                operation,
                actor,
                f"{duration_ms:.0f}" if duration_ms is not None else "?",
                "OK" if ok else "ERROR",
                f" error_type={error_type}" if error_type else "",
                trace_id,
            )
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True


def configure_observability() -> None:
    """Idempotent — safe to call once at CLI startup. Sets up standard
    Python logging plus the OTel tracer provider ADK's `tracer` object
    (a ProxyTracer) will pick up automatically."""
    global _configured
    if _configured:
        return

    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    provider = TracerProvider(resource=Resource.create({"service.name": settings.app_name}))
    provider.add_span_processor(SimpleSpanProcessor(CompactSpanExporter()))
    trace.set_tracer_provider(provider)

    _configured = True
