import re
from datetime import datetime, timedelta
from pathlib import Path

from .data.regex import *
from .models.bastion_log_entry import BastionLogEntry

NBSP_VARIANTS = (b"\xc2\xa0", b"\xa0")
LOOT_WINDOW = timedelta(minutes=5)
TIMESTAMP_FMT = "%Y.%m.%d %H:%M:%S"

class BastionLogManager:
    def __init__(self, log_path: str | Path = "", hours_cutoff: int = 24):
        self.log_path: str | Path = log_path
        self.hours_cutoff: int = hours_cutoff
        self.pattern: re.Pattern[bytes] = LOG_PATTERNS
        self.chunk_size: int = 131072 # 128kb chunks
        self.logs: list[BastionLogEntry] = []

        self.__read_log_file()


    def __normalize(self, raw: bytes) -> bytes:
        for variant in NBSP_VARIANTS:
            raw = raw.replace(variant, b" ")
        return raw.strip()

    def __parse_log_timestamp(self, raw_line: bytes) -> datetime | None:
        if (
            len(raw_line) < 19
            or raw_line[4:5] != b"."
            or raw_line[7:8] != b"."
            or raw_line[10:11] != b" "
        ):
            return None
        try:
            return datetime.strptime(raw_line[:19].decode("ascii"), TIMESTAMP_FMT)
        except ValueError:
            return None

    def __read_log_file(self) -> None:
        if isinstance(self.log_path, str) and self.log_path == "":
            print("Log file path is empty, exiting...")
            return

        path: Path = Path(self.log_path)
        if not path.exists():
            print("Log file does not exist, check the log file path")
            return
        
        cutoff_bytes = (
            (datetime.now() - timedelta(hours=self.hours_cutoff))
            .strftime(TIMESTAMP_FMT)
            .encode("ascii")
        )

        matched_lines: list[str] = []
        seen_before_start: list[tuple[datetime | None, str, str]] = []
        remainder = b""
        collecting = False
        start_ts: datetime | None = None
        window_end: datetime | None = None
        finished = False

        with path.open("rb") as f:
            f.seek(0, 2)
            position = f.tell()

            while position > 0 and not finished:
                read_size = min(131072, position)
                position -= read_size
                f.seek(position)
                buffer = f.read(read_size) + remainder

                lines = buffer.splitlines()
                if position > 0 and lines:
                    remainder = lines.pop(0)
                else:
                    remainder = b""

                for raw_line in reversed(lines):
                    if (
                        len(raw_line) >= 19
                        and raw_line[4:5] == b"."
                        and raw_line[7:8] == b"."
                        and raw_line[10:11] == b" "
                        and raw_line[:19] < cutoff_bytes
                    ):
                        finished = True
                        break

                    line_ts = self.__parse_log_timestamp(raw_line)
                    sep_idx = raw_line.find(b" : ")
                    content = self.__normalize(
                        raw_line[sep_idx + 3 :] if sep_idx != -1 else raw_line
                    )
                    decoded_line = raw_line.decode("utf-8", errors="ignore")

                    reached_end = False

                    if not collecting:
                        if START_PATTERN.match(content):
                            collecting = True
                            start_ts = line_ts
                            if start_ts is not None:
                                window_end = start_ts + LOOT_WINDOW

                            # Include lines scanned before start_marker that fall within 5 mins after start_ts
                            if window_end is not None:
                                for prev_ts, prev_line, prev_content in seen_before_start:
                                    if (
                                        prev_ts is not None
                                        and prev_ts <= window_end
                                        and self.pattern.match(prev_content) is not None
                                    ):
                                        matched_lines.append(prev_line)

                            matched_lines.append(decoded_line)
                        else:
                            seen_before_start.append((line_ts, decoded_line, content))
                    else:
                        reached_end = content == END_MARKER
                        if reached_end or self.pattern.match(content) is not None:
                            matched_lines.append(decoded_line)

                    if reached_end:
                        finished = True
                        break

        matched_lines.reverse()
        self.logs = [e for e in (self.__parse_log_entry(line) for line in matched_lines) if e is not None]

    def __parse_log_entry(self, line: str) -> BastionLogEntry | None:
        if len(line) < 19 or line[4:5] != "." or line[7:8] != "." or line[10:11] != " ":
            return None

        try:
            timestamp = datetime.strptime(line[:19], "%Y.%m.%d %H:%M:%S")
        except ValueError:
            return None

        sep_idx = line.find(" : ")
        content = line[sep_idx + 3 :] if sep_idx != -1 else line
        content = content.replace("\xa0", " ").strip()

        return BastionLogEntry(timestamp=timestamp, content=content)
