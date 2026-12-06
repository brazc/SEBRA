from collections import defaultdict
import re
from datetime import datetime

from data import *
from models import *
from modules import *

DISCIPLES = 16
SIGNAL_TOWERS = 2
BARRICADES = 2
SIN_MOBS = 2
BARD_MOBS = 2
GUNNER_MOBS = 3
COMMANDER_MOBS = 3  # 3K
TANKS = 6
G4_TANKS = 2

PHASE_START_TRIGGERS = {
    START_PHASE_2: 2,
    START_PHASE_3: 3,
    START_PHASE_4: 4,
    START_PHASE_5: 5,
}

POINT_COUNTER_RULES = (
    ((STRUCT_DANAUR_TURRET,), "tanks"),
    ((MOB_GUNNER,), "gunner_mobs"),
    ((MOB_SUPPLY_OFFICER,), "bard_mobs"),
    ((MOB_DEATHBRINGER_TARIKSHA, MOB_TRIBUNI_SENTRY), "sin_mobs"),
    ((STRUCT_ASSAULT_POD, STRUCT_SIEGE_DROP_POD), "pods"),
    ((STRUCT_SNARE_TURRET, STRUCT_SIEGE_CANNON), "turrets"),
    ((STRUCT_SIGNAL_TOWER,), "signal_towers"),
    (
        (
            MOB_TRIBUNI_COMBATANT,
            MOB_TRIBUNI_MARKSMAN,
            MOB_TRIBUNI_PROTECTOR,
        ),
        "commander_mobs",
    ),
    (("Pashid Army Barricade",), "barricades"),
    ((MOB_FLAMETHROWER,), "g4_tanks"),
)

ADD_POINT_VALUES = ("44", "42", "36", "33", "20")

