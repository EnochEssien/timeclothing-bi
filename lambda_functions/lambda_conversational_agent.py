"""
AWS Lambda Function - Conversational Agent
Handles chat requests from the frontend via API Gateway
"""

import json
import os
import sys
import boto3
from typing import Dict, List, Any

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for conversational agent.

    Expected input (API Gateway event):
    {
        "body": "{\"message\": \"How many orders?\", \"conversation_history\": []}"
    }

    Returns:
    {
        "statusCode": 200,
        "body": "{\"response\": \"...\", \"conversation_history\": [...]}"
    }
    """
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        user_message = body.get('message', '')
        conversation_history = body.get('conversation_history', [])

        if not user_message:
            return create_response(400, {'error': 'Message is required'})

        print(f"Processing message: {user_message}")

        # Get secrets from environment (set via Lambda environment variables or Secrets Manager)
        openrouter_api_key = os.environ.get('OPENROUTER_API_KEY')
        if not openrouter_api_key:
            # Try Secrets Manager
            secrets = get_secrets()
            openrouter_api_key = secrets.get('OPENROUTER_API_KEY')

        # Download required CSVs from S3 to /tmp
        download_csvs_from_s3()

        # Process message using conversational agent
        from conversational_agent_module import process_message

        response_text = process_message(
            user_message=user_message,
            conversation_history=conversation_history,
            api_key=openrouter_api_key
        )

        # Update conversation history
        new_history = conversation_history + [
            {'role': 'user', 'content': user_message},
            {'role': 'assistant', 'content': response_text}
        ]

        return create_response(200, {
            'response': response_text,
            'conversation_history': new_history
        })

    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return create_response(500, {'error': str(e)})


def download_csvs_from_s3():
    """Download required CSVs from S3 to /tmp for analysis."""
    s3 = boto3.client('s3')
    bucket = os.environ.get('CSV_BUCKET', 'timeclothing-csv-data')

    # List of CSVs needed for conversational agent
    required_csvs = [
        'debtors_master_file_listing.csv',
        'orders.csv',
        'cutsheet.csv',
        'table-floor.csv',
        'table-status.csv',
        'table-workdays.csv',
        'raw_materials.csv',
        'style_master_listing.csv',
        'yearly_invoices.csv',
        'po_fabrics.csv',
        'yearly_po_history.csv'
    ]

    for csv_file in required_csvs:
        try:
            s3_key = f'csvs/{csv_file}'
            local_path = f'/tmp/{csv_file}'

            # Check if file exists in S3
            s3.head_object(Bucket=bucket, Key=s3_key)

            # Download
            s3.download_file(bucket, s3_key, local_path)
            print(f"Downloaded: {csv_file}")

        except s3.exceptions.NoSuchKey:
            print(f"Warning: {csv_file} not found in S3, skipping")
        except Exception as e:
            print(f"Error downloading {csv_file}: {str(e)}")


def get_secrets() -> Dict[str, str]:
    """Retrieve secrets from AWS Secrets Manager."""
    try:
        client = boto3.client('secretsmanager')
        secret_name = os.environ.get('SECRET_NAME', 'timeclothing/sftp')

        response = client.get_secret_value(SecretId=secret_name)
        return json.loads(response['SecretString'])
    except Exception as e:
        print(f"Error retrieving secrets: {str(e)}")
        return {}


def create_response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    """Create standardized API Gateway response with CORS headers."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',  # Update to your domain in production
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key',
            'Access-Control-Allow-Methods': 'POST,OPTIONS'
        },
        'body': json.dumps(body)
    }
