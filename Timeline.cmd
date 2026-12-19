@echo off
setlocal
set "vd=%LOCALAPPDATA%\VideoDirector\studio-v1\bin\video-director.cmd"
if not exist "%vd%" (
  echo Run Install.cmd first.
  pause
  exit /b 1
)
call "%vd%" edit %*
if errorlevel 1 pause
