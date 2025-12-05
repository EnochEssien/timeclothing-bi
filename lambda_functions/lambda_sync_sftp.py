"""
AWS Lambda Function - SFTP Sync
Downloads CSVs from SFTP server and uploads to S3
"""

import json
import os
import boto3
import paramiko
from datetime import datetime
from typing import Dict, Any, List


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for SFTP sync.

    Expected input: {} (no parameters needed)

    Returns:
    {
        "statusCode": 200,
        "body": "{\"message\": \"Synced X files\", \"files\": [...]}"
    }
    """
    try:
        print("Starting SFTP sync...")

        # Get credentials from Secrets Manager or environment
        secrets = get_secrets()

        # Download CSVs from SFTP to /tmp
        downloaded_files = download_from_sftp(
            host=secrets['SFTP_HOST'],
            port=int(secrets.get('SFTP_PORT', 22)),
            username=secrets['SFTP_USERNAME'],
            password=secrets['SFTP_PASSWORD'],
            remote_dir=secrets['SFTP_REMOTE_DIR']
        )

        # Upload to S3
        uploaded_files = upload_to_s3(downloaded_files)

        return create_response(200, {
            'message': f'Successfully synced {len(uploaded_files)} files',
            'files': uploaded_files,
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return create_response(500, {'error': str(e)})


def download_from_sftp(
    host: str,
    port: int,
    username: str,
    password: str,
    remote_dir: str
) -> List[str]:
    """
    Download CSV files from SFTP server to /tmp.

    Returns: List of downloaded file paths
    """
    downloaded_files = []

    # Files to download (from config.json)
    target_files = [
        'debtors_master_file_listing.csv',
        'raw_materials.csv',
        'style_master_listing.csv',
        'table-floor.csv',
        'table-status.csv',
        'table-workdays.csv',
        'orders.csv',
        'cutsheet.csv',
        'tracking.csv',
        'consumption.csv',
        'yearly_consumption.csv',
        'yearly_orders.csv',
        'yearly_recuts.csv',
        'yearly_po_history.csv',
        'yearly_bills_of_material.csv',
        'yearly_invoices.csv',
        'yearly_gl_expenses.csv',
        'po_fabrics.csv'
    ]

    try:
        # Create SSH client
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        print(f"Connecting to SFTP server: {host}:{port}")
        ssh.connect(
            hostname=host,
            port=port,
            username=username,
            password=password,
            timeout=30
        )

        sftp = ssh.open_sftp()
        sftp.chdir(remote_dir)

        print(f"Connected to remote directory: {remote_dir}")

        # Download each file
        for filename in target_files:
            try:
                remote_path = filename
                local_path = f'/tmp/{filename}'

                print(f"Downloading: {filename}")
                sftp.get(remote_path, local_path)

                # Verify download
                if os.path.exists(local_path):
                    file_size = os.path.getsize(local_path)
                    print(f"✓ Downloaded {filename} ({file_size} bytes)")
                    downloaded_files.append(local_path)
                else:
                    print(f"✗ Failed to download {filename}")

            except FileNotFoundError:
                print(f"Warning: {filename} not found on SFTP server, skipping")
            except Exception as e:
                print(f"Error downloading {filename}: {str(e)}")

        # Cleanup
        sftp.close()
        ssh.close()

        print(f"Downloaded {len(downloaded_files)} files successfully")
        return downloaded_files

    except Exception as e:
        print(f"SFTP connection error: {str(e)}")
        raise


def upload_to_s3(file_paths: List[str]) -> List[str]:
    """
    Upload files from /tmp to S3.

    Returns: List of S3 keys
    """
    s3 = boto3.client('s3')
    bucket = os.environ.get('CSV_BUCKET', 'timeclothing-csv-data')
    uploaded_keys = []

    for local_path in file_paths:
        try:
            filename = os.path.basename(local_path)
            s3_key = f'csvs/{filename}'

            print(f"Uploading to S3: {s3_key}")
            s3.upload_file(local_path, bucket, s3_key)

            uploaded_keys.append(s3_key)
            print(f"✓ Uploaded {s3_key}")

        except Exception as e:
            print(f"Error uploading {local_path}: {str(e)}")

    print(f"Uploaded {len(uploaded_keys)} files to S3")
    return uploaded_keys


def get_secrets() -> Dict[str, str]:
    """Retrieve secrets from AWS Secrets Manager."""
    try:
        client = boto3.client('secretsmanager')
        secret_name = os.environ.get('SECRET_NAME', 'timeclothing/sftp')

        print(f"Retrieving secrets from: {secret_name}")
        response = client.get_secret_value(SecretId=secret_name)
        secrets = json.loads(response['SecretString'])

        # Validate required keys
        required_keys = ['SFTP_HOST', 'SFTP_USERNAME', 'SFTP_PASSWORD', 'SFTP_REMOTE_DIR']
        for key in required_keys:
            if key not in secrets:
                raise ValueError(f"Missing required secret: {key}")

        return secrets

    except Exception as e:
        print(f"Error retrieving secrets: {str(e)}")
        raise


def create_response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    """Create standardized API Gateway response with CORS headers."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key',
            'Access-Control-Allow-Methods': 'POST,OPTIONS'
        },
        'body': json.dumps(body)
    }
