@echo off
rem Double-click: starts VivaVoce if it is off, stops it if it is on.
set SITE=/home/agam/projects/Projects/VivaVoce/scripts/site.sh
for /f %%s in ('wsl.exe -e bash %SITE% status') do set STATE=%%s
if "%STATE%"=="on" (
  wsl.exe -e bash %SITE% off
  timeout /t 2 >nul
) else (
  start "VivaVoce server - close this window to stop" /min wsl.exe -e bash %SITE% on
  echo Starting VivaVoce... the browser opens in about 20 seconds.
  timeout /t 20 >nul
  start "" http://localhost:3000
)
