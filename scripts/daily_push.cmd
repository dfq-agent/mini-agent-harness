@echo off
setlocal EnableExtensions

set "LOG=%LOCALAPPDATA%\LaborRights\daily_push.log"
if not exist "%LOCALAPPDATA%\LaborRights" mkdir "%LOCALAPPDATA%\LaborRights" >nul 2>&1

echo.>> "%LOG%"
echo [%date% %time%] start>> "%LOG%"

if /I "%~1"=="--dry-run" set "DRY_RUN=1"
set "GIT_TERMINAL_PROMPT=0"

cd /d "E:\lcc\mini-harness"
if errorlevel 1 (
  echo [%date% %time%] cd failed>> "%LOG%"
  exit /b 1
)

"C:\Program Files\Git\bin\bash.exe" scripts/daily_push.sh >> "%LOG%" 2>&1
if errorlevel 1 goto push_failed
echo [%date% %time%] exit=0 >> "%LOG%"
exit /b 0

:push_failed
echo [%date% %time%] exit=1 >> "%LOG%"
exit /b 1
