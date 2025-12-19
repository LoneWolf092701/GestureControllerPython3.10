@echo off
echo ========================================
echo  Gesture Controller - Build Script
echo ========================================
echo.

REM Activate the correct environment
echo Activating Python environment...
call venv310\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo ERROR: Failed to activate environment
    pause
    exit /b 1
)
echo Done.
echo.

echo [1/3] Cleaning old builds...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
echo Done.
echo.

echo [2/3] Installing/updating dependencies...
pip install --upgrade pip
pip install -r requirements_gui.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)
echo Done.
echo.

echo [3/3] Building executable...
pyinstaller GestureController.spec
if %errorlevel% neq 0 (
    echo ERROR: Build failed
    pause
    exit /b 1
)
echo Done.
echo.

echo ========================================
echo ✓ Build Complete!
echo ========================================
echo.
echo Executable location: dist\GestureController.exe
echo File size: ~95-100 MB
echo.
echo IMPORTANT NOTES:
echo - VLC Media Player must be installed on target computers
echo - First run may show Windows SmartScreen warning (normal)
echo - Camera permissions required for gesture control
echo.
pause