# Python script to create the structure and move files
import json
from pathlib import Path
import shutil

# Base directory: folder where this script lives (csvs/)
BASE_DIR = Path(__file__).resolve().parent
# Config is now one level up in project root
CONFIG_PATH = BASE_DIR.parent / "config.json"


def load_config():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Config file not found: {CONFIG_PATH}")
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def main():
    cfg = load_config()
    print(f"Base directory: {BASE_DIR}")
    print(f"Loaded config from: {CONFIG_PATH}")

    # 1. Create directory tree and move files
    for section, subfolders in cfg.items():
        # subfolders can be a dict (with subkeys) or a simple list (e.g. misc)
        if isinstance(subfolders, dict):
            items = subfolders.items()
        else:
            # treat section as a top-level folder with files directly inside
            items = [(None, subfolders)]

        for subfolder, file_list in items:
            if subfolder is None:
                target_dir = BASE_DIR / section
            else:
                target_dir = BASE_DIR / section / subfolder

            target_dir.mkdir(parents=True, exist_ok=True)
            print(f"Ensured folder exists: {target_dir}")

            for filename in file_list:
                src = BASE_DIR / filename
                dst = target_dir / filename

                if not src.exists():
                    print(f"[WARN] File not found, skipping: {src.name}")
                    continue

                print(f"Moving {src.name} -> {target_dir}")
                shutil.move(str(src), str(dst))

    print("Done organising files via config.json.")


if __name__ == "__main__":
    main()
