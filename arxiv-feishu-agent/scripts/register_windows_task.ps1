$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ScriptPath = Join-Path $ProjectRoot "scripts\run_daily_digest.ps1"

$Action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$ScriptPath`"" `
    -WorkingDirectory $ProjectRoot

$Trigger = New-ScheduledTaskTrigger -Daily -At 9:00
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable

Register-ScheduledTask `
    -TaskName "ArxivFeishuDailyDigest" `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Daily 09:00 arXiv information retrieval digest to Feishu" `
    -Force

Write-Host "Registered task: ArxivFeishuDailyDigest, daily at 09:00."
