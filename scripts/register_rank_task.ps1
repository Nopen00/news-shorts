# Registers the daily news ranking task (17:00 and 21:44) for the current Windows user. Run again to update it.
# Remove: Unregister-ScheduledTask -TaskName NewsShortsRanking
$ErrorActionPreference = 'Stop'
$me = "$env:USERDOMAIN\$env:USERNAME"
$py = & py -3.13 -c "import sys, pathlib; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))"
$script = Join-Path $PSScriptRoot 'rank_news.py'

$logon = New-ScheduledTaskTrigger -AtLogOn -User $me
$logon.Delay = 'PT1M'
$settings = @{
    StartWhenAvailable         = $true      # missed while off or asleep: run once the PC is back
    MultipleInstances          = 'Queue'
    ExecutionTimeLimit         = New-TimeSpan -Minutes 25
    AllowStartIfOnBatteries    = $true
    DontStopIfGoingOnBatteries = $true
}
$task = @{
    TaskName  = 'NewsShortsRanking'
    Action    = New-ScheduledTaskAction -Execute $py -Argument "`"$script`" --publish-script" -WorkingDirectory (Split-Path $PSScriptRoot)
    # rank_news.py itself skips outside 17:00-21:55 and when today's round is already done
    Trigger   = @((New-ScheduledTaskTrigger -Daily -At 17:00), (New-ScheduledTaskTrigger -Daily -At 21:44), $logon)
    Settings  = New-ScheduledTaskSettingsSet @settings
    Principal = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
}
Register-ScheduledTask @task -Force | Out-Null
Get-ScheduledTaskInfo -TaskName NewsShortsRanking | Select-Object TaskName, NextRunTime
