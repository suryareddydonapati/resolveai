"""Interface for local tool-plan generation."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Generation:
    text: str
    model: str
    device: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class ProviderUnavailable(RuntimeError):
    pass


class ToolPlanner(Protocol):
    def generate(self, instructions: str, request: str, examples: tuple[tuple[str, str], ...] = ()) -> Generation: ...
