"""Connect the correction workflow to an OpenAI language model.

Introduced in Chapter 4, this adapter supports the optional live
self-correction experiments. It allows the maker to return either
a revised draft or a read-only tool request.

OpenAI is used as an example provider. Any capable LLM API can be
used by implementing the LanguageModel interface and returning
the expected DraftDecision or ToolCall.

The adapter does not execute tools, verify drafts, or decide
whether correction should continue. These responsibilities
remain with the harness, verifier, and loop.

Install the optional dependency with: pip install -e '.[openai]'
"""
import json
import os

from loop_engineering.llm.base import LanguageModel, ModelError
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

        self.client = OpenAI()
        self.model = model
        # Retain token usage for the most recent model request.
        self.last_usage: dict[str, int | None] = {}

    def decide(self, request: ModelRequest) -> DraftDecision | ToolCall:
        # Reset usage so a failed request cannot retain measurements
        # from a previous model call.
        self.last_usage = {}
        try:
            # Provider-specific API call. Replace this integration when
            # using another capable LLM provider. The verifier and
            # correction loop do not need to change.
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

            # Convert a proposed revision into the existing draft type.
            if "category" in data:
                return DraftDecision(
                    DraftResponse(
                        category=data["category"],
                        customer_reply=data["customer_reply"],
                        citations=tuple(data["citations"]),
                    )
                )

            # Convert an evidence request into a tool-call proposal.
            # The harness, not the adapter, validates and executes it.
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
            raise ModelError("Invalid structured response from OpenAI") from exc
        except Exception as exc:
            # Do not log exception bodies; provider errors can contain sensitive context.
            raise ModelError("OpenAI repair request failed") from exc
