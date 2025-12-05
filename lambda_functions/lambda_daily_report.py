"""
AWS Lambda Function - Daily Delivery Report
Generates PDF report and returns download URL
"""

import json
import os
import sys
import boto3
from datetime import datetime
from typing import Dict, Any


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for daily delivery report generation.

    Expected input: {} (no parameters needed)

    Returns:
    {
        "statusCode": 200,
        "body": "{\"download_url\": \"...\", \"filename\": \"...\"}"
    }
    """
    try:
        print("Starting daily delivery report generation...")

        # Download required CSVs from S3 to /tmp
        download_csvs_from_s3()

        # Add /tmp to Python path (where CSVs are)
        sys.path.insert(0, '/tmp')

        # Generate report
        from daily_report_module import generate_daily_delivery_report

        pdf_path = generate_daily_delivery_report(output_dir='/tmp')

        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF not generated at {pdf_path}")

        print(f"Report generated: {pdf_path} ({os.path.getsize(pdf_path)} bytes)")

        # Upload PDF to S3
        s3 = boto3.client('s3')
        reports_bucket = os.environ.get('REPORTS_BUCKET', 'timeclothing-reports')

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        s3_key = f'daily_delivery_report_{timestamp}.pdf'

        print(f"Uploading to S3: s3://{reports_bucket}/{s3_key}")
        s3.upload_file(pdf_path, reports_bucket, s3_key)

        # Generate presigned URL (valid for 1 hour)
        presigned_url = s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': reports_bucket, 'Key': s3_key},
            ExpiresIn=3600  # 1 hour
        )

        print(f"Presigned URL generated (expires in 1 hour)")

        return create_response(200, {
            'message': 'Report generated successfully',
            'download_url': presigned_url,
            'filename': 'daily_delivery_report.pdf',
            's3_key': s3_key,
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return create_response(500, {'error': str(e)})


def download_csvs_from_s3():
    """Download required CSVs from S3 to /tmp for report generation."""
    s3 = boto3.client('s3')
    bucket = os.environ.get('CSV_BUCKET', 'timeclothing-csv-data')

    # List of CSVs needed for daily delivery report
    required_csvs = [
        'orders.csv',
        'table-floor.csv',
        'table-workdays.csv',
        'cutsheet.csv',
        'raw_materials.csv',
        'po_fabrics.csv',
        'yearly_po_history.csv',
        'style_master_listing.csv'
    ]

    for csv_file in required_csvs:
        try:
            s3_key = f'csvs/{csv_file}'
            local_path = f'/tmp/{csv_file}'

            print(f"Downloading: {csv_file}")
            s3.download_file(bucket, s3_key, local_path)

            if os.path.exists(local_path):
                file_size = os.path.getsize(local_path)
                print(f"✓ Downloaded {csv_file} ({file_size} bytes)")
            else:
                print(f"✗ Failed to download {csv_file}")

        except s3.exceptions.NoSuchKey:
            print(f"Warning: {csv_file} not found in S3")
            raise FileNotFoundError(f"Required CSV not found: {csv_file}")
        except Exception as e:
            print(f"Error downloading {csv_file}: {str(e)}")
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
