@echo off
setlocal
pushd "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0install\bootstrap.ps1" %*
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" echo Installation did not finish. Check the message above, then rerun Install.cmd.
if not defined VD_NO_PAUSE pause
exit /b %rc%
