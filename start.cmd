@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 goto try_py
python -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>nul
if errorlevel 1 goto try_py
python app.py
goto done
:try_py
where py >nul 2>nul
if errorlevel 1 goto missing
py -3 -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>nul
if errorlevel 1 goto missing
py -3 app.py
goto done
:missing
echo Python 3.10 or newer is required. Install Python from https://www.python.org/downloads/
:done
pause
