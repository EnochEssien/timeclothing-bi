# Lambda Functions for Time Clothing BI System

This directory contains AWS Lambda functions for the Time Clothing Business Intelligence system.

## Files Overview

| File | Purpose | Size (est.) |
|------|---------|-------------|
| `lambda_conversational_agent.py` | Main handler for chat API | ~5 KB |
| `conversational_agent_module.py` | Business logic for LLM chat | ~10 KB |
| `lambda_sync_sftp.py` | SFTP sync handler | ~6 KB |
| `lambda_daily_report.py` | Daily report generation handler | ~5 KB |
| `daily_report_module.py` | Report generation logic | ~6 KB |
| `deploy_lambda.ps1` | Packaging script (Windows) | ~1 KB |

## Deployment Instructions

### Prerequisites

1. **AWS Account** with permissions for:
   - Lambda
   - S3
   - Secrets Manager
   - API Gateway

2. **AWS CLI** configured:
   ```bash
   aws configure
   ```

3. **Python Dependencies Layer** created (see AWS_DEPLOYMENT_GUIDE.md Phase 3)

### Step 1: Package Functions

**Windows (PowerShell)**:
```powershell
cd lambda_functions
.\deploy_lambda.ps1
```

This creates 3 ZIP files:
- `conversational_agent_lambda.zip`
- `sync_sftp_lambda.zip`
- `daily_report_lambda.zip`

### Step 2: Upload to AWS Lambda

**Via AWS Console**:

1. **ConversationalAgentLambda**:
   - Runtime: Python 3.11
   - Handler: `lambda_conversational_agent.lambda_handler`
   - Memory: 1024 MB
   - Timeout: 5 minutes
   - Environment variables:
     - `OPENROUTER_API_KEY` = your-key
     - `CSV_BUCKET` = timeclothing-csv-data
   - Layer: `timeclothing-python-dependencies` (pandas, openai, etc.)
   - Permissions: S3 read access

2. **SyncFromSFTPLambda**:
   - Runtime: Python 3.11
   - Handler: `lambda_sync_sftp.lambda_handler`
   - Memory: 512 MB
   - Timeout: 15 minutes (SFTP takes time)
   - Environment variables:
     - `CSV_BUCKET` = timeclothing-csv-data
     - `SECRET_NAME` = timeclothing/sftp
   - Layer: `timeclothing-python-dependencies`
   - Permissions: S3 full access, Secrets Manager read

3. **DailyDeliveryReportLambda**:
   - Runtime: Python 3.11
   - Handler: `lambda_daily_report.lambda_handler`
   - Memory: 2048 MB (matplotlib uses memory)
   - Timeout: 5 minutes
   - Environment variables:
     - `CSV_BUCKET` = timeclothing-csv-data
     - `REPORTS_BUCKET` = timeclothing-reports
   - Layer: `timeclothing-python-dependencies`
   - Permissions: S3 full access

### Step 3: Configure Secrets Manager

Store SFTP credentials:

```bash
aws secretsmanager create-secret \
  --name timeclothing/sftp \
  --secret-string '{
    "SFTP_HOST": "your-host.com",
    "SFTP_PORT": "22",
    "SFTP_USERNAME": "your-username",
    "SFTP_PASSWORD": "your-password",
    "SFTP_REMOTE_DIR": "/path/to/csvs",
    "OPENROUTER_API_KEY": "your-key"
  }'
```

### Step 4: Create S3 Buckets

```bash
aws s3 mb s3://timeclothing-csv-data
aws s3 mb s3://timeclothing-reports
```

### Step 5: Test Functions

**Test ConversationalAgentLambda**:
```json
{
  "body": "{\"message\": \"How many orders do we have?\", \"conversation_history\": []}"
}
```

**Test SyncFromSFTPLambda**:
```json
{}
```

**Test DailyDeliveryReportLambda**:
```json
{}
```

## Environment Variables

Each Lambda function requires specific environment variables:

### ConversationalAgentLambda
- `OPENROUTER_API_KEY` - OpenRouter API key
- `CSV_BUCKET` - S3 bucket name (default: timeclothing-csv-data)

### SyncFromSFTPLambda
- `CSV_BUCKET` - S3 bucket name (default: timeclothing-csv-data)
- `SECRET_NAME` - Secrets Manager secret name (default: timeclothing/sftp)

### DailyDeliveryReportLambda
- `CSV_BUCKET` - S3 bucket name for CSVs (default: timeclothing-csv-data)
- `REPORTS_BUCKET` - S3 bucket name for PDFs (default: timeclothing-reports)

## Troubleshooting

### Common Issues

**Issue**: "Module not found" error
- **Solution**: Ensure Lambda Layer is attached with all dependencies

**Issue**: Lambda timeout
- **Solution**: Increase timeout (especially for SFTP sync - use 15 minutes)

**Issue**: "Access Denied" to S3
- **Solution**: Add S3 permissions to Lambda execution role

**Issue**: "Secret not found"
- **Solution**: Verify SECRET_NAME environment variable matches Secrets Manager

**Issue**: Out of memory
- **Solution**: Increase memory allocation (especially for report generation - use 2048 MB)

### CloudWatch Logs

Check CloudWatch Logs for detailed error messages:
- Log group: `/aws/lambda/ConversationalAgentLambda`
- Log group: `/aws/lambda/SyncFromSFTPLambda`
- Log group: `/aws/lambda/DailyDeliveryReportLambda`

## Architecture Notes

### Why Lambda?

- **Serverless**: No server management
- **Auto-scaling**: Handles 1-1000+ requests automatically
- **Pay-per-use**: Only pay for execution time
- **Integration**: Easy API Gateway integration

### Lambda Limitations

- **250 MB package size limit**: Solved with Lambda Layers
- **/tmp storage limit (512 MB)**: CSVs must be streamed or chunked
- **15 minute timeout**: SFTP sync might timeout for large datasets
- **Cold start**: First request may be slow (~3-5 seconds)

### Best Practices

1. **Use Lambda Layers** for dependencies (pandas, matplotlib)
2. **Cache data in /tmp** between invocations
3. **Use Secrets Manager** for credentials (not environment variables)
4. **Enable CloudWatch Logs** for debugging
5. **Set appropriate memory** (more memory = faster CPU)
6. **Use VPC** if accessing private SFTP servers

## Cost Estimate

**Assumptions**: 1000 requests/month, 5-second average execution

| Function | Requests/Month | Memory | Cost/Month |
|----------|----------------|--------|------------|
| ConversationalAgent | 500 | 1024 MB | ~$2 |
| SyncFromSFTP | 30 | 512 MB | ~$1 |
| DailyReport | 30 | 2048 MB | ~$2 |
| **Total** | | | **~$5/month** |

*Plus*: S3 storage (~$0.50/month), API Gateway (~$0.10/month)

**Grand Total**: ~$6/month for Lambda + S3 + API Gateway

## Next Steps

1. ✅ Package and upload Lambda functions
2. ⏳ Create API Gateway endpoints (see AWS_DEPLOYMENT_GUIDE.md Phase 4)
3. ⏳ Build React frontend (see AWS_DEPLOYMENT_GUIDE.md Phase 5)
4. ⏳ Deploy to S3 + CloudFront (see AWS_DEPLOYMENT_GUIDE.md Phase 6)
5. ⏳ Test end-to-end

## Support

For detailed deployment guide, see: `../AWS_DEPLOYMENT_GUIDE.md`

For questions, check CloudWatch Logs or AWS Support.
