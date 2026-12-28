@echo off
rem @@JAM_NAME@@ launcher. Double-click to play, or run: .\launcher.bat help
rem You may edit this file in a PR. To add an option: add a line to the list below,
rem a matching :label section, and a line under :help. No other .bat file is accepted.
setlocal
cd /d "%~dp0"

set "OPTION=%~1"
if not defined OPTION set "OPTION=play"

if /i "%OPTION%"=="play" goto play
if /i "%OPTION%"=="editor" goto editor
if /i "%OPTION%"=="setup" goto setup
if /i "%OPTION%"=="help" goto help
echo Unknown option: "%OPTION%"
call :help
exit /b 1

:play
call :find_tools || goto failed
%JAM% play || goto failed
exit /b 0

:editor
call :find_tools || goto failed
echo Opening the editor. Keep this window open while you use it.
%JAM% editor || goto failed
exit /b 0

:setup
python -m pip install -r requirements-jam.txt || goto failed
python -m jamwich join || goto incomplete
echo Setup finished. Run .\launcher.bat to play.
pause
exit /b 0

:incomplete
echo.
echo Setup is not finished. Fix what is listed above, then run .\launcher.bat setup again.
echo If the engine is installed, you can already play: .\launcher.bat
pause
exit /b 1

:help
echo.
echo   .\launcher.bat           Play the game
echo   .\launcher.bat editor    Open the project in the editor
echo   .\launcher.bat setup     Install or repair the engine and the jam tools
echo   .\launcher.bat help      Show this list
echo.
exit /b 0

:find_tools
set "JAM=python -m jamwich"
python -c "import jamwich" >nul 2>nul && exit /b 0
echo The jam tools are not installed. Run this first: .\launcher.bat setup
exit /b 1

:failed
echo.
echo Something went wrong. Read the messages above. If the engine is missing, run: .\launcher.bat setup
pause
exit /b 1
