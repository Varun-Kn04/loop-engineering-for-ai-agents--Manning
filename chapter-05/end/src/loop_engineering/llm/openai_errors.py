"""Translate OpenAI errors into application failure types.

Only recognized connection errors are retryable in this example.
Authentication, rate-limit, and other errors are not retried automatically.

Chapter 5, Section 5.5.
"""
from loop_engineering.llm.base import ModelError, TransientModelError


def translate_openai_error(exc: Exception, message: str) -> ModelError:
    from openai import APIConnectionError

    # Connection errors include SDK timeout errors. Do not infer
    # retryability from the exception's message or retry all API errors.
    if isinstance(exc, APIConnectionError):
        return TransientModelError(message)
    return ModelError(message)
