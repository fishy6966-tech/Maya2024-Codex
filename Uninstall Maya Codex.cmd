@echo off
call "%~dp0installer\windows.cmd" remove "%~1"
exit /b %ERRORLEVEL%
