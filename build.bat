@echo off
cd /d "%~dp0"
tasklist /fi "imagename eq MeetEar.exe" 2>nul | find /i "MeetEar.exe" >nul
if not errorlevel 1 (
  echo [ERROR] MeetEar.exe is still running. Right-click the speaker icon, choose Exit, then run build.bat again.
  pause
  exit /b 1
)
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" set CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe
if not exist "%CSC%" (
  echo [ERROR] csc.exe not found. .NET Framework 4.x is required.
  pause
  exit /b 1
)
"%CSC%" /nologo /codepage:65001 /target:winexe /platform:anycpu /optimize+ /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Management.dll /out:MeetEar.exe MeetEar.cs
if errorlevel 1 (
  echo.
  echo [ERROR] Build failed.
  pause
  exit /b 1
)
echo.
echo OK! MeetEar.exe is ready. Double-click it to start.
pause
