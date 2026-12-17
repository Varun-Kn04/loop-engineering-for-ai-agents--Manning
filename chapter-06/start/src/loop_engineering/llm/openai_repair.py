"""OpenAI adapter for the maker in the correction workflow.

Return a revised draft or a read-only tool proposal through LanguageModel.
The harness validates proposals; the controller manages budgets and retries.

Chapter 4; Chapter 5, Sections 5.3 and 5.5.
"""
import json
import os

from loop_engineering.llm.base import LanguageModel, ModelError
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.llm.openai_errors import translate_openai_error
from loop_engineering.types import (
    ROOT_CAUSE_CATEGORIES,
    DraftDecision,
    DraftResponse,
    ModelRequest,
    ToolCall,
)


class OpenAIRepairModel(LanguageModel):
    """Return a proposed revision or evidence request for correction."""

    def __init__(self, model: str = "gpt-5-mini") -> None:
        if not os.getenv("OPENAI_API_KEY"):
            raise ModelError("Set OPENAI_API_KEY in the environment")

        # Import the provider SDK only when the live adapter is used.
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ModelError("Install the optional openai dependency") from exc

        # The application manages retries and counts each attempt.
        self.client = OpenAI(max_retries=0)
        self.model = model
        self.last_usage: dict[str, int | None] = {}

    def decide(self, request: ModelRequest) -> DraftDecision | ToolCall:
        # A failed request must not reuse earlier usage measurements.
        self.last_usage = {}
        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=request.instructions,
                input=request.input_text,
                # During correction, the maker can propose a revised draft
                # or request one of the supported read-only tools.
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "repair_decision",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "decision": {
                                    "anyOf": [
                                        {
                                            "type": "object",
                                            "properties": {
                                                "category": {
                                                    "type": "string",
                                                    "enum": sorted(ROOT_CAUSE_CATEGORIES),
                                                },
                                                "customer_reply": {"type": "string"},
                                                "citations": {
                                                    "type": "array",
                                                    "items": {"type": "string"},
                                                },
                                            },
                                            "required": [
                                                "category",
                                                "customer_reply",
                                                "citations",
                                            ],
                                            "additionalProperties": False,
                                        },
                                        {
                                            "type": "object",
                                            "properties": {
                                                "name": {
                                                    "type": "string",
                                                    "enum": [
                                                        "inspect_sync_run",
                                                        "inspect_rejected_records",
                                                        "search_documentation",
                                                    ],
                                                },
                                                "argument": {"type": "string"},
                                            },
                                            "required": ["name", "argument"],
                                            "additionalProperties": False,
                                        },
                                    ],
                                },
                            },
                            "required": ["decision"],
                            "additionalProperties": False,
                        },
                    },
                },
            )
            self.last_usage = {
                key: getattr(response.usage, key, None)
                for key in ("input_tokens", "output_tokens", "total_tokens")
            }
            data = json.loads(response.output_text)["decision"]

            if "category" in data:
                return DraftDecision(
                    DraftResponse(
                        category=data["category"],
                        customer_reply=data["customer_reply"],
                        citations=tuple(data["citations"]),
                    )
                )

            # The harness validates and executes the proposed tool call.
            key = (
                "query"
                if data["name"] == "search_documentation"
                else "run_id"
            )
            return ToolCall(
                name=data["name"],
                arguments={key: data["argument"]},
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise ModelError("Invalid structured response from OpenAI", kind="INVALID_MODEL_RESPONSE") from exc
        except Exception as exc:
            # Do not log exception bodies; provider errors can contain sensitive context.
            raise translate_openai_error(exc, "OpenAI repair request failed") from exc

    def reported_usage(self) -> ModelUsage:
        """Expose normalized counts from the most recent attempted request."""
        return ModelUsage.from_counts(self.last_usage)
