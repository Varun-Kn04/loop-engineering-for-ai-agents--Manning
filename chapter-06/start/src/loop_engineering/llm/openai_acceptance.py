"""OpenAI adapter for completion-requirement checking.

Translate structured responses into provider-independent judgments and report
model usage. The application validates requirement coverage and manages retries.

Chapter 5, Sections 5.2, 5.3, and 5.5.
"""
import json
import os

from loop_engineering.llm.base import LanguageModel, ModelError
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.llm.openai_errors import translate_openai_error
from loop_engineering.types import AcceptanceDecision, ModelRequest, RequirementJudgment


class OpenAIAcceptanceModel(LanguageModel):
    """Translate a model response into provider-neutral requirement judgments."""

    def __init__(self, model: str = "gpt-5-mini") -> None:
        if not os.getenv("OPENAI_API_KEY"):
            raise ModelError("Set OPENAI_API_KEY in the environment")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ModelError("Install the optional openai dependency") from exc
        # Retries are managed by the application.
        self._client = OpenAI(max_retries=0)
        self.model = model
        self.last_usage: dict[str, int | None] = {}

    def decide(self, request: ModelRequest) -> AcceptanceDecision:
        # Reset usage before each request, including unsuccessful requests.
        self.last_usage = {}
        try:
            response = self._client.responses.create(
                model=self.model,
                instructions=request.instructions,
                input=request.input_text,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "acceptance_decision",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "judgments": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "requirement_id": {"type": "string"},
                                            "status": {
                                                "type": "string",
                                                "enum": ["PASS", "FAIL", "INCONCLUSIVE"],
                                            },
                                            "finding": {"type": "string"},
                                        },
                                        "required": ["requirement_id", "status", "finding"],
                                        "additionalProperties": False,
                                    },
                                },
                            },
                            "required": ["judgments"],
                            "additionalProperties": False,
                        },
                    }
                },
            )
            usage = getattr(response, "usage", None)
            self.last_usage = {
                key: getattr(usage, key, None)
                for key in ("input_tokens", "output_tokens", "total_tokens")
            }
            payload = json.loads(response.output_text)
            if not isinstance(payload, dict) or set(payload) != {"judgments"}:
                raise ValueError("Invalid acceptance response")
            if not isinstance(payload["judgments"], list):
                raise ValueError("Invalid judgment array")
            judgments = []
            for item in payload["judgments"]:
                if not isinstance(item, dict) or set(item) != {
                    "requirement_id", "status", "finding"
                }:
                    raise ValueError("Invalid judgment object")
                judgments.append(RequirementJudgment(
                    item["requirement_id"], item["status"], item["finding"]
                ))
            # The schema constrains shape, not the set of required IDs.
            # The application validates coverage and findings independently.
            return AcceptanceDecision(tuple(judgments))
        except (ValueError, KeyError, TypeError) as exc:
            raise ModelError("Invalid structured acceptance response", kind="INVALID_MODEL_RESPONSE") from exc
        except Exception as exc:
            raise translate_openai_error(exc, "OpenAI acceptance request failed") from exc

    def reported_usage(self) -> ModelUsage:
        """Expose normalized counts from the most recent attempted request."""
        return ModelUsage.from_counts(self.last_usage)
