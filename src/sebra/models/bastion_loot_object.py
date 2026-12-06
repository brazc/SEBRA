from dataclasses import dataclass

@dataclass
class BastionLootObject:
    id: int
    name: str
    looters: list[str]