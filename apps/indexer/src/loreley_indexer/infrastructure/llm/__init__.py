"""要約用 LLM のクライアント(インターフェース、OpenAI 互換の実装、無効な既定実装)。"""

from loreley_indexer.infrastructure.llm.client import (
    DisabledLlmClient,
    LlmClient,
    LlmCompletion,
    LlmDisabledError,
    LlmFailure,
    LlmFailureKind,
    LlmResult,
)
from loreley_indexer.infrastructure.llm.openai_compatible import (
    LlmClientEnvironmentError,
    OpenAICompatibleConfig,
    OpenAICompatibleLlmClient,
)

__all__ = [
    "DisabledLlmClient",
    "LlmClient",
    "LlmClientEnvironmentError",
    "LlmCompletion",
    "LlmDisabledError",
    "LlmFailure",
    "LlmFailureKind",
    "LlmResult",
    "OpenAICompatibleConfig",
    "OpenAICompatibleLlmClient",
]
