@echo off
rem Sanal devreyi (PICSimLab) ve arayuzu birlikte acar. Once install_all.bat calistirilmis olmali.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum\simulasyon.ps1"
echo.
pause
