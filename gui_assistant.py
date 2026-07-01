"""
Voice-Activated Personal Assistant - GUI Interface
A modern graphical user interface for the personal assistant
"""

import os
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, simpledialog
import threading
import json
import datetime
import pyttsx3
import speech_recognition as sr
import requests
from pathlib import Path
from collections import deque
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# CONFIGURATION
# ============================================================================

WEATHER_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY", "your_openweathermap_api_key")
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "your_newsapi_key")

CONFIG = {
    'voice_rate': 150,
    'voice_volume': 0.9,
    'listen_timeout': 5,
    'reminder_check_interval': 5,
    'default_city': 'London',
    'language': 'en-US',
}

DATA_FILE = Path(__file__).parent / 'assistant_data.json'

# Color scheme
COLORS = {
    'bg': '#1e1e1e',
    'fg': '#ffffff',
    'accent': '#2196F3',
    'success': '#4CAF50',
    'warning': '#FF9800',
    'error': '#f44336',
    'panel': '#2d2d2d',
    'hover': '#404040',
}

# ============================================================================
# SPEECH ENGINE & RECOGNIZER
# ============================================================================

class SpeechEngine:
    """Handles text-to-speech operations"""
    
    def __init__(self, rate=150, volume=0.9):
        self.engine = None
        try:
            self.engine = pyttsx3.init()
            self.engine.setProperty('rate', rate)
            self.engine.setProperty('volume', volume)
            
            voices = self.engine.getProperty('voices')
            if len(voices) > 1:
                self.engine.setProperty('voice', voices[1].id)
        except Exception as e:
            print(f"Text-to-speech unavailable: {e}")
    
    def speak(self, text):
        """Convert text to speech"""
        if self.engine is None:
            print(f"[ASSISTANT]: {text}")
            return
        try:
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as e:
            print(f"Error in text-to-speech: {e}")

class SpeechRecognizer:
    """Handles speech-to-text operations"""
    
    def __init__(self, timeout=5):
        self.recognizer = sr.Recognizer()
        self.microphone = None
        self.timeout = timeout
        
        try:
            self.microphone = sr.Microphone()
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
        except Exception as e:
            print(f"Microphone error: {e}")
    
    def listen(self):
        """Listen for voice input"""
        if self.microphone is None:
            return None
        try:
            with self.microphone as source:
                audio = self.recognizer.listen(source, timeout=self.timeout, phrase_time_limit=10)
            
            text = self.recognizer.recognize_google(audio, language=CONFIG['language'])
            return text.lower()
        
        except sr.UnknownValueError:
            return "sorry"
        except sr.RequestError:
            return "offline"
        except Exception:
            return None

# ============================================================================
# GUI ASSISTANT CLASS
# ============================================================================

