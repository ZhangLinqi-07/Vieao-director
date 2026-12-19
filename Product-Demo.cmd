@echo off
setlocal
set "root=%LOCALAPPDATA%\VideoDirector\studio-v1"
set "cli=%root%\bin\video-director.cmd"
set "demo=%root%\projects\Dial"
if not exist "%cli%" (
  echo Run Install.cmd or Install-Light.cmd first.
  pause
  exit /b 1
)
if not exist "%demo%\project.json" (
  call "%cli%" init "%demo%" --turntable --style apple --size 1280x720 --fps 24
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
call "%cli%" edit "%demo%"
if errorlevel 1 pause
