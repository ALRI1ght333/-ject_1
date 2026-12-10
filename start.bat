@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title TMGUI - Turing Machine Simulator

rem ============================================================
rem  TMGUI launcher (Windows)
rem  Double-click this file to start the simulator.
rem  It only needs a normal Python 3 installation; no compiling.
rem ============================================================

set "PY_CMD="

rem --- 1) Try the official Python launcher (py.exe) ---
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY_CMD=py -3"
)

rem --- 2) Try "python" on PATH (verify it is a real Python 3.8+) ---
if not defined PY_CMD (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
        if not errorlevel 1 set "PY_CMD=python"
    )
)

rem --- 3) Try "python3" on PATH ---
if not defined PY_CMD (
    where python3 >nul 2>nul
    if not errorlevel 1 (
        python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
        if not errorlevel 1 set "PY_CMD=python3"
    )
)

if not defined PY_CMD goto :no_python

rem --- tkinter is required by the GUI ---
%PY_CMD% -c "import tkinter" >nul 2>nul
if errorlevel 1 goto :no_tkinter

echo Starting the Turing machine simulator...
echo (Close the simulator window to return to this console.)
echo.

%PY_CMD% "TMGUI.py"

if errorlevel 1 (
    echo.
    echo [TMGUI] The program exited with an error.
    echo Please take a screenshot of this window if you need help.
    pause
)

exit /b 0


:no_python
echo.
echo  [TMGUI] Python 3 was not found on this computer.
echo.
echo  Python 3.8 or newer is required to run the .py version.
echo  Download it here:
echo      https://www.python.org/downloads/
echo.
echo  During installation, please tick:
echo      "Add python.exe to PATH"
echo.
echo  Then double-click this file again.
echo.
pause
exit /b 1


:no_tkinter
echo.
echo  [TMGUI] This Python installation does not include tkinter.
echo.
echo  Please install the official Python from python.org and keep
echo  the "tcl/tk and IDLE" option enabled, then try again.
echo.
pause
exit /b 1
