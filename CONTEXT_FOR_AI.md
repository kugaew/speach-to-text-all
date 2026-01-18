# Контекст проекта: Speech-to-Text (Assistant Mode)

## Статус
Рабочий прототип v2.1.
Основная задача: Голосовой ввод команд для AI-агента в терминале.

## Критически важная информация
🛑 **Проблема:** Авто-вставка текста не работает в терминалах, запущенных с правами Admin.
✅ **Решение:** Приложение `SpeechToText_Assistant.exe` должно быть запущено **Run as Administrator**.
🔧 **Метод вставки:** Вернулись к `Ctrl+V`, так как `Shift+Insert` и `Right Click` работали нестабильно в специфических оболочках.

## Функционал приложения
1. **Запись:** Кнопка Start/Stop.
2. **Транскрибация:** Локальная (Whisper Small CPU INT8).
3. **Логика текста:**
   - Смешанный язык (RU+EN) через `initial_prompt`.
   - Добавление новой строки (\n).
4. **Ассистент:** Кнопка "Вставить" -> Таймер 3 сек -> `Ctrl+V` -> `Enter`.

## Файлы
- `speech_to_text_app.py`: Код.
- `build_exe.bat`: Сборщик.

## Зависимости
`pip install customtkinter pyaudio faster-whisper pyperclip numpy pyinstaller pyautogui`