#!/usr/bin/env python3
"""List all files available on the SFTP server."""

import os
import sys
from pathlib import Path
import paramiko
from dotenv import load_dotenv

# Load environment variables
load_dotenv(Path(__file__).resolve().parent / ".env")

host = os.getenv("SFTP_HOST")
port = int(os.getenv("SFTP_PORT", "22"))
user = os.getenv("SFTP_USER")
password = os.getenv("SFTP_PASSWORD")
key_path = os.getenv("SFTP_KEY_PATH")
remote_dir = os.getenv("SFTP_REMOTE_DIR", ".")

if not host or not user:
    print("ERROR: SFTP_HOST and SFTP_USER are required in .env")
    sys.exit(1)

if not password and not key_path:
    print("ERROR: Either SFTP_PASSWORD or SFTP_KEY_PATH must be provided in .env")
    sys.exit(1)

print(f"Connecting to {host}:{port} as {user}...")

try:
    # Create transport
    transport = paramiko.Transport((host, port))

    # Authenticate
    if key_path:
        print(f"Using SSH key: {key_path}")
        private_key = paramiko.RSAKey.from_private_key_file(key_path)
        transport.connect(username=user, pkey=private_key)
    else:
        print("Using password authentication")
        transport.connect(username=user, password=password)

    # Create SFTP client
    sftp = paramiko.SFTPClient.from_transport(transport)

    print(f"\n{'='*70}")
    print(f"Files in remote directory: {remote_dir}")
    print(f"{'='*70}")

    # List files
    files = sftp.listdir(remote_dir)
    csv_files = []

    for filename in sorted(files):
        try:
            full_path = f"{remote_dir}/{filename}" if remote_dir != "." else filename
            stat = sftp.stat(full_path)
            size_mb = stat.st_size / (1024 * 1024)

            # Highlight CSV files
            if filename.lower().endswith('.csv'):
                csv_files.append(filename)
                marker = "📄"
            else:
                marker = "  "

            print(f"{marker} {filename:<50} {size_mb:>8.2f} MB")

        except Exception as e:
            print(f"   {filename:<50} (directory or inaccessible)")

    print(f"{'='*70}")
    print(f"Total files: {len(files)}")
    print(f"CSV files: {len(csv_files)}")

    # Check for quote-related files
    quote_files = [f for f in files if 'quote' in f.lower() or 'quot' in f.lower()]
    if quote_files:
        print(f"\n🔍 Files matching 'quote': {', '.join(quote_files)}")
    else:
        print("\n⚠️  No files matching 'quote' found on server")

    # Close connection
    sftp.close()
    transport.close()
    print("\n✓ Connection closed")

except paramiko.AuthenticationException:
    print("ERROR: Authentication failed. Check credentials in .env file")
    sys.exit(1)
except Exception as e:
    print(f"ERROR: {e}")
    sys.exit(1)
