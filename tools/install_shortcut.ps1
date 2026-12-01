# miniPuffer - one-time setup: desktop shortcut (normal PowerShell, no admin needed)
#
#   powershell -ExecutionPolicy Bypass -File C:\01apps\miniDisplay\minipuffer\minipuffer\tools\install_shortcut.ps1
#
# Creates a desktop shortcut "miniPuffer" that runs run.py with the venv's pythonw.exe
# (no window; messages go to logs\minipuffer.log), with the puffer icon (assets\minipuffer.ico).
# Unlike miniDisplay there is no scheduled task: miniPuffer doesn't need admin rights.
#
# Safe to re-run (overwrites the shortcut). To remove: delete the shortcut from the desktop.
# Remember: quit miniDisplay before starting miniPuffer (only one app can use COM7).

$ErrorActionPreference = "Stop"

$Code    = Split-Path -Parent $PSScriptRoot                                 # ...\minipuffer\minipuffer
$Venv    = Join-Path (Split-Path -Parent (Split-Path -Parent $Code)) ".venv" # ...\miniDisplay\.venv
$Pythonw = Join-Path $Venv "Scripts\pythonw.exe"
$RunPy   = Join-Path $Code "run.py"
$Icon    = Join-Path $Code "assets\minipuffer.ico"

foreach ($p in @($Pythonw, $RunPy, $Icon)) {
    if (-not (Test-Path $p)) { throw "Missing: $p" }
}

$Desktop  = [Environment]::GetFolderPath("Desktop")
$Shortcut = Join-Path $Desktop "miniPuffer.lnk"
$ws  = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut($Shortcut)
$lnk.TargetPath       = $Pythonw
$lnk.Arguments        = "`"$RunPy`""
$lnk.WorkingDirectory = $Code
$lnk.IconLocation     = $Icon
$lnk.Description      = "Start miniPuffer (quit miniDisplay first)"
$lnk.Save()
Write-Host "Desktop shortcut created: $Shortcut"
Write-Host "Done. Quit miniDisplay, then double-click 'miniPuffer' on the desktop."
