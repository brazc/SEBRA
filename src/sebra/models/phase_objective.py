from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final


@dataclass
class PhaseObjective:
    name: str = ""
    points: int = 0
    timestamp: datetime | None = None
    duration: timedelta | None = None


@dataclass
class Commander(PhaseObjective):
    points: Final[int] = 1880


@dataclass
class SiegeTower(PhaseObjective):
    points: Final[int] = 334


@dataclass
class SiegeDragon(PhaseObjective):
    points: Final[int] = 1002
