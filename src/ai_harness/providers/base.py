from typing import Any, Protocol


class BackboneProvider(Protocol):
    def generate(self, system: str, user: str, schema: dict[str, Any]) -> tuple[str, dict[str, Any]]: ...
