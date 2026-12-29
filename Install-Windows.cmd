@echo off
setlocal EnableExtensions DisableDelayedExpansion
echo Astra Research 3.6.0 - installs five Codex skills and the local drawing environment.
echo First install needs Internet access and 3 GB free. Original 2.1, 3.0, 3.0.1, 3.1.0, 3.2.0, 3.3.0, 3.4.0 and 3.5.0 can upgrade offline. Installs per user. No administrator required.
set "CODEX_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%CODEX_PY%" goto check_standard
"%CODEX_PY%" -X utf8 -I -B -c "import sys;sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 goto use_bundled
:check_standard
py -3.12 -X utf8 -I -B -c "import sys;sys.exit(0)" >nul 2>&1
if not errorlevel 1 goto use_py312
py -3 -X utf8 -I -B -c "import sys;sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 goto use_launcher
python -X utf8 -I -B -c "import sys;sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if not errorlevel 1 goto use_python
echo Could not find Python 3.10 or newer. See README.md for manual setup.
set "RESULT=2"
goto finish
:use_bundled
"%CODEX_PY%" -X utf8 -I -B "%~dp0install.py"
set "RESULT=%ERRORLEVEL%"
goto finish
:use_py312
py -3.12 -X utf8 -I -B "%~dp0install.py"
set "RESULT=%ERRORLEVEL%"
goto finish
:use_launcher
py -3 -X utf8 -I -B "%~dp0install.py"
set "RESULT=%ERRORLEVEL%"
goto finish
:use_python
python -X utf8 -I -B "%~dp0install.py"
set "RESULT=%ERRORLEVEL%"
:finish
if "%RESULT%"=="0" (echo Ready. In Codex select GPT-6.3 Astra with Persistent and type $astra-research followed by your topic.) else (echo Installation stopped. See the message above and README.md. Retry after fixing it.)
if /i not "%~1"=="--no-pause" pause
exit /b %RESULT%