class BastionRun:
    def __init__(self, log_path):
        self.log_entries = []
        self.log_path = log_path
        self.loot_handler = LootHandler()

        self.phases = [
            Phase(1, None, [
                Commander(CMD_ZEST),
                Commander(CMD_AZUTE),
                Commander(CMD_SARTAS)
            ]),
            Phase(2, None, [
                Commander(CMD_BADUTE),
                Commander(CMD_KATSU),
                Commander(CMD_MATUK)
            ]),
            Phase(3, None, [
                Commander(CMD_KAIMDU),
                Commander(CMD_MURAT),
                Commander(CMD_NIRTA)
            ]),
            Phase(4, None, []),
            Phase(5, None, [
                Commander(CMD_PASHID, 24000)
            ])
        ]
        self.score = 20000
        self.disciples = DISCIPLES
        self.inner_gate = True
        self.signal_towers = 0
        self.barricades = 0
        self.sin_mobs = 0
        self.bard_mobs = 0
        self.gunner_mobs = 0
        self.commander_mobs = 0
        self.pods = 0
        self.turrets = 0
        self.tanks = 0
        self.g4_tanks = 0
        self.key_dragon = 0
        self.key_rider = 0
        self.hakunta = Commander(CMD_HAKUNTA)
        self.rakunta = Commander(CMD_RAKUNTA)
        self.adds: dict[str, int] = {
            "44": 0,
            "42": 0,
            "36": 0,
            "33": 0,
            "20": 0
        }
        self.loot: dict[str, list[str]] = []
        self.__get_logs()
        self.__remove_junk_items()
        self.analyze_logs()


    def __get_logs(self):
        log_manager = BastionLogManager(self.log_path)
        self.log_entries = log_manager.logs

    def get_phase_by_number(self, number: int) -> Phase | None:
        for phase in self.phases:
            if phase.number == number:
                return phase
        return None

    # CHANGED: returns Commander | None instead of bare Commander (it could
    # implicitly return None before — the annotation lied); added an early
    # None guard for the phase lookup
    def get_commander(self, phase_number: int, name: str) -> Commander | None:
        phase = self.get_phase_by_number(phase_number)
        if phase is None:
            return None
        for commander in phase.objectives:
            if isinstance(commander, Commander) and name == commander.name:
                return commander
        return None

    def get_dragon_count(self) -> int:
        count = 0
        phase5 = self.get_phase_by_number(5)
        for objective in phase5.objectives:
            if isinstance(objective, Dragon):
                count += 1
        return count

    def assign_phase_start_time(self, phase_number: int, start_time: datetime) -> None:
        phase = self.get_phase_by_number(phase_number)
        if phase:
            phase.start_time = start_time


    def __remove_junk_items(self):
        get_item_id = lambda line: m.group(1) if (m := re.search(r"\[item:(\d+)\]", line)) else None

        filtered = [line for line in self.log_entries if get_item_id(line.content) not in self.loot_handler.ignored_items]

        self.log_entries = filtered

    def __get_loot_item_by_id(self, id: str):
        for item in self.loot_handler.items:
            if item.id == id:
                return item

    def __get_instance_item_by_id(self, id: str):
        for item in self.loot_handler.instance_items:
            if item.id == id:
                return item

    def __get_looters(self) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = defaultdict(list)
        LOOT_PATTERN = re.compile(
            r"^(.+?)\s+(?:has|have)\s+acquired\s+(?:\d+\s+)?\[item:(\d+)(?:;[^\]]*)?\](?:\([a-z]+\))?\.?$"
        )

        for line in self.log_entries:
            match = LOOT_PATTERN.match(line.content)
            if match:
                user, item_id = match.group(1), match.group(2)
                grouped[item_id].append(user)

        self.loot = dict(grouped)

    def __junk_mobs_to_str(self) -> str:
        val = ""
        for key in self.adds.keys:
            val += f"{key}p x{self.adds[key]} + "
        return val[:-2]

    def __calculate_junk_mobs_points(self) -> int:
        points = 0
        for key in self.adds.keys:
            points = points + (int(key) * self.adds[key])
        return points

    def __calculate_score(self, log_entries: list[BastionLogEntry]) -> int:
        score = self.score
        GAINED_RE = re.compile(r"^You have gained ([\d.,\s]+?) points from .+\.$")
        DECREASED_RE = re.compile(r"^.+ eliminated\. Score decreased by ([\d.,\s]+?)\.$")
        for entry in log_entries:
            msg = entry.content
            if " points from " in msg:
                match = GAINED_RE.match(msg)
                if match:
                    score += int(match.group(1).replace(".", "").replace(" ", ""))
            elif "Score decreased by " in msg:
                match = DECREASED_RE.match(msg)
                if match:
                    score -= int(match.group(1).replace(".", "").replace(" ", ""))
        return score

    def __calculate_durations(self) -> None:
        for phase in self.phases:
            for objective in phase.objectives:
                if objective.timestamp is None or phase.start_time is None:
                    continue
                objective.duration = objective.timestamp - phase.start_time

    def analyze_logs(self):
        self.phases[0].start_time = self.log_entries[0].timestamp
        for entry in self.log_entries:
            content = entry.content
            ts = entry.timestamp

            phase_num = PHASE_START_TRIGGERS.get(content)
            if phase_num is not None:
                self.assign_phase_start_time(phase_num, ts)

            if NPC_ELIMINATED in content:
                if INNER_WATER_GATE in content:
                    self.inner_gate = False
                if DISCIPLE in content:
                    self.disciples -= 1

            if "points from" in content:
                if STRUCT_SIEGE_TOWER in content:
                    self.phases[3].objectives.append(SiegeTower(timestamp=ts))

                if "Commander" in content:
                    for phase in self.phases:
                        for objective in phase.objectives:
                            if isinstance(objective, Commander) and objective.name in content:
                                objective.timestamp = ts

                if CMD_HAKUNTA in content:
                    self.hakunta.timestamp = ts
                    if self.phases[0].start_time is not None:
                        self.hakunta.duration = ts - self.phases[0].start_time

                if CMD_RAKUNTA in content:
                    self.rakunta.timestamp = ts
                    if self.phases[0].start_time is not None:
                        self.rakunta.duration = ts - self.phases[0].start_time

                if STRUCT_SIEGE_DRAGON in content:
                    self.phases[4].objectives.append(SiegeDragon(timestamp=ts))

                if MOB_RIDER in content:
                    self.key_rider = 1

                if MOB_ASSAULT_DRAGON in content:
                    self.key_dragon = 1

                for needles, attr_name in POINT_COUNTER_RULES:
                    if any(needle in content for needle in needles):
                        setattr(self, attr_name, getattr(self, attr_name) + 1)

                for points in ADD_POINT_VALUES:
                    if f"{points} points" in content:
                        self.adds[points] += 1

        self.__calculate_durations()
        self.score = self.__calculate_score(self.log_entries)
