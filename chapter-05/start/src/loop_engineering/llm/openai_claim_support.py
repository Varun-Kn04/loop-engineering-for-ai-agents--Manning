"""OpenAI adapter for claim-support verification.

Return structured judgments and retain token usage through the model
boundary. Verification policy and evidence preparation remain independent.

Chapter 4.
"""
from __future__ import annotations

import json
import os

from loop_engineering.llm.base import LanguageModel, ModelError
from loop_engineering.types import ClaimSupportDecision, ModelRequest


class OpenAIClaimSupportModel(LanguageModel):
    """Return a scoped judgment through the existing LanguageModel interface."""

    def __init__(self, model: str = "gpt-5-mini") -> None:
        if not os.getenv("OPENAI_API_KEY"):
            raise ModelError("Set OPENAI_API_KEY in the environment")
        # Import the provider SDK only when the live adapter is used.
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ModelError("Install the optional openai dependency") from exc
        self._client = OpenAI()
        self.model = model
        self.last_usage: dict[str, int | None] = {}

    def decide(self, request: ModelRequest) -> ClaimSupportDecision:
        # A failed request must not reuse earlier usage measurements.
        self.last_usage = {}
        try:
            response = self._client.responses.create(
                model=self.model,
                instructions=request.instructions,
                input=request.input_text,
                # Constrain the response structure; the verifier still
                # validates the returned judgment before using it.
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "claim_support_decision",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "status": {
                                    "type": "string",
                                    "enum": [
                                        "PASS", "FAIL", "INCONCLUSIVE"
                                    ],
                                },
                                "finding": {"type": "string"},
                            },
                            "required": ["status", "finding"],
                            "additionalProperties": False,
                        },
                    }
                },
            )
            self.last_usage = {
                "input_tokens": getattr(response.usage, "input_tokens", None),
                "output_tokens": getattr(response.usage, "output_tokens", None),
                "total_tokens": getattr(response.usage, "total_tokens", None),
            }
            payload = json.loads(response.output_text)
            return ClaimSupportDecision(
                payload["status"], payload["finding"]
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise ModelError("Invalid structured response from OpenAI") from exc
        except Exception as exc:
            # Do not log exception bodies; provider errors can contain sensitive context.
            raise ModelError(
                "OpenAI request failed; check API access and model availability"
            ) from exc
