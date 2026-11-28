@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
set PY=python
where python >nul 2>nul
if errorlevel 1 set PY=py -3
%PY% scripts\control.py restart
if errorlevel 1 timeout /t 6 >nul
