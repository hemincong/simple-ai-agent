from dataclasses import dataclass
from typing import Callable


@dataclass
class Tool:
    description: str
    parameters: dict
    handler: Callable[..., str | dict[str, str]]

    def definition(self, name: str) -> dict:
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
