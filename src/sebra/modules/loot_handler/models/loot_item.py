from dataclasses import dataclass


@dataclass
class LootItem:
    id: int
    name: str

    def __eq__(self, value):
        if isinstance(value, str):
            return value == self.id