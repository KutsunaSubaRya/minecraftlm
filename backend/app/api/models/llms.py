# Known models per provider
from pydantic import BaseModel

AVAILABLE_MODELS = {
    "gemini": [
        "gemini/gemini-3-pro-preview",
        "gemini/gemini-3-flash-preview",
    ],
    "openai": [
        "gpt-5.2",
    ],
    "anthropic": [
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ],
}


class ModelInfo(BaseModel):
    """Model information"""

    id: str
    provider: str


class ModelsResponse(BaseModel):
    """Response for listing models"""

    models: list[ModelInfo]
    default: str
