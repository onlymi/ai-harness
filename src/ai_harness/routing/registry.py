"""Restrict planning to explicitly enabled server-confirmed combinations."""
from __future__ import annotations
import json
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    allowed_efforts: list[str] = Field(min_length=1)
    enabled: bool
    routing_guidance: str


def load_registry(path: Path) -> list[ModelConfig]:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, list):
        raise ValueError('Model registry must be an array')
    models = [ModelConfig.model_validate(item) for item in data]
    ids = [m.id for m in models]
    if len(ids) != len(set(ids)) or any(not m.id.strip() or len(set(m.allowed_efforts)) != len(m.allowed_efforts) or any(not e.strip() for e in m.allowed_efforts) for m in models):
        raise ValueError('Invalid or duplicate model configuration')
    return models


def available_models(configured: list[ModelConfig], confirmed: dict[str, set[str]]) -> dict[str, set[str]]:
    return {m.id: efforts for m in configured if m.enabled and (efforts := set(m.allowed_efforts) & confirmed.get(m.id, set()))}
