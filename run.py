import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
SEBRA_DIR = SRC_DIR / "sebra"

for path in (str(SRC_DIR), str(SEBRA_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from bastion_run import BastionRun


def main() -> None:
    import configparser

    config = configparser.ConfigParser()
    config.read("config.ini")

    app = BastionRun(config['Defaults']['log_path'])
    print(app)


if __name__ == "__main__":
    main()