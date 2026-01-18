import customtkinter as ctk
import pyaudio
import wave
import threading
import os
import time
import queue
import numpy as np
import pyperclip
import pyautogui
from faster_whisper import WhisperModel

# --- Конфигурация ---
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
TEMP_FILENAME = "temp_audio.wav"
MODEL_SIZE = "small"

class AudioRecorder:
    def __init__(self):
        self.p = pyaudio.PyAudio()
        self.stream = None
        self.frames = []
        self.is_recording = False
        self.current_volume = 0.0

    def start(self):
        self.frames = []
        self.is_recording = True
        try:
            self.stream = self.p.open(format=FORMAT,
                                      channels=CHANNELS,
                                      rate=RATE,
                                      input=True,
                                      frames_per_buffer=CHUNK)
            self.record_thread = threading.Thread(target=self._record_loop)
            self.record_thread.start()
        except Exception as e:
            print(f"Ошибка микрофона: {e}")
            self.is_recording = False

    def _record_loop(self):
        while self.is_recording:
            try:
                data = self.stream.read(CHUNK, exception_on_overflow=False)
                self.frames.append(data)
                
                # Расчет громкости для визуализатора
                audio_data = np.frombuffer(data, dtype=np.int16)
                volume = np.abs(audio_data).mean()
                # Чувствительность: 1500.0 (тишина не будет дергать полоски)
                self.current_volume = min(volume / 1500.0, 1.0) 
            except Exception as e:
                print(f"Ошибка цикла записи: {e}")
                break

    def stop(self):
        self.is_recording = False
        if hasattr(self, 'record_thread') and self.record_thread.is_alive():
            self.record_thread.join()
        
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None

    def save(self, filename):
        if not self.frames:
            return False
        try:
            wf = wave.open(filename, 'wb')
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(self.p.get_sample_size(FORMAT))
            wf.setframerate(RATE)
            wf.writeframes(b''.join(self.frames))
            wf.close()
            return True
        except Exception as e:
            print(f"Ошибка сохранения файла: {e}")
            return False

