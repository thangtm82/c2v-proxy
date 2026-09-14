@echo off
REM VPN Proxy Pool - Desktop App
set "PATH=C:\Program Files\Docker\Docker\resources\bin;%PATH%"
cd /d "%~dp0"
python desktop\main.py
