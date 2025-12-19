@echo off
REM Debug build script with console window visible
REM Use this to see detailed error messages

echo ========================================
echo  Gesture Controller - DEBUG Build
echo ========================================
echo.

REM Activate environment
call venv310\Scripts\activate.bat
echo.

echo [1/3] Cleaning old builds...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
echo Done.
echo.

echo [2/3] Installing dependencies...
pip install -r requirements_gui.txt
echo Done.
echo.

echo [3/3] Building DEBUG executable with console...
pyinstaller --name="GestureController_Debug" ^
    --onefile ^
    --console ^
    --noconfirm ^
    --clean ^
    --collect-all mediapipe ^
    --collect-all cv2 ^
    --collect-all numpy ^
    --copy-metadata mediapipe ^
    --hidden-import=mediapipe ^
    --hidden-import=mediapipe.python ^
    --hidden-import=mediapipe.python.solutions ^
    --hidden-import=mediapipe.python.solutions.hands ^
    --hidden-import=mediapipe.python.solutions.drawing_utils ^
    --hidden-import=mediapipe.python._framework_bindings ^
    --hidden-import=cv2 ^
    --hidden-import=numpy ^
    --hidden-import=PIL ^
    --hidden-import=vlc ^
    gesture_controller_gui.py

echo.
echo ========================================
echo Debug build complete!
echo ========================================
echo.
echo Executable: dist\GestureController_Debug.exe
echo.
echo This version shows a console with error messages.
echo Use this to diagnose any problems.
echo.
pause