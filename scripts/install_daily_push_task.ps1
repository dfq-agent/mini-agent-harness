# 注册 Windows 计划任务：每天 21:00 运行 scripts/daily_push.cmd
# 用法（普通 PowerShell 即可）：powershell -ExecutionPolicy Bypass -File scripts\install_daily_push_task.ps1

$ErrorActionPreference = "Stop"

$taskName = "LaborRights Daily Git Push"
$project = "E:\lcc\mini-harness"
$wrapper = Join-Path $project "scripts\daily_push.cmd"

if (-not (Test-Path $wrapper)) {
    throw "找不到 $wrapper"
}

$action = New-ScheduledTaskAction `
    -Execute "C:\Windows\System32\cmd.exe" `
    -Argument ('/c "{0}"' -f $wrapper) `
    -WorkingDirectory $project

$trigger = New-ScheduledTaskTrigger -Daily -At "21:00"

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15)

$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Description "Daily git add/commit/push for LaborRights Navigator at 21:00" `
    -Force | Out-Null

Get-ScheduledTask -TaskName $taskName | Select-Object TaskName, State
Get-ScheduledTaskInfo -TaskName $taskName | Select-Object NextRunTime, LastRunTime, LastTaskResult
