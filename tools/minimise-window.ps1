# minimise-window.ps1 - called by PDFSearch-RUN.bat when it was started with --min.
# Windows Terminal ignores "start /min" and a shortcut's "Run: Minimized", so the
# server window is found by its title and minimised from here instead. It waits for
# the window to be visible, minimises it, checks that it stayed minimised (Windows
# Terminal re-shows the window while it is still starting up) and retries.
#   -Force   minimise regardless (the normal call). Without it the window is minimised
#            only when the console running this script is itself minimised, which
#            works for the classic console but not when Windows Terminal is the
#            default terminal (it drops the minimised request).
#   -Log     append what happened to %TEMP%\pdfsearch-minimise.log (for diagnosis).
# No administrator rights needed.
param([string]$Title = "PDF SEARCH SERVER", [int]$WaitSeconds = 15, [switch]$Force, [switch]$Log)
$sig = @"
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll")]   public static extern bool IsIconic(IntPtr hWnd);
[DllImport("user32.dll")]   public static extern bool IsWindowVisible(IntPtr hWnd);
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindow(string cls, string title);
[DllImport("user32.dll")]   public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
"@
$w = Add-Type -MemberDefinition $sig -Name Win -Namespace PDFSearch -PassThru
$logfile = Join-Path $env:TEMP "pdfsearch-minimise.log"
function note($s) { if ($Log) { Add-Content -Path $logfile -Value ("{0:HH:mm:ss.fff} {1}" -f (Get-Date), $s) } }
$me = $w::GetConsoleWindow()
note "start; console=$me iconic=$($w::IsIconic($me)) force=$Force"
if (-not $Force -and ($me -eq [IntPtr]::Zero -or -not $w::IsIconic($me))) { exit 0 }

function find-window {
    $h = $w::FindWindow($null, $Title)                       # exact title
    if ($h -ne [IntPtr]::Zero) { return $h }
    foreach ($p in (Get-Process WindowsTerminal, conhost, cmd -ErrorAction SilentlyContinue)) {   # title by prefix
        if ($p.MainWindowHandle -ne [IntPtr]::Zero -and $p.MainWindowTitle -like "$Title*") { return $p.MainWindowHandle }
    }
    return [IntPtr]::Zero
}

$deadline = (Get-Date).AddSeconds($WaitSeconds)
$tries = 0
while ((Get-Date) -lt $deadline) {
    $h = find-window
    if ($h -eq [IntPtr]::Zero -or -not $w::IsWindowVisible($h)) { Start-Sleep -Milliseconds 200; continue }
    if ($w::IsIconic($h)) { note "minimised ok after $tries tries"; exit 0 }
    $tries++
    $w::ShowWindow($h, 6) | Out-Null                         # 6 = SW_MINIMIZE
    note "ShowWindow(6) on $h try $tries"
    Start-Sleep -Milliseconds 700
    if ($w::IsIconic($h)) { note "minimised ok after $tries tries"; exit 0 }
}
note "gave up; window=$(find-window)"
exit 0
