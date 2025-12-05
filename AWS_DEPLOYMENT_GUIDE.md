# AWS Deployment Guide - Time Clothing BI System

**Target Architecture**: EC2 + Lambda + API Gateway + S3/CloudFront
**Estimated Setup Time**: 4-6 hours
**Prerequisites**: AWS Account, GitHub Account, Domain (optional)

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Phase 1: GitHub Setup](#phase-1-github-setup)
3. [Phase 2: EC2 Backend Setup](#phase-2-ec2-backend-setup)
4. [Phase 3: Lambda Functions](#phase-3-lambda-functions)
5. [Phase 4: API Gateway](#phase-4-api-gateway)
6. [Phase 5: Frontend UI](#phase-5-frontend-ui)
7. [Phase 6: S3 + CloudFront Hosting](#phase-6-s3--cloudfront-hosting)
8. [Phase 7: Security & Environment Variables](#phase-7-security--environment-variables)
9. [Testing & Troubleshooting](#testing--troubleshooting)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│  FRONTEND (S3 + CloudFront)                                     │
│  - React UI (ChatGPT-style, black/orange theme)                │
│  - 3 features: Chat, Refresh CSVs, Generate Report             │
│  - HTTPS via CloudFront                                         │
└────────────────┬────────────────────────────────────────────────┘
                 ↓ API Calls
┌─────────────────────────────────────────────────────────────────┐
│  API GATEWAY (REST API)                                         │
│  - POST /chat          → Lambda: ConversationalAgent           │
│  - POST /refresh-data  → Lambda: SyncFromSFTP                  │
│  - POST /generate-report → Lambda: DailyDeliveryReport         │
│  - CORS enabled, API key authentication                         │
└────────────────┬────────────────────────────────────────────────┘
                 ↓ Invokes
┌─────────────────────────────────────────────────────────────────┐
│  LAMBDA FUNCTIONS (Python 3.11)                                 │
│  1. ConversationalAgentLambda - LLM chat interface             │
│  2. SyncFromSFTPLambda - Download CSVs from SFTP               │
│  3. DailyDeliveryReportLambda - Generate PDF report            │
│  - Access S3 for CSV storage                                    │
│  - Access Secrets Manager for credentials                       │
└────────────────┬────────────────────────────────────────────────┘
                 ↓ Reads/Writes
┌─────────────────────────────────────────────────────────────────┐
│  S3 BUCKETS                                                     │
│  - timeclothing-csv-data (CSVs from SFTP)                      │
│  - timeclothing-reports (Generated PDFs)                        │
│  - timeclothing-frontend (Static website hosting)              │
└─────────────────────────────────────────────────────────────────┘
                 ↓ Connects to
┌─────────────────────────────────────────────────────────────────┐
│  EC2 INSTANCE (Optional - for scheduled jobs)                   │
│  - Cron job: Run sync_from_sftp.py daily at 6am                │
│  - Backup: Run daily_delivery_report.py daily at 7am           │
│  - Monitoring: CloudWatch agent for logs                        │
└─────────────────────────────────────────────────────────────────┘
```

**Key Design Decisions**:
- **Lambda for API**: Serverless, auto-scaling, pay-per-use
- **S3 for Data**: Centralized CSV storage accessible by all Lambdas
- **EC2 for Scheduled Jobs**: Reliable cron jobs for daily automation
- **CloudFront for Frontend**: Global CDN, HTTPS, fast loading
- **Secrets Manager**: Secure storage for SFTP credentials, API keys

---

## Phase 1: GitHub Setup

### Step 1.1: Create GitHub Repository

```bash
# On your local machine (Windows)
cd C:\Users\enoch\Desktop\MyProjects\AIShop\TimeClothingProject\TimeClothV4

# Initialize git (if not already done)
git init

# Create .gitignore for sensitive files
echo "csv_analyses_venv/
csvs/**/*.csv
csvs_archives/
.env
*.pyc
__pycache__/
analyses/output/*.pdf
analyses/output/*.csv
analyses/output/*.png
.pytest_cache/
sftp_sync.log
node_modules/
frontend/build/
.DS_Store" > .gitignore

# Add all files
git add .

# Commit
git commit -m "Initial commit - Time Clothing BI System"

# Create GitHub repo (via GitHub CLI or web interface)
# Option 1: GitHub CLI (if installed)
gh repo create timeclothing-bi --private --source=. --remote=origin

# Option 2: Manual via GitHub.com
# 1. Go to https://github.com/new
# 2. Name: timeclothing-bi
# 3. Private repository
# 4. Don't initialize with README (you already have files)
# 5. Create repository
# 6. Follow instructions to push existing repo:
git remote add origin https://github.com/YOUR_USERNAME/timeclothing-bi.git
git branch -M main
git push -u origin main
```

### Step 1.2: Verify Repository

✅ Check that repository contains:
- `sync_from_sftp.py`
- `conversational_agent.py`
- `analyses/daily_delivery_report.py`
- `requirements.txt`
- `config.json`
- All analysis scripts

❌ Ensure NOT committed:
- `.env` file (credentials)
- CSV files
- Virtual environment folder

---

## Phase 2: EC2 Backend Setup

### Step 2.1: Launch EC2 Instance

**AWS Console Steps**:

1. **Go to EC2 Dashboard**:
   - Navigate to: https://console.aws.amazon.com/ec2/

2. **Launch Instance**:
   - Click "Launch Instance"
   - Name: `timeclothing-backend`

3. **Choose AMI**:
   - Amazon Linux 2023 (AL2023) - 64-bit (x86)
   - Free tier eligible

4. **Instance Type**:
   - `t2.medium` (2 vCPU, 4 GB RAM) - Recommended for pandas/matplotlib
   - OR `t2.small` (1 vCPU, 2 GB RAM) - If budget-constrained

5. **Key Pair**:
   - Create new key pair: `timeclothing-key.pem`
   - Download and save to `C:\Users\enoch\.ssh\timeclothing-key.pem`

6. **Network Settings**:
   - Create new security group: `timeclothing-sg`
   - Allow SSH (port 22) from "My IP"
   - Allow HTTPS (port 443) from anywhere (0.0.0.0/0) - for API calls

7. **Storage**:
   - 20 GB gp3 SSD (sufficient for CSV data)

8. **Launch Instance**

### Step 2.2: Connect to EC2

**Windows (PowerShell)**:
```powershell
# Set key file permissions (Windows)
icacls "C:\Users\enoch\.ssh\timeclothing-key.pem" /inheritance:r
icacls "C:\Users\enoch\.ssh\timeclothing-key.pem" /grant:r "$($env:USERNAME):(R)"

# Connect via SSH (replace with your instance public IP)
ssh -i "C:\Users\enoch\.ssh\timeclothing-key.pem" ec2-user@YOUR_EC2_PUBLIC_IP
```

**Alternative: Use AWS Systems Manager Session Manager** (no SSH key needed):
- Go to EC2 → Instances → Select instance → Click "Connect" → Session Manager tab

### Step 2.3: Install Dependencies on EC2

```bash
# Update system
sudo yum update -y

# Install Python 3.11
sudo yum install python3.11 python3.11-pip git -y

# Verify installation
python3.11 --version  # Should show Python 3.11.x

# Clone your GitHub repo
cd /home/ec2-user
git clone https://github.com/YOUR_USERNAME/timeclothing-bi.git
cd timeclothing-bi

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Verify key packages
pip list | grep -E "pandas|paramiko|reportlab|openai"
```

### Step 2.4: Configure Environment Variables

```bash
# Create .env file on EC2
nano .env

# Add your credentials (copy from local .env):
SFTP_HOST=your-sftp-host.com
SFTP_PORT=22
SFTP_USERNAME=your-username
SFTP_PASSWORD=your-password
SFTP_REMOTE_DIR=/path/to/csvs
OPENROUTER_API_KEY=your-openrouter-api-key

# Save: Ctrl+O, Enter, Ctrl+X

# Secure the file
chmod 600 .env
```

### Step 2.5: Test Scripts on EC2

```bash
# Test SFTP sync
python sync_from_sftp.py

# Verify CSVs downloaded
ls -lh csvs/

# Test daily delivery report
python analyses/daily_delivery_report.py

# Verify PDF created
ls -lh analyses/output/reports/daily_delivery_report.pdf

# Test conversational agent (interactive mode)
python conversational_agent.py
# Type: "How many orders do we have?"
# Type: "exit"
```

### Step 2.6: Set Up Cron Jobs (Optional)

```bash
# Edit crontab
crontab -e

# Add these lines (adjust paths):
# Daily SFTP sync at 6:00 AM
0 6 * * * /home/ec2-user/timeclothing-bi/venv/bin/python /home/ec2-user/timeclothing-bi/sync_from_sftp.py >> /home/ec2-user/timeclothing-bi/logs/sync.log 2>&1

# Daily report generation at 7:00 AM
0 7 * * * /home/ec2-user/timeclothing-bi/venv/bin/python /home/ec2-user/timeclothing-bi/analyses/daily_delivery_report.py >> /home/ec2-user/timeclothing-bi/logs/report.log 2>&1

# Save and exit: Esc, :wq, Enter

# Create logs directory
mkdir -p /home/ec2-user/timeclothing-bi/logs
```

---

## Phase 3: Lambda Functions

**Challenge**: Lambda has 250MB deployment package limit. Your dependencies (pandas, matplotlib) are ~400MB.

**Solution**: Use Lambda Layers OR containerized Lambda functions.

### Option A: Lambda Layers (Recommended for Faster Deployment)

#### Step 3.1: Create Lambda Layer for Dependencies

**On your EC2 instance** (easier than local Windows):

```bash
# Create layer directory
mkdir -p /tmp/python-layer/python
cd /tmp/python-layer

# Install dependencies to layer
pip install \
  pandas \
  matplotlib \
  seaborn \
  reportlab \
  paramiko \
  python-dotenv \
  openai \
  requests \
  -t python/

# Create ZIP (this will be ~200MB)
zip -r python-dependencies-layer.zip python/

# Upload to S3 (create bucket first if needed)
aws s3 mb s3://timeclothing-lambda-layers
aws s3 cp python-dependencies-layer.zip s3://timeclothing-lambda-layers/
```

**AWS Console - Create Layer**:
1. Go to Lambda → Layers → Create layer
2. Name: `timeclothing-python-dependencies`
3. Upload from S3: `s3://timeclothing-lambda-layers/python-dependencies-layer.zip`
4. Compatible runtimes: Python 3.11
5. Create layer

#### Step 3.2: Create Lambda Function 1 - ConversationalAgent

**AWS Console**:

1. **Go to Lambda → Create function**
2. **Author from scratch**:
   - Function name: `ConversationalAgentLambda`
   - Runtime: Python 3.11
   - Architecture: x86_64
   - Permissions: Create new role with basic Lambda permissions

3. **Add Layer**:
   - Scroll to "Layers" section → Add a layer
   - Custom layers → `timeclothing-python-dependencies` → Version 1

4. **Upload Code**:

Create `lambda_conversational_agent.py` on your local machine:

```python
# lambda_conversational_agent.py
import json
import os
import sys
import boto3
from io import StringIO

# Lambda handler
def lambda_handler(event, context):
    """
    Lambda function for conversational agent.

    Expected input:
    {
        "message": "How many orders do we have?",
        "conversation_history": []  # Optional
    }
    """
    try:
        # Parse request
        body = json.loads(event.get('body', '{}'))
        user_message = body.get('message', '')
        conversation_history = body.get('conversation_history', [])

        if not user_message:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Message is required'})
            }

        # Download CSVs from S3 to /tmp (Lambda's writable directory)
        s3 = boto3.client('s3')
        bucket = 'timeclothing-csv-data'

        # Download required CSVs
        csv_files = [
            'debtors_master_file_listing.csv',
            'orders.csv',
            'cutsheet.csv',
            'table-floor.csv'
        ]

        for csv_file in csv_files:
            s3.download_file(bucket, f'csvs/{csv_file}', f'/tmp/{csv_file}')

        # Import conversational agent (after CSVs are in /tmp)
        sys.path.insert(0, '/var/task')  # Lambda code directory
        from conversational_agent_module import process_message

        # Process message
        response = process_message(user_message, conversation_history)

        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'response': response,
                'conversation_history': conversation_history + [
                    {'role': 'user', 'content': user_message},
                    {'role': 'assistant', 'content': response}
                ]
            })
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': str(e)})
        }
```

Create `conversational_agent_module.py` (refactor from `conversational_agent.py`):

```python
# conversational_agent_module.py
import os
from openai import OpenAI

def process_message(user_message, conversation_history=None):
    """
    Process a single message through the conversational agent.

    Args:
        user_message: User's question
        conversation_history: List of previous messages

    Returns:
        str: AI response
    """
    if conversation_history is None:
        conversation_history = []

    # Initialize OpenAI client (OpenRouter)
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.getenv("OPENROUTER_API_KEY")
    )

    # Build messages
    messages = [
        {
            "role": "system",
            "content": "You are a business intelligence assistant for Time Clothing..."
        }
    ] + conversation_history + [
        {
            "role": "user",
            "content": user_message
        }
    ]

    # Call LLM (using tool functions from conversational_agent.py)
    # NOTE: You'll need to refactor conversational_agent.py to separate
    # the interactive REPL from the core logic

    # Simplified version for now:
    response = client.chat.completions.create(
        model="openai/gpt-4o",
        messages=messages
    )

    return response.choices[0].message.content
```

**Upload to Lambda**:
```bash
# On local machine, create deployment package
cd C:\Users\enoch\Desktop\MyProjects\AIShop\TimeClothingProject\TimeClothV4

# Create lambda directory
mkdir lambda_functions
cd lambda_functions

# Copy required files
cp ../lambda_conversational_agent.py .
cp ../conversational_agent_module.py .

# Create ZIP
# Windows PowerShell:
Compress-Archive -Path .\*.py -DestinationPath conversational_agent_lambda.zip

# Upload via AWS Console:
# Lambda → ConversationalAgentLambda → Code → Upload from → .zip file
# Select conversational_agent_lambda.zip
```

5. **Configure Environment Variables**:
   - Configuration → Environment variables → Edit
   - Add: `OPENROUTER_API_KEY` = `your-key-here`

6. **Increase Timeout & Memory**:
   - Configuration → General configuration → Edit
   - Memory: 1024 MB
   - Timeout: 5 minutes

7. **Add S3 Permissions**:
   - Configuration → Permissions → Execution role → Click role name
   - Add permissions → Attach policies → `AmazonS3ReadOnlyAccess`

#### Step 3.3: Create Lambda Function 2 - SyncFromSFTP

**Similar process**:

1. **Create function**: `SyncFromSFTPLambda`
2. **Add layer**: `timeclothing-python-dependencies`
3. **Upload code**: `lambda_sync_sftp.py`

```python
# lambda_sync_sftp.py
import json
import boto3
import subprocess
import os

def lambda_handler(event, context):
    """
    Lambda function to sync CSVs from SFTP to S3.

    Expected input: {}  # No parameters needed
    """
    try:
        # Set environment variables from Secrets Manager
        secrets = get_secrets()
        os.environ.update(secrets)

        # Run sync script (simplified version)
        # NOTE: Full sync_from_sftp.py needs refactoring for Lambda
        from sync_sftp_module import sync_csvs_to_s3

        result = sync_csvs_to_s3()

        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'message': 'CSVs synced successfully',
                'files_synced': result['files'],
                'timestamp': result['timestamp']
            })
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': str(e)})
        }

def get_secrets():
    """Retrieve secrets from AWS Secrets Manager."""
    client = boto3.client('secretsmanager')
    response = client.get_secret_value(SecretId='timeclothing/sftp')
    return json.loads(response['SecretString'])
```

4. **Add permissions**:
   - S3 write access: `AmazonS3FullAccess`
   - Secrets Manager: `SecretsManagerReadWrite`

5. **Increase timeout**: 15 minutes (SFTP download takes time)

#### Step 3.4: Create Lambda Function 3 - DailyDeliveryReport

1. **Create function**: `DailyDeliveryReportLambda`
2. **Add layer**: `timeclothing-python-dependencies`
3. **Upload code**: `lambda_daily_report.py`

```python
# lambda_daily_report.py
import json
import boto3
import os
import subprocess

def lambda_handler(event, context):
    """
    Lambda function to generate daily delivery report PDF.

    Expected input: {}  # No parameters needed

    Returns: Presigned URL to download PDF
    """
    try:
        # Download CSVs from S3 to /tmp
        s3 = boto3.client('s3')
        bucket = 'timeclothing-csv-data'

        csv_files = [
            'orders.csv',
            'table-floor.csv',
            'table-workdays.csv',
            'cutsheet.csv',
            'raw_materials.csv',
            'po_fabrics.csv',
            'yearly_po_history.csv'
        ]

        for csv_file in csv_files:
            s3.download_file(bucket, f'csvs/{csv_file}', f'/tmp/{csv_file}')

        # Run report generation (refactored module)
        from daily_report_module import generate_daily_delivery_report

        pdf_path = generate_daily_delivery_report(output_dir='/tmp')

        # Upload PDF to S3
        report_bucket = 'timeclothing-reports'
        s3_key = f'daily_delivery_report_{context.request_id}.pdf'
        s3.upload_file(pdf_path, report_bucket, s3_key)

        # Generate presigned URL (valid for 1 hour)
        presigned_url = s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': report_bucket, 'Key': s3_key},
            ExpiresIn=3600
        )

        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'message': 'Report generated successfully',
                'download_url': presigned_url,
                'filename': 'daily_delivery_report.pdf'
            })
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': str(e)})
        }
```

4. **Add permissions**: S3 full access
5. **Increase memory**: 2048 MB (matplotlib uses memory)
6. **Increase timeout**: 5 minutes

### Option B: Container-based Lambda (Alternative)

If Lambda Layers are too restrictive, use Docker:

```dockerfile
# Dockerfile
FROM public.ecr.aws/lambda/python:3.11

# Copy requirements
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy code
COPY lambda_conversational_agent.py ${LAMBDA_TASK_ROOT}
COPY conversational_agent_module.py ${LAMBDA_TASK_ROOT}

# Set handler
CMD ["lambda_conversational_agent.lambda_handler"]
```

Build and push to ECR (see AWS documentation).

---

## Phase 4: API Gateway

### Step 4.1: Create REST API

**AWS Console**:

1. **Go to API Gateway → Create API**
2. **REST API** → Build
3. **Settings**:
   - API name: `TimeClothingAPI`
   - Endpoint Type: Regional

### Step 4.2: Create Resources & Methods

**Resource 1: /chat**

1. Actions → Create Resource
   - Resource Name: `chat`
   - Resource Path: `/chat`
   - Enable CORS: ✓

2. Actions → Create Method → POST
   - Integration type: Lambda Function
   - Lambda Function: `ConversationalAgentLambda`
   - Save → OK (grant permission)

**Resource 2: /refresh-data**

1. Actions → Create Resource
   - Resource Name: `refresh-data`
   - Resource Path: `/refresh-data`
   - Enable CORS: ✓

2. Actions → Create Method → POST
   - Integration type: Lambda Function
   - Lambda Function: `SyncFromSFTPLambda`

**Resource 3: /generate-report**

1. Actions → Create Resource
   - Resource Name: `generate-report`
   - Resource Path: `/generate-report`
   - Enable CORS: ✓

2. Actions → Create Method → POST
   - Integration type: Lambda Function
   - Lambda Function: `DailyDeliveryReportLambda`

### Step 4.3: Enable CORS (Critical!)

For EACH resource (/chat, /refresh-data, /generate-report):

1. Select resource → Actions → Enable CORS
2. Settings:
   - Access-Control-Allow-Origin: `*` (or your domain)
   - Access-Control-Allow-Headers: `Content-Type,X-Amz-Date,Authorization,X-Api-Key`
   - Access-Control-Allow-Methods: `POST,OPTIONS`
3. Enable CORS and replace existing CORS headers

### Step 4.4: Deploy API

1. Actions → Deploy API
2. Deployment stage: New Stage
3. Stage name: `prod`
4. Deploy

5. **Copy Invoke URL**: `https://xxxxxxxxxx.execute-api.us-east-1.amazonaws.com/prod`

### Step 4.5: Add API Key (Optional - Recommended for Security)

1. API Gateway → API Keys → Create API Key
   - Name: `frontend-api-key`
   - Save API key value

2. Usage Plans → Create
   - Name: `FrontendUsagePlan`
   - Throttling: 1000 requests/second
   - Quota: 100,000 requests/month

3. Add API Stage: Select `TimeClothingAPI` → `prod`

4. Add API Key to usage plan

5. **Update Methods to Require API Key**:
   - For each method (POST /chat, etc.):
     - Method Request → Settings
     - API Key Required: `true`
     - Save

6. **Frontend must include header**: `x-api-key: YOUR_API_KEY`

---

## Phase 5: Frontend UI

### Step 5.1: Create React App

**On your local machine**:

```bash
cd C:\Users\enoch\Desktop\MyProjects\AIShop\TimeClothingProject\TimeClothV4

# Create React app
npx create-react-app frontend --template typescript

cd frontend

# Install dependencies
npm install axios react-markdown
```

### Step 5.2: Build UI Components

**File: `frontend/src/App.tsx`**

```typescript
import React, { useState } from 'react';
import axios from 'axios';
import './App.css';

const API_BASE_URL = 'https://YOUR_API_GATEWAY_URL/prod';
const API_KEY = 'YOUR_API_KEY_HERE';

interface Message {
  role: 'user' | 'assistant';
  content: string;
}

function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const sendMessage = async () => {
    if (!input.trim()) return;

    const userMessage: Message = { role: 'user', content: input };
    setMessages([...messages, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const response = await axios.post(
        `${API_BASE_URL}/chat`,
        {
          message: input,
          conversation_history: messages
        },
        {
          headers: {
            'Content-Type': 'application/json',
            'x-api-key': API_KEY
          }
        }
      );

      const assistantMessage: Message = {
        role: 'assistant',
        content: response.data.response
      };
      setMessages([...messages, userMessage, assistantMessage]);
    } catch (error) {
      console.error('Error:', error);
      alert('Failed to send message');
    } finally {
      setLoading(false);
    }
  };

  const refreshData = async () => {
    setLoading(true);
    try {
      await axios.post(
        `${API_BASE_URL}/refresh-data`,
        {},
        {
          headers: { 'x-api-key': API_KEY }
        }
      );
      alert('Data refreshed successfully!');
    } catch (error) {
      console.error('Error:', error);
      alert('Failed to refresh data');
    } finally {
      setLoading(false);
    }
  };

  const generateReport = async () => {
    setLoading(true);
    try {
      const response = await axios.post(
        `${API_BASE_URL}/generate-report`,
        {},
        {
          headers: { 'x-api-key': API_KEY }
        }
      );

      // Download PDF
      window.open(response.data.download_url, '_blank');
      alert('Report generated! Download started.');
    } catch (error) {
      console.error('Error:', error);
      alert('Failed to generate report');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="App">
      <div className="header">
        <h1>🕒 Time Clothing BI Assistant</h1>
        <div className="header-buttons">
          <button onClick={refreshData} disabled={loading} className="btn-refresh">
            🔄 Refresh Data
          </button>
          <button onClick={generateReport} disabled={loading} className="btn-report">
            📊 Generate Report
          </button>
        </div>
      </div>

      <div className="chat-container">
        {messages.map((msg, idx) => (
          <div key={idx} className={`message ${msg.role}`}>
            <div className="message-content">{msg.content}</div>
          </div>
        ))}
        {loading && <div className="loading">Thinking...</div>}
      </div>

      <div className="input-container">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
          placeholder="Ask a question about your business data..."
          disabled={loading}
        />
        <button onClick={sendMessage} disabled={loading || !input.trim()}>
          Send
        </button>
      </div>
    </div>
  );
}

export default App;
```

**File: `frontend/src/App.css`**

```css
/* Black & Orange Theme - ChatGPT Style */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
  background-color: #1a1a1a;
  color: #ffffff;
}

.App {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 1200px;
  margin: 0 auto;
}

/* Header */
.header {
  background-color: #0d0d0d;
  padding: 20px;
  border-bottom: 1px solid #ff6600;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header h1 {
  color: #ff6600;
  font-size: 24px;
}

.header-buttons {
  display: flex;
  gap: 10px;
}

.header-buttons button {
  padding: 10px 20px;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.3s;
}

.btn-refresh {
  background-color: #ff6600;
  color: white;
}

.btn-refresh:hover {
  background-color: #ff8533;
}

.btn-report {
  background-color: #333;
  color: white;
  border: 1px solid #ff6600;
}

.btn-report:hover {
  background-color: #444;
}

button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Chat Container */
.chat-container {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background-color: #1a1a1a;
}

.message {
  margin-bottom: 20px;
  display: flex;
  animation: fadeIn 0.3s;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.message.user {
  justify-content: flex-end;
}

.message.assistant {
  justify-content: flex-start;
}

.message-content {
  max-width: 70%;
  padding: 15px 20px;
  border-radius: 12px;
  line-height: 1.6;
}

.message.user .message-content {
  background-color: #ff6600;
  color: white;
}

.message.assistant .message-content {
  background-color: #2d2d2d;
  color: #e0e0e0;
  border: 1px solid #404040;
}

.loading {
  text-align: center;
  color: #888;
  font-style: italic;
}

/* Input Container */
.input-container {
  background-color: #0d0d0d;
  padding: 20px;
  border-top: 1px solid #ff6600;
  display: flex;
  gap: 10px;
}

.input-container input {
  flex: 1;
  padding: 15px;
  background-color: #2d2d2d;
  border: 1px solid #404040;
  border-radius: 8px;
  color: white;
  font-size: 16px;
}

.input-container input:focus {
  outline: none;
  border-color: #ff6600;
}

.input-container button {
  padding: 15px 30px;
  background-color: #ff6600;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  cursor: pointer;
  transition: background-color 0.3s;
}

.input-container button:hover {
  background-color: #ff8533;
}

/* Scrollbar Styling */
.chat-container::-webkit-scrollbar {
  width: 8px;
}

.chat-container::-webkit-scrollbar-track {
  background: #1a1a1a;
}

.chat-container::-webkit-scrollbar-thumb {
  background: #ff6600;
  border-radius: 4px;
}

.chat-container::-webkit-scrollbar-thumb:hover {
  background: #ff8533;
}
```

### Step 5.3: Build Frontend

```bash
# Update API_BASE_URL and API_KEY in App.tsx first!

# Build production version
npm run build

# This creates frontend/build/ directory with static files
```

---

## Phase 6: S3 + CloudFront Hosting

### Step 6.1: Create S3 Bucket for Frontend

**AWS Console**:

1. **S3 → Create bucket**
   - Bucket name: `timeclothing-frontend` (must be globally unique)
   - Region: us-east-1 (or your preferred region)
   - Uncheck "Block all public access" (we'll use CloudFront)
   - Create bucket

2. **Upload Frontend Files**:
   - Open bucket → Upload
   - Drag all files from `frontend/build/` directory
   - Upload

3. **Enable Static Website Hosting**:
   - Properties tab → Static website hosting → Edit
   - Enable
   - Index document: `index.html`
   - Error document: `index.html` (for React Router)
   - Save

### Step 6.2: Create CloudFront Distribution

**AWS Console**:

1. **CloudFront → Create distribution**

2. **Origin Settings**:
   - Origin domain: Select your S3 bucket (`timeclothing-frontend.s3.amazonaws.com`)
   - Origin access: Legacy access identities
   - Create new OAI → Create
   - Bucket policy: Yes, update the bucket policy

3. **Default Cache Behavior**:
   - Viewer protocol policy: Redirect HTTP to HTTPS
   - Allowed HTTP methods: GET, HEAD, OPTIONS
   - Cache policy: CachingOptimized

4. **Settings**:
   - Price class: Use all edge locations (best performance)
   - Alternate domain name (CNAME): your-domain.com (optional)
   - Custom SSL certificate: Request certificate (optional)
   - Default root object: `index.html`

5. **Create distribution**

6. **Wait 10-15 minutes for deployment**

7. **Copy Distribution Domain Name**: `d1234abcd.cloudfront.net`

### Step 6.3: Test Frontend

Visit: `https://d1234abcd.cloudfront.net`

You should see your black & orange Time Clothing BI interface!

---

## Phase 7: Security & Environment Variables

### Step 7.1: Store Secrets in AWS Secrets Manager

**AWS Console**:

1. **Secrets Manager → Store a new secret**
2. **Secret type**: Other type of secret
3. **Key/value pairs**:
   ```json
   {
     "SFTP_HOST": "your-host.com",
     "SFTP_PORT": "22",
     "SFTP_USERNAME": "your-username",
     "SFTP_PASSWORD": "your-password",
     "SFTP_REMOTE_DIR": "/path/to/csvs",
     "OPENROUTER_API_KEY": "your-key"
   }
   ```
4. **Secret name**: `timeclothing/sftp`
5. **Create secret**

### Step 7.2: Update Lambda Functions to Use Secrets Manager

Add this to your Lambda functions:

```python
import boto3
import json

def get_secrets():
    client = boto3.client('secretsmanager')
    response = client.get_secret_value(SecretId='timeclothing/sftp')
    return json.loads(response['SecretString'])

# At start of lambda_handler:
secrets = get_secrets()
os.environ.update(secrets)
```

### Step 7.3: Create S3 Buckets for Data

```bash
# From AWS CLI or Console
aws s3 mb s3://timeclothing-csv-data
aws s3 mb s3://timeclothing-reports
```

**Set lifecycle policies** (delete old reports after 30 days):
- S3 → timeclothing-reports → Management → Lifecycle rules
- Create rule: Delete objects after 30 days

---

## Testing & Troubleshooting

### Test Checklist

1. ✅ **EC2 Backend**:
   ```bash
   ssh ec2-user@YOUR_EC2_IP
   cd timeclothing-bi
   source venv/bin/activate
   python sync_from_sftp.py  # Should succeed
   python analyses/daily_delivery_report.py  # Should create PDF
   ```

2. ✅ **Lambda Functions**:
   - Test each Lambda from AWS Console (Test tab)
   - Check CloudWatch Logs for errors

3. ✅ **API Gateway**:
   ```bash
   # Test POST /chat
   curl -X POST https://YOUR_API_URL/prod/chat \
     -H "Content-Type: application/json" \
     -H "x-api-key: YOUR_API_KEY" \
     -d '{"message": "How many orders?"}'
   ```

4. ✅ **Frontend**:
   - Visit CloudFront URL
   - Test chat interface
   - Test "Refresh Data" button
   - Test "Generate Report" button

### Common Issues

**Issue**: Lambda timeout
**Solution**: Increase timeout to 15 minutes for SFTP sync

**Issue**: CORS errors in browser
**Solution**: Ensure CORS is enabled on ALL API Gateway methods

**Issue**: Lambda can't access S3
**Solution**: Add S3 permissions to Lambda execution role

**Issue**: Frontend shows "Network Error"
**Solution**: Check API Gateway URL and API key in `App.tsx`

**Issue**: PDF not downloading
**Solution**: Check S3 presigned URL expiration (increase to 3600 seconds)

---

## Cost Estimate

**Monthly costs** (assuming 1000 queries/day):

| Service | Usage | Cost |
|---------|-------|------|
| EC2 (t2.medium) | 24/7 | ~$35/month |
| Lambda | 30,000 invocations | ~$5/month |
| API Gateway | 30,000 requests | ~$0.10/month |
| S3 Storage | 5 GB | ~$0.12/month |
| CloudFront | 10 GB transfer | ~$1/month |
| **Total** | | **~$41/month** |

**Cost Optimization**:
- Use EC2 Reserved Instance: Save 30% (~$10/month)
- Stop EC2 overnight if not needed: Save 50% (~$17/month)
- Use Lambda instead of EC2: Eliminate EC2 costs entirely

---

## Next Steps

1. ✅ Complete Phase 1-7 deployment
2. 🔄 Set up monitoring (CloudWatch dashboards)
3. 🔄 Configure alerts (SNS notifications for errors)
4. 🔄 Add authentication (AWS Cognito for user login)
5. 🔄 Custom domain (Route 53 + ACM certificate)
6. 🔄 CI/CD pipeline (GitHub Actions → automatic deployments)

---

## Support Resources

- **AWS Documentation**: https://docs.aws.amazon.com/
- **Lambda Best Practices**: https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html
- **React on S3**: https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteHosting.html

**Questions?** Check CloudWatch Logs first, then AWS Support Forums.

---

**Last Updated**: 2025-12-05
**Document Version**: 1.0
**Deployment Target**: AWS (EC2 + Lambda + S3 + CloudFront)
