@echo off
rem SAGE (Akilli Sera): gerekli programlari kurar. Asil isi kurulum\kur.ps1 yapar.
setlocal
set "SCRIPT=%~dp0kurulum\kur.ps1"
if not exist "%SCRIPT%" (
  echo kurulum\kur.ps1 bulunamadi. Repoyu eksiksiz indirdiginizden emin olun.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %*
echo.
pause
