@echo off
rem The show table: three questions and the sample firm. Nothing can be changed or saved.
rem Opened again in UTF-8, as in the start file (which says why).
if defined LEDGER_START_UTF8 goto utf8
set LEDGER_START_UTF8=1
chcp 65001 >nul
"%ComSpec%" /d /c call "%~f0" %*
exit /b %errorlevel%

:utf8
call "%~dp0啟動.bat" --booth
exit /b %errorlevel%
