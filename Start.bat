@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "FINDIT_FRIENDS_DIR="
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
 python -m venv .venv
 if errorlevel 1 goto failed
)
"%PY%" -c "import fastapi,uvicorn,numpy,onnxruntime,PIL" >nul 2>&1
if errorlevel 1 (
 "%PY%" -m pip install -r requirements.txt
 if errorlevel 1 goto failed
)
echo FindIt - Friends board
echo 1. Start on this computer only
echo 2. Start for friends on trusted Wi-Fi - unencrypted HTTP, use test passwords
echo 3. Back up the board
echo 4. Replace the signup code - existing accounts keep working
echo 5. Class demo - two fictional accounts and illustrated examples
choice /c 12345 /m "Choose a mode"
if errorlevel 5 (
 "%PY%" friends\classroom.py
) else if errorlevel 4 (
 "%PY%" friends\launch.py rotate
) else if errorlevel 3 (
 "%PY%" friends\launch.py backup
) else if errorlevel 2 (
 "%PY%" friends\launch.py wifi
) else (
 "%PY%" friends\launch.py local
)
pause
exit /b
:failed
echo Python 3.11 x64 and internet for first setup are required.
pause
exit /b 1