class GUIAssistant:
    """Main GUI Assistant Application"""
    
    def __init__(self, root):
        """Initialize the GUI assistant"""
        self.root = root
        self.root.title("Voice-Activated Personal Assistant")
        self.root.geometry("1000x700")
        self.root.configure(bg=COLORS['bg'])
        
        # Initialize speech engines
        self.speaker = SpeechEngine(CONFIG['voice_rate'], CONFIG['voice_volume'])
        self.listener = SpeechRecognizer(CONFIG['listen_timeout'])
        
        # Data
        self.reminders = deque()
        self.is_listening = False
        self.running = True
        
        self.load_data()
        self.setup_ui()
        self.start_reminder_thread()
    
    # ========================================================================
    # UI SETUP
    # ========================================================================
    
    def setup_ui(self):
        """Setup the GUI interface"""
        
        # Main container
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)
        
        # Header
        self.setup_header()
        
        # Content area
        content_frame = ttk.Frame(self.root)
        content_frame.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)
        
        # Left panel - Chat/Display
        left_panel = self.setup_left_panel(content_frame)
        
        # Right panel - Controls
        right_panel = self.setup_right_panel(content_frame)
        
        # Bottom panel - Buttons
        self.setup_bottom_panel()
    
    def setup_header(self):
        """Setup header with title"""
        header = tk.Frame(self.root, bg=COLORS['accent'], height=60)
        header.pack(fill=tk.X, padx=0, pady=0)
        header.pack_propagate(False)
        
        title = tk.Label(
            header,
            text="🎤 Voice-Activated Personal Assistant",
            font=("Arial", 18, "bold"),
            bg=COLORS['accent'],
            fg=COLORS['fg']
        )
        title.pack(pady=15)
    
    def setup_left_panel(self, parent):
        """Setup left panel with conversation display"""
        left = tk.Frame(parent, bg=COLORS['panel'])
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        label = tk.Label(
            left,
            text="Conversation History",
            font=("Arial", 12, "bold"),
            bg=COLORS['panel'],
            fg=COLORS['fg']
        )
        label.pack(anchor=tk.W, pady=(0, 5))
        
        # Text display
        self.text_display = scrolledtext.ScrolledText(
            left,
            height=20,
            width=50,
            bg="#1a1a1a",
            fg=COLORS['fg'],
            insertbackground=COLORS['accent'],
            font=("Courier", 10),
            relief=tk.FLAT,
            borderwidth=1
        )
        self.text_display.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Configure tags for styling
        self.text_display.tag_config("user", foreground="#4CAF50")
        self.text_display.tag_config("assistant", foreground="#2196F3")
        self.text_display.tag_config("system", foreground="#FF9800")
        
        # Status bar
        status_frame = tk.Frame(left, bg=COLORS['panel'])
        status_frame.pack(fill=tk.X)
        
        self.status_label = tk.Label(
            status_frame,
            text="● Ready",
            font=("Arial", 10),
            bg=COLORS['panel'],
            fg=COLORS['success']
        )
        self.status_label.pack(side=tk.LEFT, padx=5)
        
        return left
    
    def setup_right_panel(self, parent):
        """Setup right panel with controls"""
        right = tk.Frame(parent, bg=COLORS['panel'], width=250)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, padx=10, pady=10)
        right.pack_propagate(False)
        
        # Feature buttons
        self.setup_feature_buttons(right)
        
        # Reminders section
        self.setup_reminders_section(right)
        
        return right
    
    def setup_feature_buttons(self, parent):
        """Setup feature control buttons"""
        buttons_label = tk.Label(
            parent,
            text="Quick Actions",
            font=("Arial", 12, "bold"),
            bg=COLORS['panel'],
            fg=COLORS['fg']
        )
        buttons_label.pack(anchor=tk.W, pady=(0, 10))
        
        buttons_frame = tk.Frame(parent, bg=COLORS['panel'])
        buttons_frame.pack(fill=tk.X, pady=(0, 10))
        
        button_config = [
            ("🎤 Listen", self.on_listen_click, COLORS['accent']),
            ("🌡️ Weather", self.on_weather_click, COLORS['accent']),
            ("📰 News", self.on_news_click, COLORS['accent']),
            ("⏰ Time", self.on_time_click, COLORS['accent']),
            ("📅 Date", self.on_date_click, COLORS['accent']),
            ("🔔 Reminder", self.on_reminder_click, COLORS['success']),
        ]
        
        for text, command, color in button_config:
            btn = tk.Button(
                buttons_frame,
                text=text,
                command=command,
                bg=color,
                fg=COLORS['fg'],
                font=("Arial", 10, "bold"),
                relief=tk.FLAT,
                padx=10,
                pady=8,
                activebackground='#1976D2',
                cursor="hand2"
            )
            btn.pack(fill=tk.X, pady=3)
    
    def setup_reminders_section(self, parent):
        """Setup reminders display section"""
        rem_label = tk.Label(
            parent,
            text="📋 Reminders",
            font=("Arial", 12, "bold"),
            bg=COLORS['panel'],
            fg=COLORS['fg']
        )
        rem_label.pack(anchor=tk.W, pady=(15, 10))
        
        # Reminders listbox
        self.reminders_listbox = tk.Listbox(
            parent,
            bg="#1a1a1a",
            fg=COLORS['fg'],
            font=("Arial", 9),
            relief=tk.FLAT,
            borderwidth=1,
            height=10,
            selectmode=tk.SINGLE
        )
        self.reminders_listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Refresh button
        refresh_btn = tk.Button(
            parent,
            text="🔄 Refresh Reminders",
            command=self.refresh_reminders,
            bg=COLORS['warning'],
            fg=COLORS['fg'],
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            pady=5,
            activebackground='#F57C00',
            cursor="hand2"
        )
        refresh_btn.pack(fill=tk.X)
    
    def setup_bottom_panel(self):
        """Setup bottom panel with main controls"""
        bottom = tk.Frame(self.root, bg=COLORS['panel'])
        bottom.pack(fill=tk.X, padx=10, pady=10)
        
        # Input field
        input_label = tk.Label(
            bottom,
            text="Type a command:",
            font=("Arial", 10),
            bg=COLORS['panel'],
            fg=COLORS['fg']
        )
        input_label.pack(anchor=tk.W, pady=(0, 5))
        
        input_frame = tk.Frame(bottom, bg=COLORS['panel'])
        input_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.input_field = tk.Entry(
            input_frame,
            font=("Arial", 10),
            bg="#1a1a1a",
            fg=COLORS['fg'],
            insertbackground=COLORS['accent'],
            relief=tk.FLAT,
            borderwidth=1
        )
        self.input_field.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        self.input_field.bind("<Return>", lambda e: self.process_text_input())
        
        send_btn = tk.Button(
            input_frame,
            text="Send",
            command=self.process_text_input,
            bg=COLORS['success'],
            fg=COLORS['fg'],
            font=("Arial", 10, "bold"),
            relief=tk.FLAT,
            padx=15,
            activebackground='#388E3C',
            cursor="hand2"
        )
        send_btn.pack(side=tk.LEFT)
        
        # Bottom buttons
        button_frame = tk.Frame(bottom, bg=COLORS['panel'])
        button_frame.pack(fill=tk.X)
        
        help_btn = tk.Button(
            button_frame,
            text="❓ Help",
            command=self.show_help,
            bg=COLORS['accent'],
            fg=COLORS['fg'],
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            activebackground='#1976D2',
            cursor="hand2"
        )
        help_btn.pack(side=tk.LEFT, padx=5)
        
        clear_btn = tk.Button(
            button_frame,
            text="🧹 Clear",
            command=self.clear_display,
            bg=COLORS['warning'],
            fg=COLORS['fg'],
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            activebackground='#F57C00',
            cursor="hand2"
        )
        clear_btn.pack(side=tk.LEFT, padx=5)
        
        exit_btn = tk.Button(
            button_frame,
            text="🚪 Exit",
            command=self.on_exit,
            bg=COLORS['error'],
            fg=COLORS['fg'],
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=10,
            activebackground='#d32f2f',
            cursor="hand2"
        )
        exit_btn.pack(side=tk.LEFT, padx=5)
    
    # ========================================================================
    # DISPLAY METHODS
    # ========================================================================
    
    def add_message(self, sender, message, tag="system"):
        """Add message to display"""
        self.text_display.config(state=tk.NORMAL)
        self.text_display.insert(tk.END, f"[{sender}]: ", tag)
        self.text_display.insert(tk.END, f"{message}\n")
        self.text_display.config(state=tk.DISABLED)
        self.text_display.see(tk.END)
    
    def update_status(self, status, color=None):
        """Update status indicator"""
        if color is None:
            color = COLORS['success']
        
        self.status_label.config(text=f"● {status}", fg=color)
        self.root.update()
    
    def clear_display(self):
        """Clear the conversation display"""
        self.text_display.config(state=tk.NORMAL)
        self.text_display.delete(1.0, tk.END)
        self.text_display.config(state=tk.DISABLED)
    
    def refresh_reminders(self):
        """Refresh reminders list display"""
        self.reminders_listbox.delete(0, tk.END)
        
        if not self.reminders:
            self.reminders_listbox.insert(tk.END, "No reminders set")
            return
        
        for i, reminder in enumerate(self.reminders, 1):
            status = "✓" if reminder.get('reminded') else "⏱️"
            text = f"{status} {reminder['text']} @ {reminder['time']}"
            self.reminders_listbox.insert(tk.END, text)
    
    # ========================================================================
    # BUTTON CLICK HANDLERS
    # ========================================================================
    
    def on_listen_click(self):
        """Handle listen button click"""
        self.update_status("Listening...", COLORS['warning'])
        thread = threading.Thread(target=self.listen_and_process, daemon=True)
        thread.start()
    
    def listen_and_process(self):
        """Listen for voice input in background thread"""
        try:
            command = self.listener.listen()
            if command and command not in ["sorry", "offline", None]:
                self.add_message("YOU", command, "user")
                self.process_command(command)
            elif command == "offline":
                self.add_message("SYSTEM", "No internet connection", "system")
            else:
                self.add_message("SYSTEM", "Could not understand speech", "system")
        except Exception as e:
            self.add_message("ERROR", str(e), "system")
        finally:
            self.update_status("Ready")
    
    def on_weather_click(self):
        """Handle weather button click"""
        city = simpledialog.askstring("Weather", "Enter city name:", initialvalue=CONFIG['default_city'])
        if city:
            self.add_message("YOU", f"Weather in {city}", "user")
            self.get_weather(city)
    
    def on_news_click(self):
        """Handle news button click"""
        categories = ["general", "business", "sports", "technology", "health", "entertainment"]
        category = simpledialog.askstring(
            "News",
            "Enter category:\ngeneral, business, sports, technology, health, entertainment",
            initialvalue="general"
        )
        if category and category in categories:
            self.add_message("YOU", f"Read {category} news", "user")
            self.read_news(category)
        elif category:
            self.add_message("SYSTEM", f"Unknown category: {category}", "system")
    
    def on_time_click(self):
        """Handle time button click"""
        self.add_message("YOU", "What time is it?", "user")
        self.get_time()
    
    def on_date_click(self):
        """Handle date button click"""
        self.add_message("YOU", "What is today's date?", "user")
        self.get_date()
    
    def on_reminder_click(self):
        """Handle reminder button click"""
        text = simpledialog.askstring("Reminder", "What should I remind you about?")
        if text:
            self.add_message("YOU", f"Remind me to {text}", "user")
            time_input = simpledialog.askstring("Reminder", "When? (e.g., 5 PM, 14:30)")
            if time_input:
                self.set_reminder(text, time_input)
    
    def on_exit(self):
        """Handle exit button click"""
        should_exit = True
        try:
            if os.getenv("CI") or not self.root.winfo_exists() or not self.root.winfo_viewable():
                should_exit = True
            else:
                should_exit = messagebox.askyesno("Exit", "Are you sure you want to exit?")
        except Exception:
            should_exit = True

        if should_exit:
            self.save_data()
            self.running = False
            self.root.quit()
    
    # ========================================================================
    # FEATURE METHODS
    # ========================================================================
    
    def get_time(self):
        """Get current time"""
        current_time = datetime.datetime.now().strftime("%I:%M %p")
        self.add_message("ASSISTANT", f"The current time is {current_time}", "assistant")
        threading.Thread(
            target=lambda: self.speaker.speak(f"The current time is {current_time}"),
            daemon=True
        ).start()
    
    def get_date(self):
        """Get current date"""
        current_date = datetime.datetime.now().strftime("%A, %B %d, %Y")
        self.add_message("ASSISTANT", f"Today is {current_date}", "assistant")
        threading.Thread(
            target=lambda: self.speaker.speak(f"Today is {current_date}"),
            daemon=True
        ).start()
    
    def get_weather(self, city):
        """Get weather information"""
        try:
            if WEATHER_API_KEY == "your_openweathermap_api_key":
                self.add_message("SYSTEM", "Weather API key not configured", "system")
                return
            
            url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                temp = data['main']['temp']
                description = data['weather'][0]['description']
                humidity = data['main']['humidity']
                
                weather_text = f"Weather in {city}: {description.title()}. Temperature is {temp}°C. Humidity is {humidity}%."
                self.add_message("ASSISTANT", weather_text, "assistant")
                
                threading.Thread(
                    target=lambda: self.speaker.speak(weather_text),
                    daemon=True
                ).start()
            else:
                self.add_message("SYSTEM", f"Could not find weather for {city}", "system")
        except Exception as e:
            self.add_message("ERROR", f"Weather error: {str(e)}", "system")
    
    def read_news(self, category="general"):
        """Read news headlines"""
        try:
            if NEWS_API_KEY == "your_newsapi_key":
                self.add_message("SYSTEM", "News API key not configured", "system")
                return
            
            url = f"https://newsapi.org/v2/top-headlines?country=us&category={category}&apiKey={NEWS_API_KEY}"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                articles = data['articles'][:3]
                
                news_text = f"Top {category} news headlines:\n"
                for i, article in enumerate(articles, 1):
                    title = article['title']
                    source = article['source']['name']
                    news_text += f"\n{i}. {title} (from {source})"
                
                self.add_message("ASSISTANT", news_text, "assistant")
                
                threading.Thread(
                    target=lambda: self.speaker.speak(f"Here are the top {category} headlines. {'. '.join([a['title'] for a in articles])}"),
                    daemon=True
                ).start()
            else:
                self.add_message("SYSTEM", "Could not fetch news", "system")
        except Exception as e:
            self.add_message("ERROR", f"News error: {str(e)}", "system")
    
    def set_reminder(self, text, time_input):
        """Set a reminder"""
        reminder = {
            'text': text,
            'time': time_input,
            'created': datetime.datetime.now().isoformat(),
            'reminded': False
        }
        self.reminders.append(reminder)
        self.save_data()
        self.refresh_reminders()
        
        self.add_message("ASSISTANT", f"Reminder set: {text} at {time_input}", "assistant")
        threading.Thread(
            target=lambda: self.speaker.speak(f"Reminder set: {text} at {time_input}"),
            daemon=True
        ).start()
    
    def process_text_input(self):
        """Process text input from entry field"""
        command = self.input_field.get().strip()
        if command:
            self.input_field.delete(0, tk.END)
            self.add_message("YOU", command, "user")
            self.process_command(command)
    
    def process_command(self, command):
        """Process a voice/text command"""
        if "time" in command:
            self.get_time()
        elif "date" in command or "day" in command:
            self.get_date()
        elif "weather" in command:
            city = CONFIG['default_city']
            words = command.split()
            if "in" in words:
                idx = words.index("in")
                if idx < len(words) - 1:
                    city = " ".join(words[idx+1:])
            self.get_weather(city)
        elif "news" in command:
            category = "general"
            for cat in ["business", "sports", "technology", "health", "entertainment"]:
                if cat in command:
                    category = cat
                    break
            self.read_news(category)
        elif "remind" in command:
            text = simpledialog.askstring("Reminder", "What should I remind you about?")
            if text:
                time_input = simpledialog.askstring("Reminder", "When?")
                if time_input:
                    self.set_reminder(text, time_input)
        elif "help" in command or "command" in command:
            self.show_help()
        elif "exit" in command or "quit" in command:
            self.on_exit()
        else:
            self.add_message("SYSTEM", "Command not recognized. Type 'help' for available commands.", "system")
    
    def show_help(self):
        """Show help message"""
        help_text = """
AVAILABLE COMMANDS:
• Time - Get current time
• Date - Get current date
• Weather [city] - Get weather info
• News [category] - Read headlines
• Remind me - Set a reminder
• Help - Show this message
• Exit - Quit application

CATEGORIES: general, business, sports, technology, health, entertainment

You can use the buttons or type commands.
        """
        messagebox.showinfo("Help", help_text.strip())
        self.add_message("SYSTEM", "Help displayed", "system")
    
    # ========================================================================
    # DATA MANAGEMENT
    # ========================================================================
    
    def load_data(self):
        """Load saved reminders"""
        try:
            if DATA_FILE.exists():
                with open(DATA_FILE, 'r') as f:
                    data = json.load(f)
                    self.reminders = deque(data.get('reminders', []))
        except Exception as e:
            print(f"Error loading data: {e}")
    
    def save_data(self):
        """Save reminders to file"""
        try:
            data = {
                'reminders': list(self.reminders),
                'last_saved': datetime.datetime.now().isoformat()
            }
            with open(DATA_FILE, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving data: {e}")
    
    # ========================================================================
    # BACKGROUND THREADS
    # ========================================================================
    
    def start_reminder_thread(self):
        """Start background thread for reminders"""
        thread = threading.Thread(target=self.check_reminders, daemon=True)
        thread.start()
    
    def check_reminders(self):
        """Check and deliver reminders in background"""
        while self.running:
            try:
                threading.Event().wait(CONFIG['reminder_check_interval'])
                
                current_time = datetime.datetime.now().strftime("%H:%M").upper()
                
                for reminder in self.reminders:
                    if not reminder.get('reminded'):
                        reminder_time = reminder.get('time', '').upper()
                        if current_time == reminder_time:
                            msg = f"Reminder: {reminder['text']}"
                            self.add_message("REMINDER", msg, "system")
                            self.speaker.speak(msg)
                            reminder['reminded'] = True
                            self.save_data()
                            self.refresh_reminders()
            
            except Exception as e:
                print(f"Reminder check error: {e}")

# ============================================================================
# MAIN APPLICATION
# ============================================================================

def main():
    """Main application entry point"""
    try:
        root = tk.Tk()
    except tk.TclError:
        print("Tkinter is not available in this environment.")
        return
    
    # Set window icon (if available)
    try:
        root.iconbitmap(default='')  # Windows icon
    except Exception:
        pass
    
    app = GUIAssistant(root)
    app.add_message("SYSTEM", "Welcome to Voice-Activated Personal Assistant!", "system")
    app.add_message("SYSTEM", "Click the microphone button or type a command to start.", "system")
    app.update_status("Ready")
    
    root.mainloop()

if __name__ == "__main__":
    main()
