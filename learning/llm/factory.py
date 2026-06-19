from django.conf import settings

from .mock import MockLLMProvider
from .ollama import OllamaLLMProvider


def get_llm_provider():
    providers = {
        "mock": MockLLMProvider,
        "ollama": OllamaLLMProvider,
    }
    try:
        return providers[settings.LLM_PROVIDER.lower()]()
    except KeyError as error:
        raise RuntimeError("LLM_PROVIDER는 mock 또는 ollama여야 합니다.") from error
