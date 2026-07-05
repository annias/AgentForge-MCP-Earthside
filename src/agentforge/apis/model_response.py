"""Structured model responses for tool loops."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ModelToolCall:
    id: str
    name: str
    arguments: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelResponse:
    text: str = ""
    tool_calls: List[ModelToolCall] = field(default_factory=list)