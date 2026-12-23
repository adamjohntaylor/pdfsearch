# wrapper.ps1 - runs inside Windows Sandbox at logon (put there by tests\sandbox\Start-Trial.ps1): tries the
# release's setup with trial.cmd as a standard user it makes, then as the sandbox's administrator. Logs to C:\out.
$ErrorActionPreference = "Continue"
function Log($t) { Add-Content -Path C:\out\wrapper.log -Value ("" + (Get-Date -Format HH:mm:ss) + " " + $t) }
function Wait-Trial($name, $minutes) {
    $until = (Get-Date).AddMinutes($minutes)
    while ((Get-Date) -lt $until -and -not (Test-Path "C:\trial\out\$name\DONE")) {
        Start-Sleep 10
        Copy-Item "C:\trial\out\$name" C:\out -Recurse -Force -ErrorAction SilentlyContinue
    }
    Copy-Item "C:\trial\out\$name" C:\out -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path "C:\trial\out\$name\DONE") { Log "$name finished" } else { Log "$name TIMED OUT" }
}
Log "wrapper started as $env:USERNAME"
Log ("internet: " + (Test-NetConnection www.python.org -Port 443 -InformationLevel Quiet -WarningAction SilentlyContinue))
New-Item -ItemType Directory C:\trial\in, C:\trial\out -Force | Out-Null
Copy-Item C:\in\* C:\trial\in -Recurse -Force
icacls C:\trial /grant "*S-1-5-32-545:(OI)(CI)F" /T | Out-Null
# Windows Sandbox checks every file an installer writes against Smart App Control, which makes an MSI take
# a quarter of an hour. Turned off here, in the sandbox only, so that the trial measures the setup and not that.
try {
    reg add "HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy" /v VerifiedAndReputablePolicyState /t REG_DWORD /d 0 /f | Out-Null
    "`n" | CiTool.exe --refresh | Out-Null
    Log "Smart App Control turned off in the sandbox"
} catch { Log ("Smart App Control not changed: " + $_.Exception.Message) }
$pw = "Pdf-Search-Trial-" + (Get-Random -Maximum 99999) + "!aZ"
$sec = ConvertTo-SecureString $pw -AsPlainText -Force
try {
    New-LocalUser -Name tester -Password $sec -PasswordNeverExpires -ErrorAction Stop | Out-Null
    Add-LocalGroupMember -SID S-1-5-32-545 -Member tester -ErrorAction Stop
    Log ("tester made; groups: " + ((Get-LocalGroup | Where-Object { (Get-LocalGroupMember $_ -ErrorAction SilentlyContinue).Name -like "*\tester" }).Name -join ", "))
} catch { Log ("could not make tester: " + $_.Exception.Message) }
$cred = New-Object System.Management.Automation.PSCredential(($env:COMPUTERNAME + "\tester"), $sec)
try {
    Start-Process cmd.exe -ArgumentList "/c C:\trial\in\trial.cmd tester" -Credential $cred -WorkingDirectory C:\trial -ErrorAction Stop
    Log "tester trial started"
    Wait-Trial "tester" 40
} catch { Log ("could not start as tester: " + $_.Exception.Message) }
Get-Process python, pythonw, msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep 3
Log "admin trial started"
Start-Process cmd.exe -ArgumentList "/c C:\trial\in\trial.cmd admin"
Wait-Trial "admin" 40
Log "all done"
Set-Content C:\out\DONE "done"
