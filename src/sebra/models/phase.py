from dataclasses import dataclass
from datetime import datetime

from .phase_objective import PhaseObjective


@dataclass
class Phase:
    number: int
    start_time: datetime | None
    objectives: list[PhaseObjective] 
