@echo off
setlocal DisableDelayedExpansion
set "MAYA_CODEX_SETUP_SCRIPT=%~dp0..\setup_panel.py"
set "MAYA_CODEX_SETUP_ACTION=%~1"

rem Pass the script path via Unicode environment variables; some mayapy builds
rem narrow their command-line arguments before Python reads them.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command ^
    "$version = '2024'; $name = 'Maya' + $version;" ^
    "$reg = @('HKLM:\SOFTWARE\Autodesk\Maya\2024\Setup\InstallPath', 'HKLM:\SOFTWARE\WOW6432Node\Autodesk\Maya\2024\Setup\InstallPath', 'HKCU:\SOFTWARE\Autodesk\Maya\2024\Setup\InstallPath');" ^
    "$roots = @(foreach ($r in $reg) { (Get-ItemProperty -LiteralPath $r -ErrorAction SilentlyContinue).MAYA_INSTALL_LOCATION });" ^
    "if ($env:ProgramFiles) { $roots += Join-Path $env:ProgramFiles ('Autodesk\' + $name) };" ^
    "$candidates = @(foreach ($root in $roots) { if ($root) { Join-Path $root 'bin\mayapy.exe'; Join-Path $root 'mayapy.exe' } });" ^
    "function IsMaya2024Python($candidate) { if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) { $info = Get-Item -LiteralPath $candidate; return ($info.Name -ieq 'mayapy.exe' -and $info.VersionInfo.ProductMajorPart -eq 24) }; return $false };" ^
    "$mayapy = $candidates | Where-Object { IsMaya2024Python $_ } | Select-Object -First 1;" ^
    "if (!$mayapy) { Add-Type -AssemblyName System.Windows.Forms; $picker = New-Object Windows.Forms.OpenFileDialog; $picker.Title = 'Select Maya 2024 bin\mayapy.exe'; $picker.Filter = 'Maya Python (mayapy.exe)|mayapy.exe'; $picker.CheckFileExists = $true; try { if ($picker.ShowDialog() -ne 'OK') { exit 2 }; $mayapy = $picker.FileName } finally { $picker.Dispose() } };" ^
    "if (!(IsMaya2024Python $mayapy)) { Write-Output 'Maya 2024 mayapy.exe was not found. Select mayapy.exe from the Maya 2024 bin folder.'; exit 1 };" ^
    "$options = @('--interactive'); if ($env:MAYA_CODEX_SETUP_ACTION -eq 'remove') { $mayaExe = Join-Path (Split-Path -LiteralPath $mayapy) 'maya.exe'; if (Get-Process -Name maya -ErrorAction SilentlyContinue | Where-Object { $_.Path -ieq $mayaExe }) { Write-Output 'Close Maya 2024, then double-click Uninstall Maya Codex again.'; exit 1 }; $options += '--remove' };" ^
    "Write-Output ('Maya 2024 Python: ' + $mayapy); & $mayapy -B -c 'import os,runpy; runpy.run_path(os.environ[''MAYA_CODEX_SETUP_SCRIPT''],run_name=''__main__'')' @options; exit $LASTEXITCODE"
set "MAYA_CODEX_SETUP_EXIT=%ERRORLEVEL%"
echo.
if "%MAYA_CODEX_SETUP_EXIT%"=="0" echo Done. Open Maya 2024 to check the Codex AI menu.
if not "%MAYA_CODEX_SETUP_EXIT%"=="0" echo Setup did not complete. See the message above.
if /I not "%~2"=="--no-pause" pause
exit /b %MAYA_CODEX_SETUP_EXIT%