class Transcriber:
    def __init__(self, model_size="base"):
        self.model_size = model_size
        self.model = None
        self.is_loading = False
        self.load_error = None

    def load_model(self):
        if self.model is None:
            self.is_loading = True
            try:
                print("Загрузка модели Whisper...")
                self.model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
                print("Модель загружена успешно.")
            except Exception as e:
                self.load_error = str(e)
                print(f"Ошибка при загрузке модели: {e}")
            self.is_loading = False

    def transcribe(self, audio_file):
        if self.load_error:
            return f"[Ошибка загрузки модели: {self.load_error}]"
        
        if not self.model:
            self.load_model()
            if self.load_error:
                 return f"[Ошибка загрузки модели: {self.load_error}]"
        
        try:
            # prompt помогает модели понимать, что English words — это нормально и их не надо писать кириллицей.
            prompt = "Это текст на русском языке, но в нем часто встречаются английские слова, такие как Windows, Linux, Python, Google, Desktop, Speech to Text."
            segments, info = self.model.transcribe(audio_file, beam_size=5, initial_prompt=prompt)
            text = ""
            for segment in segments:
                text += segment.text + " "
            return text.strip()
        except Exception as e:
            return f"[Ошибка распознавания: {str(e)}]"

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Speech to Text (Assistant Mode)")
        self.geometry("500x650")
        self.resizable(False, False)

        # Логика
        self.recorder = AudioRecorder()
        self.transcriber = Transcriber(MODEL_SIZE)
        self.result_queue = queue.Queue()

        # Интерфейс
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # 1. Визуализатор
        self.visualizer_frame = ctk.CTkFrame(self, height=100, corner_radius=10)
        self.visualizer_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        self.visualizer_canvas = ctk.CTkCanvas(self.visualizer_frame, height=100, bg="#2b2b2b", highlightthickness=0)
        self.visualizer_canvas.pack(fill="both", expand=True, padx=5, pady=5)

        # 2. Текстовое поле
        self.textbox = ctk.CTkTextbox(self, font=("Roboto", 16), wrap="word")
        self.textbox.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        self.textbox.insert("0.0", "Нажмите на микрофон, чтобы начать запись.\n")

        # 3. Кнопки управления (Верхний ряд: Копировать, Очистить)
        self.controls_frame_top = ctk.CTkFrame(self, fg_color="transparent")
        self.controls_frame_top.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.controls_frame_top.grid_columnconfigure((0, 1), weight=1)
        
        self.btn_copy = ctk.CTkButton(self.controls_frame_top, text="Копировать", command=self.copy_text, fg_color="#3B8ED0")
        self.btn_copy.grid(row=0, column=0, padx=5, sticky="ew")

        self.btn_clear = ctk.CTkButton(self.controls_frame_top, text="Очистить", command=self.clear_text, fg_color="#555555")
        self.btn_clear.grid(row=0, column=1, padx=5, sticky="ew")

        # 4. Основные кнопки (Микрофон и Отправить)
        self.controls_frame_main = ctk.CTkFrame(self, fg_color="transparent")
        self.controls_frame_main.grid(row=3, column=0, padx=20, pady=(0, 20), sticky="ew")
        self.controls_frame_main.grid_columnconfigure((0, 1, 2), weight=1)

        # Кнопка Отправить (Слева)
        self.btn_send = ctk.CTkButton(self.controls_frame_main, text="Вставить\n(3 сек)", 
                                      command=self.send_to_terminal, 
                                      fg_color="#D35400", hover_color="#A04000",
                                      height=60, font=("Arial", 14, "bold"))
        self.btn_send.grid(row=0, column=0, padx=5, sticky="ew")

        # Кнопка Микрофон (По центру)
        self.btn_record = ctk.CTkButton(self.controls_frame_main, text="🎤", width=80, height=80, 
                                        corner_radius=40, font=("Arial", 30),
                                        fg_color="#E04F5F", hover_color="#C03F4F",
                                        command=self.toggle_recording)
        self.btn_record.grid(row=0, column=1, padx=15)
        
        # Заглушка справа
        self.placeholder = ctk.CTkLabel(self.controls_frame_main, text="")
        self.placeholder.grid(row=0, column=2, padx=5, sticky="ew")

        # Статус
        self.lbl_status = ctk.CTkLabel(self, text="Готов", text_color="gray")
        self.lbl_status.grid(row=4, column=0, pady=(0, 10))

        # Загрузка модели в фоне
        threading.Thread(target=self.transcriber.load_model, daemon=True).start()

    def toggle_recording(self):
        if not self.recorder.is_recording:
            self.start_recording()
        else:
            self.stop_recording()

    def start_recording(self):
        self.btn_record.configure(fg_color="#4CAF50", hover_color="#45a049", text="⬛")
        self.lbl_status.configure(text="Слушаю...", text_color="#4CAF50")
        self.recorder.start()
        self.animate_visualizer()

    def stop_recording(self):
        self.btn_record.configure(state="disabled")
        self.recorder.stop()
        
        saved = self.recorder.save(TEMP_FILENAME)
        if not saved:
            self.lbl_status.configure(text="Ошибка сохранения аудио!", text_color="red")
            self.btn_record.configure(state="normal", fg_color="#E04F5F", text="🎤")
            return

        self.lbl_status.configure(text="Обработка... (Пожалуйста, подождите)", text_color="#E04F5F")
        self.btn_record.configure(fg_color="#E04F5F", hover_color="#C03F4F", text="🎤")
        
        threading.Thread(target=self.run_transcription).start()

    def run_transcription(self):
        try:
            start_time = time.time()
            text = self.transcriber.transcribe(TEMP_FILENAME)
            duration = time.time() - start_time
            self.result_queue.put({"status": "success", "text": text, "time": duration})
        except Exception as e:
            self.result_queue.put({"status": "error", "message": str(e)})

        self.after(100, self.check_queue)

    def check_queue(self):
        try:
            result = self.result_queue.get_nowait()
            if result["status"] == "success":
                content = self.textbox.get("0.0", "end").strip()
                if content:
                    self.textbox.insert("end", "\n" + result["text"])
                else:
                    self.textbox.insert("end", result["text"])
                
                self.textbox.see("end")
                self.lbl_status.configure(text=f"Готово ({result['time']:.1f}с)", text_color="gray")
            else:
                self.textbox.insert("end", f"\n[Ошибка: {result['message']}]\n")
                self.lbl_status.configure(text="Ошибка", text_color="red")
            
            self.btn_record.configure(state="normal")
            
            if os.path.exists(TEMP_FILENAME):
                try: os.remove(TEMP_FILENAME)
                except: pass

        except queue.Empty:
            self.after(100, self.check_queue)

    def send_to_terminal(self):
        text = self.textbox.get("0.0", "end").strip()
        if not text:
            self.lbl_status.configure(text="Нет текста для отправки!", text_color="yellow")
            return

        pyperclip.copy(text)
        threading.Thread(target=self._countdown_and_paste).start()

    def _countdown_and_paste(self):
        original_text = self.btn_send.cget("text")
        
        for i in range(3, 0, -1):
            self.btn_send.configure(text=f"Жми в окно!\n{i}...", fg_color="red")
            time.sleep(1)
        
        self.btn_send.configure(text="Вставляю...", fg_color="green")
        
        try:
            # Возвращаем Ctrl+V, так как пользователь подтвердил, что это работает вручную.
            # ВАЖНО: Если целевое окно (PowerShell) запущено от Админа, 
            # то и эту программу НУЖНО запускать от имени Администратора!
            pyautogui.hotkey('ctrl', 'v')
            
            time.sleep(0.5)
            
            pyautogui.press('enter')
            self.lbl_status.configure(text="Отправлено (Ctrl+V)!", text_color="#D35400")
        except Exception as e:
            self.lbl_status.configure(text=f"Ошибка отправки: {e}", text_color="red")
        
        time.sleep(1)
        self.btn_send.configure(text=original_text, fg_color="#D35400")

    def animate_visualizer(self):
        if self.recorder.is_recording:
            width = self.visualizer_canvas.winfo_width()
            height = self.visualizer_canvas.winfo_height()
            
            vol = self.recorder.current_volume
            vol = vol * 2.5
            
            if vol < 0.05:
                self.visualizer_canvas.delete("all")
                self.after(30, self.animate_visualizer)
                return

            if vol > 1.0: vol = 1.0

            self.visualizer_canvas.delete("all")
            center_y = height / 2
            num_bars = 30
            bar_width = width / num_bars
            
            for i in range(num_bars):
                bar_h = (vol * height * 0.8) * np.random.uniform(0.5, 1.0)
                dist_from_center = abs(i - num_bars/2) / (num_bars/2)
                bar_h *= (1.0 - dist_from_center * 0.5)

                x0 = i * bar_width
                y0 = center_y - bar_h / 2
                x1 = x0 + bar_width - 2
                y1 = center_y + bar_h / 2
                
                color = "#4CAF50" 
                self.visualizer_canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")

            self.after(30, self.animate_visualizer)
        else:
            self.visualizer_canvas.delete("all")

    def copy_text(self):
        text = self.textbox.get("0.0", "end")
        pyperclip.copy(text)
        self.lbl_status.configure(text="Скопировано!", text_color="#3B8ED0")

    def clear_text(self):
        self.textbox.delete("0.0", "end")
        self.lbl_status.configure(text="Готово")

if __name__ == "__main__":
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
    app = App()
    app.mainloop()