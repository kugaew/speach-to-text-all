@echo off
echo ===================================================
echo   Сборка Speech-to-Text (Версия: Assistant)
echo ===================================================
echo.
echo 1. Установка PyInstaller...
pip install --upgrade pyinstaller

echo.
echo 2. Сборка приложения...
echo.

pyinstaller --noconsole --onefile --clean ^
    --name="SpeechToText_Assistant" ^
    --hidden-import=faster_whisper ^
    --hidden-import=ctranslate2 ^
    --hidden-import=scipy.special.cython_special ^
    --hidden-import=sklearn.utils._typedefs ^
    --hidden-import=sklearn.neighbors._partition_nodes ^
    --hidden-import=pyautogui ^
    --collect-all=customtkinter ^
    --collect-all=faster_whisper ^
    speech_to_text_app.py

echo.
echo ===================================================
echo   ГОТОВО!
echo ===================================================
echo Файл создан: dist/SpeechToText_Assistant.exe
echo.
pause
