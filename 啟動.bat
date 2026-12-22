@echo off
rem UTF-8 without BOM, CRLF. cmd keeps reading a file in the code page it was opened in, whatever chcp says
rem later, and then cuts Chinese lines in the middle. So: switch the code page, then open this file again.
if defined LEDGER_START_UTF8 goto utf8
set LEDGER_START_UTF8=1
chcp 65001 >nul
"%ComSpec%" /d /c call "%~f0" %*
exit /b %errorlevel%

:utf8
title Ledger Room
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -c "import importlib.util as u, sys; sys.exit(any(u.find_spec(m) is None for m in ('openvino_genai', 'rapidocr_onnxruntime', 'cv2', 'PIL', 'numpy')))" >nul 2>nul
if errorlevel 1 (
  echo.
  echo Ledger Room 還沒有裝好，所以開不起來。
  echo.
  echo 在這個資料夾打開命令提示字元，依序執行下面兩行。電腦要先裝好 Python 3.12，這一步要連網。
  echo.
  echo     python -m venv .venv
  echo     .venv\Scripts\python -m pip install -r requirements.txt
  echo.
  echo 裝好以後，再按兩下 啟動.bat。
  echo.
  echo 按任意鍵關掉這個視窗。
  pause >nul
  exit /b 1
)
".venv\Scripts\python.exe" -m web.server --open %*
if errorlevel 1 (
  echo.
  echo Ledger Room 沒有開起來，或是中途停掉了，原因寫在上面。
  echo 可以再按兩下 啟動.bat 試一次。還是不行，把這個視窗拍下來，傳給協助你的人。
  echo.
  echo 按任意鍵關掉這個視窗。
  pause >nul
  exit /b 1
)
"%SystemRoot%\System32\timeout.exe" /t 5 >nul 2>nul
exit /b 0
