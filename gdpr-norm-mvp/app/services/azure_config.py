from __future__ import annotations

import os
from typing import Optional

from crewai import LLM


DEFAULT_AZURE_API_VERSION = "2024-06-01"
DEFAULT_MODEL = "azure/gpt-4o-mini"


def get_azure_endpoint() -> str | None:
    return os.getenv("AZURE_OPENAI_ENDPOINT_5") or os.getenv("AZURE_OPENAI_ENDPOINT")


def get_azure_api_key() -> str | None:
    return os.getenv("AZURE_OPENAI_API_KEY_5") or os.getenv("AZURE_OPENAI_API_KEY")


def get_azure_model() -> str:
    model = os.getenv("AZURE_OPENAI_MODEL_NAME_5") or os.getenv("AZURE_OPENAI_MODEL_NAME")
    if not model:
        return DEFAULT_MODEL
    return model if model.startswith("azure/") else f"azure/{model}"


def get_azure_api_version() -> str:
    return (
        os.getenv("AZURE_OPENAI_API_VERSION_5")
        or os.getenv("AZURE_OPENAI_API_VERSION")
        or DEFAULT_AZURE_API_VERSION
    )


def azure_env_ready() -> bool:
    return bool(get_azure_endpoint() and get_azure_api_key())


def build_azure_llm() -> Optional[LLM]:
    model_name="azure/gpt-5-chat"
    if os.environ["AZURE_OPENAI_API_KEY_5"].startswith("sk-"):
        model_name="gpt-5-chat"
    print("Model name:", model_name)
    
    # litellm expects the model format azure/<deployment_name>
    os.environ["AZURE_API_KEY"] = os.environ["AZURE_OPENAI_API_KEY_5"]
    
    # Check if the endpoint has a trailing slash or not
    endpoint = os.environ["AZURE_OPENAI_ENDPOINT_5"]
    os.environ["AZURE_API_BASE"] = endpoint
    os.environ["AZURE_API_VERSION"] = "2025-01-01-preview"
    
    # Try to use standard LiteLLM configuration for CrewAI 0.80.0
    llm = LLM(
            model="azure/gpt-5-chat",
            api_key=os.environ["AZURE_OPENAI_API_KEY_5"],
            base_url=endpoint,
            api_version="2025-01-01-preview",
            temperature=0,
        )
    return llm
