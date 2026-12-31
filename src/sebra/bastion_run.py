from collections import Counter, defaultdict
import re
from datetime import datetime, timedelta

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
    ((STRUCT_BARRICADE,), "barricades"),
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
        self.__get_loot()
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
        phase5 = self.get_phase_by_number(5)
        return sum(isinstance(dragons, SiegeDragon) for dragons in phase5.objectives)

    def assign_phase_start_time(self, phase_number: int, start_time: datetime) -> None:
        phase: Phase = self.get_phase_by_number(phase_number)
        if phase:
            if phase.start_time is not None:
                return
            if phase.number > 1:
                previous_phase = self.get_phase_by_number(phase.number - 1)
                start_time = max(objective.timestamp for objective in previous_phase.objectives)
                start_time = start_time + timedelta(seconds = 90)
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

    def __get_loot(self):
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
        for key in self.adds:
            val += f"{key}p x{self.adds[key]} + "
        return val[:-2]

    def __calculate_junk_mobs_points(self) -> int:
        points = 0
        for key in self.adds:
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
        if len(self.log_entries) == 0:
            print("Unable to find any log entries")
            return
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

    def get_duration_as_str(self, objective_time: datetime | timedelta | None, phase_begin: datetime | None = None) -> str:
        sign = ""
        if phase_begin is not None and isinstance(objective_time, datetime):
            total_seconds = int((objective_time - phase_begin).total_seconds())
        elif isinstance(objective_time, timedelta):
            if objective_time < timedelta(0):
                objective_time = -objective_time
                sign = "-"
            total_seconds = int(objective_time.total_seconds())
        else:
            return "--:--"
        minutes, seconds = divmod(total_seconds, 60)
        return f"{sign}{minutes:02d}:{seconds:02d}"

    def phase_stats_as_str(self, phase_number: int) -> str:
        phase = self.get_phase_by_number(phase_number)
        val = ""
        points = 0
        if phase_number == 5:
            val = f"Dragons: {self.get_dragon_count()}, "
            points = self.get_dragon_count() * 1002
        else:
            for objective in phase.objectives:
                if isinstance(objective, Commander):
                    val += f"{objective.name}: {self.get_duration_as_str(objective.duration)}, "
                if isinstance(objective, SiegeTower):
                    val += f"{self.get_duration_as_str(objective.duration)}, "
                points = points + objective.points

        durations = [o.duration for o in phase.objectives if o.duration is not None]
        phase_end = self.get_duration_as_str(max(durations)) if durations else "--:--"
        return f"Phase {phase_number} ({phase_end}): {val[:-2]}"

    def calculate_losses(self) -> int:
        return (DISCIPLES - self.disciples) * -50 + (0 if self.inner_gate else -150)

    def g4_commanders_as_str(self) -> str:
        score = 0
        hakunta_slain = self.hakunta.timestamp is not None
        rakunta_slain = self.rakunta.timestamp is not None
        line = f"{CMD_HAKUNTA}: {'1' if hakunta_slain else '0'}/1 "
        if hakunta_slain:
            line = line + f"({self.get_duration_as_str(self.hakunta.duration)}) "
            score = score + self.hakunta.points

        line = line + f"{CMD_RAKUNTA}: {'1' if rakunta_slain else '0'}/1 "
        if rakunta_slain:
            line = line + f"({self.get_duration_as_str(self.rakunta.duration)}) "
            score = score + self.rakunta.points

        line = line + f" [{score}]"
        return line

    def get_instance_items_as_str(self) -> str:
        value = ""
        for key in reversed(self.loot):
            item = self.__get_instance_item_by_id(id = key)
            if item is None:
                continue
            value = value + f"{item.name}: "
            counts = Counter(self.loot[key])
            value = value + ", ".join(
                f"{user} (x{count})" if count > 1 else user
                for user, count in counts.items()
            )
            value = value + "\n"
        return value

    def get_loot_info_as_str(self, mythic_only=True):
        val = ""
        box_loot = self.loot
        for key in reversed(box_loot):
            item = self.__get_loot_item_by_id(id=key)
            if item is None:
                continue
            # if mythic_only and item not in self.loot_handler.items[72:]:
            #     continue
            name = f"**{item.name}**" if "Firm" in item.name else f"{item.name}"
            val = val + f"{name}: "
            counts = Counter(self.loot[key])
            val = val + ", ".join(
                f"{user} (x{count})" if count > 1 else user
                for user, count in counts.items()
            )
            val = val + "\n"
        return val


    def __str__(self) -> str:
        SEPARATOR = "-" * 64
        pashid = self.get_commander(5, CMD_PASHID)
        total_duration = self.get_duration_as_str(pashid.timestamp, self.phases[0].start_time)
        sins_gunners_bards = (self.sin_mobs + self.bard_mobs + self.gunner_mobs) * 1002
        dragon_rider_3k = (self.key_rider + self.key_dragon + self.commander_mobs) * 1002
        pods_turrets_tanks = (self.pods + self.turrets + self.tanks + self.g4_tanks) * 334
        signal_towers_barricades = (self.signal_towers * 334) + (self.barricades * 266)
        return f"\n"\
            f"EB report for {self.phases[0].start_time}\n"\
            f"{SEPARATOR}\n"\
            f"{self.phase_stats_as_str(1)}\n"\
            f"{self.phase_stats_as_str(2)}\n"\
            f"{self.phase_stats_as_str(3)}\n"\
            f"{self.phase_stats_as_str(4)}\n"\
            f"{self.phase_stats_as_str(5)}\n"\
            f"{SEPARATOR}\n"\
            f"Total: {total_duration}\n"\
            f"{SEPARATOR}\n"\
            f"{self.g4_commanders_as_str()}\n"\
            f"Sins: {self.sin_mobs}/{SIN_MOBS}, Bards: {self.bard_mobs}/{BARD_MOBS}, Gunners: {self.gunner_mobs}/{(GUNNER_MOBS)} [{sins_gunners_bards}]\n"\
            f"Key Dragon: {self.key_dragon}/1, Key Rider: {self.key_rider}/1, Commander Mobs: {self.commander_mobs}/{COMMANDER_MOBS} [{dragon_rider_3k}]\n"\
            f"Pods: {self.pods}, Turrets: {self.turrets}, Tanks: {self.tanks}/{TANKS}, G4 Tanks: {self.g4_tanks}/{G4_TANKS} [{pods_turrets_tanks}]\n"\
            f"Signal Towers: {self.signal_towers}/{SIGNAL_TOWERS}, Barricades: {self.barricades}/{BARRICADES} [{signal_towers_barricades}]\n"\
            f"Disciples saved: {self.disciples}, Gate saved: {"Yes" if self.inner_gate else "No"} [{self.calculate_losses()}]\n"\
            f"Adds: {self.__junk_mobs_to_str()} [{self.__calculate_junk_mobs_points()}]\n"\
            f"{SEPARATOR}\n"\
            f"Final Score: {self.score}\n"\
            f"{SEPARATOR}\n"\
            f"LOOT INFORMATION\n"\
            f"{SEPARATOR}\n"\
            f"{self.get_loot_info_as_str()}\n"\
            f"{self.get_instance_items_as_str()}"
