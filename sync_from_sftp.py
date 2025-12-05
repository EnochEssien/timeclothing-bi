# Pulls files from sftp server and saves to local csvs/ directory
# using config.json to determine which files to pull and where to save them
import os
import json
import logging
from pathlib import Path
import shutil
import time
from typing import Tuple, Optional
from datetime import datetime, timedelta
import zipfile

import paramiko
from dotenv import load_dotenv

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent
CSVS_DIR = PROJECT_ROOT / "csvs"
CONFIG_PATH = PROJECT_ROOT / "config.json"
ARCHIVE_DIR = PROJECT_ROOT / "csvs_archives"

# Archive retention settings
ARCHIVE_RETENTION_DAYS = 7

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(PROJECT_ROOT / 'sftp_sync.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def load_config():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Config file not found: {CONFIG_PATH}")
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def load_env() -> Tuple[str, int, str, Optional[str], Optional[str], str]:
    load_dotenv(PROJECT_ROOT / ".env")

    host = os.getenv("SFTP_HOST")
    port = int(os.getenv("SFTP_PORT", "22"))
    user = os.getenv("SFTP_USER")
    password = os.getenv("SFTP_PASSWORD")
    key_path = os.getenv("SFTP_KEY_PATH")  # SSH private key path (optional)
    remote_dir = os.getenv("SFTP_REMOTE_DIR", ".")

    if not host or not user:
        raise ValueError("SFTP_HOST and SFTP_USER are required in .env")

    if not password and not key_path:
        raise ValueError("Either SFTP_PASSWORD or SFTP_KEY_PATH must be provided in .env")

    return host, port, user, password, key_path, remote_dir


def connect_sftp(
    host: str,
    port: int,
    user: str,
    password: Optional[str] = None,
    key_path: Optional[str] = None,
    max_retries: int = 3
) -> Tuple[paramiko.SFTPClient, paramiko.Transport]:
    """
    Establish SFTP connection using Paramiko with retry logic.
    Supports both password and SSH key authentication.

    Returns both SFTPClient and Transport so transport can be closed properly.
    """
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Connection attempt {attempt}/{max_retries} to {host}:{port}")

            transport = paramiko.Transport((host, port))

            # Use SSH key if provided, otherwise use password
            if key_path:
                logger.info(f"Using SSH key authentication: {key_path}")
                private_key = paramiko.RSAKey.from_private_key_file(key_path)
                transport.connect(username=user, pkey=private_key)
            else:
                logger.info("Using password authentication")
                transport.connect(username=user, password=password)

            sftp = paramiko.SFTPClient.from_transport(transport)
            logger.info("SFTP connection established successfully")
            return sftp, transport

        except paramiko.SSHException as e:
            logger.error(f"SSH error on attempt {attempt}: {e}")
            if attempt < max_retries:
                wait_time = 2 ** attempt  # Exponential backoff
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                raise
        except Exception as e:
            logger.error(f"Unexpected error on attempt {attempt}: {e}")
            if attempt < max_retries:
                wait_time = 2 ** attempt
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                raise

    raise ConnectionError(f"Failed to connect to SFTP server after {max_retries} attempts")


def archive_existing_csvs() -> Optional[Path]:
    """
    Archive existing csvs/ directory to a timestamped zip file.
    Returns path to created archive, or None if no files to archive.
    """
    if not CSVS_DIR.exists() or not any(CSVS_DIR.iterdir()):
        logger.info("No existing csvs/ directory to archive, skipping.")
        return None

    # Create archive directory if it doesn't exist
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    # Create timestamped archive filename
    timestamp = datetime.now().strftime("%Y-%m-%d")
    archive_path = ARCHIVE_DIR / f"csvs_archive_{timestamp}.zip"

    # If archive already exists for today, add time suffix to avoid overwriting
    if archive_path.exists():
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        archive_path = ARCHIVE_DIR / f"csvs_archive_{timestamp}.zip"

    logger.info(f"Archiving existing csvs/ directory to: {archive_path.name}")

    try:
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Walk through csvs directory and add all files
            for root, dirs, files in os.walk(CSVS_DIR):
                for file in files:
                    file_path = Path(root) / file
                    arcname = file_path.relative_to(CSVS_DIR.parent)
                    zipf.write(file_path, arcname)

        # Get archive size
        archive_size_mb = archive_path.stat().st_size / (1024 * 1024)
        logger.info(f"✓ Archive created: {archive_path.name} ({archive_size_mb:.2f} MB)")

        return archive_path

    except Exception as e:
        logger.error(f"Failed to create archive: {e}")
        return None


def cleanup_old_archives():
    """
    Delete archives older than ARCHIVE_RETENTION_DAYS.
    """
    if not ARCHIVE_DIR.exists():
        return

    cutoff_date = datetime.now() - timedelta(days=ARCHIVE_RETENTION_DAYS)
    deleted_count = 0

    logger.info(f"Cleaning up archives older than {ARCHIVE_RETENTION_DAYS} days...")

    for archive_file in ARCHIVE_DIR.glob("csvs_archive_*.zip"):
        try:
            # Get file modification time
            file_mtime = datetime.fromtimestamp(archive_file.stat().st_mtime)

            if file_mtime < cutoff_date:
                archive_size_mb = archive_file.stat().st_size / (1024 * 1024)
                logger.info(f"Deleting old archive: {archive_file.name} ({archive_size_mb:.2f} MB)")
                archive_file.unlink()
                deleted_count += 1

        except Exception as e:
            logger.warning(f"Failed to delete old archive {archive_file.name}: {e}")

    if deleted_count > 0:
        logger.info(f"✓ Deleted {deleted_count} old archive(s)")
    else:
        logger.info("No old archives to delete")


def download_files(sftp: paramiko.SFTPClient, cfg: dict, remote_dir: str):
    """
    Download all files referenced in config.json from the SFTP server
    into the flat csvs/ directory (no subfolders yet).
    """
    CSVS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info(f"Downloading files into: {CSVS_DIR}")

    # Flatten config into a list of expected filenames
    expected_files = set()

    for section, subfolders in cfg.items():
        if isinstance(subfolders, dict):
            for _, file_list in subfolders.items():
                expected_files.update(file_list)
        else:  # e.g. "misc": [...]
            expected_files.update(subfolders)

    # Normalise remote_dir
    if not remote_dir:
        remote_dir = "."
    remote_dir = remote_dir.rstrip("/")

    download_stats = {"success": 0, "failed": 0, "missing": 0}

    for filename in sorted(expected_files):  # Sort for consistent ordering
        remote_path = f"{remote_dir}/{filename}" if remote_dir != "." else filename
        local_path = CSVS_DIR / filename

        try:
            # Get file stats for progress info
            file_attr = sftp.stat(remote_path)
            file_size_mb = file_attr.st_size / (1024 * 1024)

            logger.info(f"Downloading {remote_path} ({file_size_mb:.2f} MB) -> {local_path.name}")
            sftp.get(remote_path, str(local_path))

            # Verify download by checking file exists and size matches
            if local_path.exists() and local_path.stat().st_size == file_attr.st_size:
                logger.info(f"✓ Successfully downloaded {filename}")
                download_stats["success"] += 1
            else:
                logger.warning(f"⚠ Download verification failed for {filename}")
                download_stats["failed"] += 1

        except FileNotFoundError:
            logger.warning(f"Remote file not found, skipping: {remote_path}")
            download_stats["missing"] += 1
        except IOError as e:
            logger.error(f"Failed to download {remote_path}: {e}")
            download_stats["failed"] += 1
        except Exception as e:
            logger.error(f"Unexpected error downloading {remote_path}: {e}")
            download_stats["failed"] += 1

    # Summary
    logger.info(f"\n=== Download Summary ===")
    logger.info(f"Success: {download_stats['success']}")
    logger.info(f"Failed: {download_stats['failed']}")
    logger.info(f"Missing: {download_stats['missing']}")
    logger.info(f"Total: {len(expected_files)}")

    return download_stats


def organise_local_files(cfg: dict):
    """
    Use config.json to create local folder structure under csvs/
    and move downloaded files into their logical locations.
    """
    logger.info(f"Organising local files under: {CSVS_DIR}")

    organised_count = 0
    skipped_count = 0

    for section, subfolders in cfg.items():
        # subfolders can be dict or list
        if isinstance(subfolders, dict):
            items = subfolders.items()
        else:
            items = [(None, subfolders)]

        for subfolder, file_list in items:
            if subfolder is None:
                target_dir = CSVS_DIR / section
            else:
                target_dir = CSVS_DIR / section / subfolder

            target_dir.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Ensured folder exists: {target_dir}")

            for filename in file_list:
                src = CSVS_DIR / filename
                dst = target_dir / filename

                if not src.exists():
                    logger.warning(f"Local file not found, skipping move: {src.name}")
                    skipped_count += 1
                    continue

                logger.info(f"Moving {src.name} -> {target_dir.relative_to(CSVS_DIR)}/")
                shutil.move(str(src), str(dst))
                organised_count += 1

    logger.info(f"\n=== Organisation Summary ===")
    logger.info(f"Files organised: {organised_count}")
    logger.info(f"Files skipped: {skipped_count}")
    logger.info("Done organising files via config.json.")


def main():
    start_time = time.time()
    logger.info("=" * 60)
    logger.info("Starting SFTP sync process")
    logger.info("=" * 60)

    try:
        # Step 0: Archive existing csvs/ directory before downloading new files
        archive_existing_csvs()
        cleanup_old_archives()

        # Load configuration and environment
        cfg = load_config()
        host, port, user, password, key_path, remote_dir = load_env()

        logger.info(f"Connecting to SFTP: {host}:{port} as {user}")

        sftp = None
        transport = None

        try:
            # Establish SFTP connection with retry logic
            sftp, transport = connect_sftp(host, port, user, password, key_path)

            # Step 1: download all relevant files into flat csvs/ folder
            download_stats = download_files(sftp, cfg, remote_dir)

            # Check if any downloads failed
            if download_stats["failed"] > 0:
                logger.warning(f"Some files failed to download. Check logs above.")

        finally:
            # Properly close both SFTP and Transport connections
            if sftp is not None:
                sftp.close()
                logger.info("SFTP client closed.")
            if transport is not None:
                transport.close()
                logger.info("Transport connection closed.")

        # Step 2: organise locally using config.json
        organise_local_files(cfg)

        # Final summary
        elapsed_time = time.time() - start_time
        logger.info("=" * 60)
        logger.info(f"SFTP sync completed in {elapsed_time:.2f} seconds")
        logger.info("=" * 60)

    except FileNotFoundError as e:
        logger.error(f"Configuration error: {e}")
        raise
    except ValueError as e:
        logger.error(f"Environment configuration error: {e}")
        raise
    except ConnectionError as e:
        logger.error(f"Connection error: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error during sync: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
