from dataclasses import dataclass
from datetime import datetime


@dataclass
class BastionLogEntry:
    timestamp: datetime
    content: str