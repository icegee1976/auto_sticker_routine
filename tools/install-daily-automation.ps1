param(
    [string]$TaskName = "LINE Sticker Forge Daily",
    [string]$Time = "08:30",
    [string]$Config = ".\automation\config.json",
    [int]$Sets = 3,
    [int]$Count = 24,
    [switch]$Mock,
    [switch]$Upload,
    [switch]$Submit,
    [switch]$UploadNonInteractive,
    [int]$UploadFormTimeoutSeconds = 300,
    [int]$UploadKeepOpenSeconds = 0,
    [switch]$IgnoreThemeMemory
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Runner = Join-Path $Root "tools\run-daily-automation.ps1"

if (-not (Test-Path $Runner)) {
    throw "Runner not found: $Runner"
}

$argumentParts = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$Runner`"",
    "-Config", "`"$Config`"",
    "-Sets", "$Sets",
    "-Count", "$Count"
)
if ($Mock) { $argumentParts += "-Mock" }
if ($Upload) { $argumentParts += "-Upload" }
if ($Submit) { $argumentParts += "-Submit" }
if ($UploadNonInteractive) { $argumentParts += "-UploadNonInteractive" }
if ($UploadFormTimeoutSeconds) { $argumentParts += @("-UploadFormTimeoutSeconds", "$UploadFormTimeoutSeconds") }
if ($UploadKeepOpenSeconds) { $argumentParts += @("-UploadKeepOpenSeconds", "$UploadKeepOpenSeconds") }
if ($IgnoreThemeMemory) { $argumentParts += "-IgnoreThemeMemory" }

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument ($argumentParts -join " ") -WorkingDirectory $Root
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
$UserId = if ($env:USERDOMAIN -and $env:USERNAME) { "$($env:USERDOMAIN)\$($env:USERNAME)" } else { [System.Security.Principal.WindowsIdentity]::GetCurrent().Name }
$principal = New-ScheduledTaskPrincipal -UserId $UserId -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 6)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Write-Host "Scheduled task installed: $TaskName"
Write-Host "Daily time: $Time"
Write-Host "Runner: $Runner"
