"""
Voice-Activated Personal Assistant
A complete personal assistant with speech recognition, text-to-speech, and multiple features
including reminders, weather updates, and news reading.
"""

import os
import json
import datetime
import threading
import time
import requests
import pyttsx3
import speech_recognition as sr
from pathlib import Path
from collections import deque
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# CONFIGURATION
# ============================================================================

# API Keys - set these in your environment or provide a .env file
WEATHER_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY", "your_openweathermap_api_key")
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "your_newsapi_key")

# Application configuration
CONFIG = {
    'voice_rate': 150,  # Speech rate (words per minute)
    'voice_volume': 0.9,  # Voice volume (0.0 to 1.0)
    'listen_timeout': 5,  # Seconds to listen for voice input
    'reminder_check_interval': 5,  # Seconds between reminder checks
    'default_city': 'London',  # Default city for weather
    'language': 'en-US',  # Speech recognition language
}

# Data storage file
DATA_FILE = Path(__file__).parent / 'assistant_data.json'

print("=" * 80)
print("VOICE-ACTIVATED PERSONAL ASSISTANT")
print("=" * 80)

# ============================================================================
# SPEECH ENGINE INITIALIZATION
# ============================================================================

class SpeechEngine:
    """Handles all text-to-speech operations"""
    
    def __init__(self, rate=150, volume=0.9):
        """Initialize the text-to-speech engine"""
        self.engine = None
        try:
            self.engine = pyttsx3.init()
            self.engine.setProperty('rate', rate)
            self.engine.setProperty('volume', volume)
            
            # Get available voices and set to female voice if available
            voices = self.engine.getProperty('voices')
            if len(voices) > 1:
                self.engine.setProperty('voice', voices[1].id)  # Usually female voice
        except Exception as e:
            print(f"Text-to-speech unavailable: {e}")
    
    def speak(self, text):
        """Convert text to speech"""
        print(f"[ASSISTANT]: {text}")
        if self.engine is None:
            return
        try:
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as e:
            print(f"Error in text-to-speech: {e}")

class SpeechRecognizer:
    """Handles all speech-to-text operations"""
    
    def __init__(self, timeout=5):
        """Initialize the speech recognizer"""
        self.recognizer = sr.Recognizer()
        self.microphone = None
        self.timeout = timeout
        
        try:
            self.microphone = sr.Microphone()
            with self.microphone as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
        except Exception as e:
            print(f"Microphone unavailable: {e}")
    
    def listen(self):
        """Listen for voice input and return recognized text"""
        if self.microphone is None:
            return None
        try:
            with self.microphone as source:
                print("[LISTENING...] Please speak now...")
                audio = self.recognizer.listen(source, timeout=self.timeout, phrase_time_limit=10)
            
            # Try Google Speech Recognition
            text = self.recognizer.recognize_google(audio, language=CONFIG['language'])
            print(f"[YOU]: {text}")
            return text.lower()
        
        except sr.UnknownValueError:
            return "sorry"
        except sr.RequestError:
            return "offline"
        except Exception as e:
            return None

# ============================================================================
# PERSONAL ASSISTANT CLASS
# ============================================================================

