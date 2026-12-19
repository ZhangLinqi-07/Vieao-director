@echo off
call "%~dp0Install.cmd" -NoBlender %*
exit /b %errorlevel%
