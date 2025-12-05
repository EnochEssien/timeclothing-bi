# PowerShell Script to Package Lambda Functions
# Run from lambda_functions directory

Write-Host "Packaging Lambda Functions..." -ForegroundColor Cyan

# Function 1: Conversational Agent
Write-Host "`n[1/3] Packaging ConversationalAgentLambda..." -ForegroundColor Yellow
if (Test-Path "conversational_agent_lambda.zip") {
    Remove-Item "conversational_agent_lambda.zip"
}
Compress-Archive -Path "lambda_conversational_agent.py", "conversational_agent_module.py" -DestinationPath "conversational_agent_lambda.zip"
Write-Host "✓ Created: conversational_agent_lambda.zip" -ForegroundColor Green

# Function 2: SFTP Sync
Write-Host "`n[2/3] Packaging SyncFromSFTPLambda..." -ForegroundColor Yellow
if (Test-Path "sync_sftp_lambda.zip") {
    Remove-Item "sync_sftp_lambda.zip"
}
Compress-Archive -Path "lambda_sync_sftp.py" -DestinationPath "sync_sftp_lambda.zip"
Write-Host "✓ Created: sync_sftp_lambda.zip" -ForegroundColor Green

# Function 3: Daily Report
Write-Host "`n[3/3] Packaging DailyDeliveryReportLambda..." -ForegroundColor Yellow
if (Test-Path "daily_report_lambda.zip") {
    Remove-Item "daily_report_lambda.zip"
}
Compress-Archive -Path "lambda_daily_report.py", "daily_report_module.py" -DestinationPath "daily_report_lambda.zip"
Write-Host "✓ Created: daily_report_lambda.zip" -ForegroundColor Green

Write-Host "`nPackaging complete!" -ForegroundColor Cyan
Write-Host "Upload these ZIP files to AWS Lambda Console:" -ForegroundColor White
Write-Host "  1. conversational_agent_lambda.zip → ConversationalAgentLambda" -ForegroundColor Gray
Write-Host "  2. sync_sftp_lambda.zip → SyncFromSFTPLambda" -ForegroundColor Gray
Write-Host "  3. daily_report_lambda.zip → DailyDeliveryReportLambda" -ForegroundColor Gray
