@echo off
call "%~dp0installer\windows.cmd" install "%~1"
exit /b %ERRORLEVEL%
