@echo off
call "%~dp0Install.cmd" -SkillsOnly %*
exit /b %errorlevel%
