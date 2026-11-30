"""Connect the claim-support checker to an OpenAI language model.

Introduced in Chapter 4, this adapter supports the optional live
verification and self-correction experiments. It requests a structured
claim-support judgment and records token usage for evaluation.

OpenAI is used as an example provider. Any capable LLM API can be used
by implementing the LanguageModel interface and returning the expected
ClaimSupportDecision.

Verification criteria, evidence preparation, and loop control remain
independent of the model provider.

Install the optional dependency with: pip install -e '.[openai]'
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
        # Retain token usage for the most recent model request.
        self.last_usage: dict[str, int | None] = {}

    def decide(self, request: ModelRequest) -> ClaimSupportDecision:
        # Reset usage so a failed request cannot retain measurements
        # from a previous model call.
        self.last_usage = {}
        try:
            # Provider-specific API call. Replace this integration when
            # using another capable LLM provider. The verifier and
            # correction loop do not need to change.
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