class PersonalAssistant:
    """Main Personal Assistant class with all features"""
    
    def __init__(self):
        """Initialize the assistant"""
        self.speaker = SpeechEngine(CONFIG['voice_rate'], CONFIG['voice_volume'])
        self.listener = SpeechRecognizer(CONFIG['listen_timeout'])
        self.reminders = deque()
        self.running = True
        self.reminder_thread = None
        self.load_data()
        
        print("\n[✓] Assistant initialized successfully!")
        print("[✓] Available commands: hello, remind me, weather, news, time, date, reminder list, exit\n")
    
    # ========================================================================
    # CORE FUNCTIONALITY
    # ========================================================================
    
    def speak_and_listen(self, prompt):
        """Speak a prompt and listen for response"""
        self.speaker.speak(prompt)
        return self.listener.listen()
    
    def load_data(self):
        """Load saved data from file"""
        try:
            if DATA_FILE.exists():
                with open(DATA_FILE, 'r') as f:
                    data = json.load(f)
                    self.reminders = deque(data.get('reminders', []))
                    print(f"[✓] Loaded {len(self.reminders)} reminders")
        except Exception as e:
            print(f"[!] Error loading data: {e}")
    
    def save_data(self):
        """Save data to file"""
        try:
            data = {
                'reminders': list(self.reminders),
                'last_saved': datetime.datetime.now().isoformat()
            }
            with open(DATA_FILE, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[!] Error saving data: {e}")
    
    # ========================================================================
    # REMINDER FUNCTIONALITY
    # ========================================================================
    
    def set_reminder(self, text):
        """Set a reminder"""
        self.speaker.speak("When should I remind you? Please say the time in hours and minutes, for example, 3 PM or 14 30")
        time_input = self.speak_and_listen("")
        
        if time_input and time_input not in ["sorry", "offline", None]:
            reminder = {
                'text': text,
                'time': time_input,
                'created': datetime.datetime.now().isoformat(),
                'reminded': False
            }
            self.reminders.append(reminder)
            self.save_data()
            
            self.speaker.speak(f"Reminder set: {text} at {time_input}")
            return True
        else:
            self.speaker.speak("Could not set reminder. Please try again.")
            return False
    
    def check_reminders(self):
        """Background task to check and deliver reminders"""
        while self.running:
            time.sleep(CONFIG['reminder_check_interval'])
            current_time = datetime.datetime.now().strftime("%H:%M").upper()
            
            for reminder in self.reminders:
                if not reminder['reminded']:
                    reminder_time = reminder['time'].upper()
                    # Simple time comparison
                    if current_time == reminder_time:
                        self.speaker.speak(f"Reminder: {reminder['text']}")
                        reminder['reminded'] = True
                        self.save_data()
    
    def list_reminders(self):
        """List all active reminders"""
        if not self.reminders:
            self.speaker.speak("You have no reminders set.")
            return
        
        response = f"You have {len(self.reminders)} reminder"
        response += "s" if len(self.reminders) != 1 else ""
        response += ": "
        
        for i, reminder in enumerate(self.reminders, 1):
            response += f"{i}. {reminder['text']} at {reminder['time']}. "
        
        self.speaker.speak(response)
    
    # ========================================================================
    # WEATHER FUNCTIONALITY
    # ========================================================================
    
    def get_weather(self, city=None):
        """Get weather information for a city"""
        if not city:
            self.speaker.speak(f"Getting weather for {CONFIG['default_city']}")
            city = CONFIG['default_city']
        
        try:
            if WEATHER_API_KEY == "your_openweathermap_api_key":
                self.speaker.speak("Weather API key not configured. Please set your OpenWeatherMap API key.")
                return
            
            url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                temp = data['main']['temp']
                description = data['weather'][0]['description']
                humidity = data['main']['humidity']
                wind_speed = data['wind']['speed']
                
                weather_text = f"Weather in {city}: {description}. "
                weather_text += f"Temperature is {temp} degrees Celsius. "
                weather_text += f"Humidity is {humidity} percent. "
                weather_text += f"Wind speed is {wind_speed} meters per second."
                
                self.speaker.speak(weather_text)
            else:
                self.speaker.speak(f"Could not find weather for {city}. Please check the city name.")
        
        except Exception as e:
            self.speaker.speak(f"Error getting weather: {str(e)}")
    
    # ========================================================================
    # NEWS FUNCTIONALITY
    # ========================================================================
    
    def read_news(self, category="general"):
        """Read news headlines"""
        try:
            if NEWS_API_KEY == "your_newsapi_key":
                self.speaker.speak("News API key not configured. Please set your NewsAPI key.")
                return
            
            url = f"https://newsapi.org/v2/top-headlines?country=us&category={category}&apiKey={NEWS_API_KEY}"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                articles = data['articles'][:3]  # Get top 3 articles
                
                news_text = f"Here are the top {category} news headlines: "
                
                for i, article in enumerate(articles, 1):
                    title = article['title']
                    source = article['source']['name']
                    news_text += f"Article {i}: {title} from {source}. "
                
                self.speaker.speak(news_text)
            else:
                self.speaker.speak("Could not fetch news. Please try again later.")
        
        except Exception as e:
            self.speaker.speak(f"Error reading news: {str(e)}")
    
    # ========================================================================
    # TIME & DATE FUNCTIONALITY
    # ========================================================================
    
    def get_time(self):
        """Get current time"""
        current_time = datetime.datetime.now().strftime("%I:%M %p")
        self.speaker.speak(f"The current time is {current_time}")
    
    def get_date(self):
        """Get current date"""
        current_date = datetime.datetime.now().strftime("%A, %B %d, %Y")
        self.speaker.speak(f"Today is {current_date}")
    
    # ========================================================================
    # GREETING & HELP
    # ========================================================================
    
    def greet(self):
        """Greet the user"""
        hour = datetime.datetime.now().hour
        
        if hour < 12:
            greeting = "Good morning! How can I assist you today?"
        elif hour < 18:
            greeting = "Good afternoon! How can I help you?"
        else:
            greeting = "Good evening! What can I do for you?"
        
        self.speaker.speak(greeting)
    
    def help(self):
        """Display help information"""
        help_text = """
        Available Commands:
        1. 'hello' - Greet the assistant
        2. 'remind me' - Set a new reminder
        3. 'weather' - Get weather information
        4. 'news' - Read top news headlines
        5. 'time' - Get current time
        6. 'date' - Get current date
        7. 'reminder list' - List all reminders
        8. 'help' - Show this help message
        9. 'exit' - Exit the assistant
        
        To use voice commands, speak clearly after hearing the listening prompt.
        """
        
        print(help_text)
        self.speaker.speak("Say hello, remind me, weather, news, time, date, reminder list, help, or exit.")
    
    # ========================================================================
    # COMMAND PROCESSING
    # ========================================================================
    
    def process_command(self, command):
        """Process voice commands"""
        if not command or command in ["sorry", "offline", None]:
            if command == "offline":
                self.speaker.speak("It seems I'm offline. Please check your internet connection.")
            return True
        
        # GREETING
        if "hello" in command or "hi" in command or "hey" in command:
            self.greet()
        
        # REMINDER COMMANDS
        elif "remind" in command:
            reminder_text = self.speak_and_listen("What should I remind you about?")
            if reminder_text and reminder_text not in ["sorry", "offline", None]:
                self.set_reminder(reminder_text)
        
        elif "list reminder" in command or "show reminder" in command:
            self.list_reminders()
        
        # WEATHER COMMAND
        elif "weather" in command:
            city_response = self.speak_and_listen("Which city would you like weather for?")
            if city_response and city_response not in ["sorry", "offline", None]:
                self.get_weather(city_response)
            else:
                self.get_weather()
        
        # NEWS COMMAND
        elif "news" in command:
            category_response = self.speak_and_listen("What news category? Try general, business, sports, technology, health, or entertainment.")
            if category_response and category_response not in ["sorry", "offline", None]:
                # Extract category from response
                categories = ["general", "business", "sports", "technology", "health", "entertainment"]
                for cat in categories:
                    if cat in category_response:
                        self.read_news(cat)
                        return True
                self.read_news("general")
            else:
                self.read_news("general")
        
        # TIME COMMAND
        elif "time" in command:
            self.get_time()
        
        # DATE COMMAND
        elif "date" in command or "what day" in command:
            self.get_date()
        
        # HELP COMMAND
        elif "help" in command or "commands" in command:
            self.help()
        
        # EXIT COMMAND
        elif "exit" in command or "quit" in command or "bye" in command:
            self.speaker.speak("Goodbye! Thank you for using the personal assistant.")
            return False
        
        # UNKNOWN COMMAND
        else:
            self.speaker.speak("Sorry, I didn't understand that command. Please try again or say help for available commands.")
        
        return True
    
    # ========================================================================
    # MAIN LOOP
    # ========================================================================
    
    def start(self):
        """Start the assistant"""
        self.greet()
        
        # Start reminder checking thread
        self.reminder_thread = threading.Thread(target=self.check_reminders, daemon=True)
        self.reminder_thread.start()
        
        print("\n[READY] Listening for commands...\n")
        
        try:
            while self.running:
                command = self.listener.listen()
                self.running = self.process_command(command)
                print()
        
        except KeyboardInterrupt:
            print("\n[!] Interrupt received. Shutting down...")
            self.speaker.speak("Shutting down the assistant.")
        
        finally:
            self.running = False
            self.save_data()
            print("[✓] Assistant shut down successfully!")

# ============================================================================
# SETUP INSTRUCTIONS
# ============================================================================

def setup_instructions():
    """Display setup instructions"""
    setup_text = """
    ============================================================================
    SETUP INSTRUCTIONS
    ============================================================================
    
    This voice-activated assistant requires the following setup:
    
    1. REQUIRED PYTHON PACKAGES:
       - pyttsx3: Text-to-speech engine
       - SpeechRecognition: Speech-to-text using Google API
       - requests: HTTP requests for APIs
       - pyaudio: Audio input/output (may require system dependencies)
    
    2. API KEYS (Optional but recommended):
       a) OpenWeatherMap API:
          - Go to https://openweathermap.org/api
          - Sign up for a free account
          - Create an API key
          - Replace 'your_openweathermap_api_key' in the CONFIG
       
       b) NewsAPI:
          - Go to https://newsapi.org/
          - Sign up for a free account
          - Create an API key
          - Replace 'your_newsapi_key' in the CONFIG
    
    3. SYSTEM REQUIREMENTS:
       - Microphone and speakers
       - Internet connection (for weather and news)
       - Windows, Linux, or macOS
    
    4. INSTALLATION COMMAND:
       pip install pyttsx3 SpeechRecognition requests pyaudio
    
    5. TROUBLESHOOTING:
       - If microphone not detected: Install pyaudio system dependencies
       - If speech recognition fails: Check internet connection
       - If text-to-speech doesn't work: Check audio drivers
    
    ============================================================================
    USAGE
    ============================================================================
    
    Simply run this script and speak commands:
    - "Hello" - Start conversation
    - "Remind me to [task]" - Set reminder
    - "Weather in [city]" - Get weather
    - "News" - Get headlines
    - "What time is it?" - Get time
    - "What's the date?" - Get date
    - "Show reminders" - List all reminders
    - "Help" - Show commands
    - "Exit" - Shut down assistant
    
    ============================================================================
    """
    print(setup_text)

# ============================================================================
# MAIN EXECUTION
# ============================================================================

if __name__ == "__main__":
    # Display setup information
    setup_instructions()
    
    # Check for required packages
    required_packages = ['pyttsx3', 'speech_recognition', 'requests']
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n[!] ERROR: Missing required packages: {', '.join(missing_packages)}")
        print(f"[*] Install with: pip install {' '.join(missing_packages)}")
        exit(1)
    
    print("\n[✓] All required packages are installed!")
    
    # Create and start the assistant
    assistant = PersonalAssistant()
    assistant.start()
