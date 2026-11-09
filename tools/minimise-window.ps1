# minimise-window.ps1 - called by PDFSearch-RUN.bat after it hands the server over to
# Windows Terminal. Windows Terminal ignores "start /min" and the shortcut's "Run:
# Minimized" only affects the console that ran the batch file, so: if THAT console is
# minimised (i.e. the shortcut asked for it), find the new window by its title and
# minimise it too. Otherwise do nothing. No administrator rights needed.
param([string]$Title = "PDF SEARCH SERVER", [int]$WaitSeconds = 10)
$sig = @"
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll")]   public static extern bool IsIconic(IntPtr hWnd);
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindow(string cls, string title);
[DllImport("user32.dll")]   public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
"@
$w = Add-Type -MemberDefinition $sig -Name Win -Namespace PDFSearch -PassThru
$me = $w::GetConsoleWindow()
if ($me -eq [IntPtr]::Zero -or -not $w::IsIconic($me)) { exit 0 }
$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ((Get-Date) -lt $deadline) {
    $h = $w::FindWindow($null, $Title)
    if ($h -ne [IntPtr]::Zero -and $h -ne $me) { Start-Sleep -Milliseconds 300; $w::ShowWindow($h, 6) | Out-Null; exit 0 }  # 6 = SW_MINIMIZE
    Start-Sleep -Milliseconds 200
}
exit 0
