# Restores csvs to flat structure and removes sub-folder structure
from pathlib import Path
import shutil

BASE_DIR = Path(__file__).resolve().parent

def main():
    print(f"Flattening folder: {BASE_DIR}")

    # 1. Walk all subdirectories
    for path in BASE_DIR.rglob("*"):
        if path.is_file() and path.parent != BASE_DIR:
            target = BASE_DIR / path.name

            # If there's a name collision, warn & skip
            if target.exists():
                print(f"[WARN] File already exists, skipping: {target.name}")
                continue

            print(f"Moving {path} → {target}")
            shutil.move(str(path), str(target))

    # 2. Remove empty directories
    for folder in sorted(BASE_DIR.rglob("*"), reverse=True):
        if folder.is_dir() and not any(folder.iterdir()):
            print(f"Removing empty folder: {folder}")
            folder.rmdir()

    print("Done flattening.")

if __name__ == "__main__":
    main()
