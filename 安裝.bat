@echo off
rem UTF-8 without BOM, CRLF. The code page is switched and this file opened again, as in the start file (which says why).
if defined LEDGER_START_UTF8 goto utf8
set LEDGER_START_UTF8=1
chcp 65001 >nul
"%ComSpec%" /d /c call "%~f0" %*
exit /b %errorlevel%

:utf8
title Ledger Room 安裝
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo.
echo 安裝 Ledger Room。要連網路，會下載約 3 GB，請不要關掉這個視窗。
echo.
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo 這台電腦還沒有 Python 3.12。
  echo 到 https://www.python.org/downloads/release/python-31210/ 下載 Windows installer ^(64-bit^)，裝好以後再按兩下 安裝.bat。
  goto fail
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 goto broken
echo 第 1 步，共 2 步：安裝程式需要的元件
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto broken
echo 第 2 步，共 2 步：下載讀發票用的模型（約 2 GB）
".venv\Scripts\python.exe" -m ledger_room.get_model
if errorlevel 1 goto broken
echo.
echo 裝好了。之後都不用連網路，按兩下 啟動.bat 就能用。
echo.
echo 按任意鍵關掉這個視窗。
pause >nul
exit /b 0
:broken
echo.
echo 沒有裝完，原因寫在上面。多半是網路斷了或硬碟空間不夠，處理好再按兩下 安裝.bat，會從沒做完的地方接著裝。
:fail
echo.
echo 按任意鍵關掉這個視窗。
pause >nul
exit /b 1
