@echo off
rem Starts dmx.py (next to this file) with the first Python 3.8 or newer found:
rem DMX_PYTHON, else the Python launcher (py -3), else python.
if defined DMX_PYTHON "%DMX_PYTHON%" -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul && goto custom
py -3 -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul && goto launcher
python -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>nul && goto plain
echo Dromonex: Python 3.8 or newer was not found (py -3 or python). Install it from python.org, or set DMX_PYTHON. 1>&2
exit /b 127
:custom
set "DMX_VIA=cmd/custom"
"%DMX_PYTHON%" -I "%~dp0dmx.py" %*
exit /b
:launcher
set "DMX_VIA=cmd/py"
py -3 -I "%~dp0dmx.py" %*
exit /b
:plain
set "DMX_VIA=cmd/python"
python -I "%~dp0dmx.py" %*
exit /b
