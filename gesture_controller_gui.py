"""
Hand Gesture and Voice Media Controller - Windows GUI Application
A standalone Windows application with graphical interface for controlling
VLC and other media players using hand gestures or voice commands (offline-capable)
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
import threading
import time
from PIL import Image, ImageTk
import sys
import os
import json

# FIXED IMPORTS - More explicit for PyInstaller
try:
    from mediapipe.python.solutions import hands as mp_hands
    from mediapipe.python.solutions import drawing_utils as mp_drawing
    from mediapipe.python.solutions.hands import HandLandmark
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    try:
        # Fallback import method
        import mediapipe as mp
        mp_hands = mp.solutions.hands
        mp_drawing = mp.solutions.drawing_utils
        HandLandmark = mp.solutions.hands.HandLandmark
        MEDIAPIPE_AVAILABLE = True
    except Exception as e:
        MEDIAPIPE_AVAILABLE = False
        print(f"MediaPipe import error: {e}")

try:
    import vlc
    VLC_AVAILABLE = True
except ImportError:
    VLC_AVAILABLE = False
    print("VLC library not available")

try:
    import speech_recognition as sr
    SPEECH_AVAILABLE = True
except ImportError:
    SPEECH_AVAILABLE = False
    print("Speech recognition library not available")

# ==================== GestureDetector Class ====================
class GestureDetector:
    """
    Handles all hand gesture detection using MediaPipe.
    This class processes video frames and translates hand positions into gesture commands.
    """
    
    def __init__(self):
        if not MEDIAPIPE_AVAILABLE:
            raise Exception("MediaPipe is not available. Please check installation.")
        
        # Configure MediaPipe with optimized settings for Windows performance
        self.hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,  # Single hand tracking for better performance
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        self.mp_draw = mp_drawing
        
    def count_fingers(self, hand_landmarks):
        """
        Counts extended fingers by comparing joint positions.
        This is the core logic that determines which gesture the user is making.
        """
        finger_tips = [8, 12, 16, 20]  # Landmark IDs for fingertips
        finger_pips = [6, 10, 14, 18]  # Landmark IDs for joints below tips
        
        fingers_up = 0
        
        # Thumb detection uses horizontal comparison (x-axis)
        # because the thumb moves side-to-side rather than up-and-down
        if hand_landmarks.landmark[4].x < hand_landmarks.landmark[3].x:
            fingers_up += 1
            
        # Other fingers use vertical comparison (y-axis)
        # If fingertip is above the joint below it, the finger is extended
        for tip, pip in zip(finger_tips, finger_pips):
            if hand_landmarks.landmark[tip].y < hand_landmarks.landmark[pip].y:
                fingers_up += 1
                
        return fingers_up
    
    def detect_gesture(self, frame):
        """
        Analyzes a video frame and returns the detected gesture.
        Returns both the gesture name and the annotated frame for display.
        """
        # MediaPipe requires RGB format, but OpenCV captures in BGR
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb_frame)
        
        gesture = "none"
        
        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                # Draw hand skeleton on the frame for visual feedback
                self.mp_draw.draw_landmarks(
                    frame, hand_landmarks, mp_hands.HAND_CONNECTIONS
                )
                
                # Determine gesture based on number of extended fingers
                fingers = self.count_fingers(hand_landmarks)
                
                # Map finger counts to media control commands
                gesture_map = {
                    0: "pause",        # Fist
                    1: "volume_down",  # One finger
                    2: "volume_up",    # Two fingers
                    3: "rewind",       # Three fingers
                    4: "forward",      # Four fingers
                    5: "stop"          # Open palm
                }
                gesture = gesture_map.get(fingers, "none")
                    
        return gesture, frame

# ==================== VoiceDetector Class ====================
class VoiceDetector:
    """
    Handles voice command detection using speech_recognition with offline PocketSphinx.
    Listens for commands in a background thread and maps them to media controls using custom phrases.
    """
    def __init__(self, callback, command_map):
        if not SPEECH_AVAILABLE:
            raise Exception("Speech recognition is not available. Please check installation.")
        
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.callback = callback  # Function to call with detected command
        self.command_map = command_map  # Customizable command map
        self.is_listening = False
        self.last_command_time = 0
        self.cooldown = 1.0  # 1 second between commands
        
    def start_listening(self):
        self.is_listening = True
        threading.Thread(target=self._listen_loop, daemon=True).start()
    
    def stop_listening(self):
        self.is_listening = False
    
    def update_command_map(self, new_map):
        self.command_map = new_map
    
    def _listen_loop(self):
        with self.microphone as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.5)  # Calibrate for noise
            while self.is_listening:
                try:
                    audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=5)
                    text = self.recognizer.recognize_sphinx(audio).lower()  # Offline recognition
                    
                    # Match text against custom phrases in command_map
                    for cmd, phrases in self.command_map.items():
                        for phrase in phrases:
                            if phrase.lower() in text:
                                current_time = time.time()
                                if current_time - self.last_command_time >= self.cooldown:
                                    self.callback(cmd)
                                    self.last_command_time = current_time
                                break
                except sr.WaitTimeoutError:
                    pass  # No speech detected, continue listening
                except sr.UnknownValueError:
                    pass  # Could not understand audio
                except Exception as e:
                    self.callback(f"Voice error: {e}")
                    self.stop_listening()
                    break
                time.sleep(0.1)  # Small delay to reduce CPU usage

# ==================== VLCController Class ====================
class VLCController:
    """
    Controls VLC Media Player through the python-vlc library.
    This provides programmatic access to all VLC playback functions.
    """
    
    def __init__(self):
        if not VLC_AVAILABLE:
            raise Exception("VLC library is not available. Please check installation.")
        
        try:
            self.instance = vlc.Instance('--no-xlib')  # Windows-compatible instance
            self.player = self.instance.media_player_new()
            self.volume = 50
            self.player.audio_set_volume(self.volume)
            self.is_loaded = False
        except Exception as e:
            raise Exception(f"VLC initialization failed: {e}\nMake sure VLC is installed on your system.")
        
    def load_media(self, media_path):
        """Load a media file into the player"""
        try:
            media = self.instance.media_new(media_path)
            self.player.set_media(media)
            self.is_loaded = True
            return True
        except Exception as e:
            return False
    
    def play_pause(self):
        """Toggle between play and pause states"""
        if not self.is_loaded:
            return "No media loaded"
        
        if self.player.is_playing():
            self.player.pause()
            return "Paused"
        else:
            self.player.play()
            return "Playing"
    
    def volume_up(self):
        """Increase volume by 10%"""
        self.volume = min(100, self.volume + 10)
        self.player.audio_set_volume(self.volume)
        return f"Volume: {self.volume}%"
    
    def volume_down(self):
        """Decrease volume by 10%"""
        self.volume = max(0, self.volume - 10)
        self.player.audio_set_volume(self.volume)
        return f"Volume: {self.volume}%"
    
    def forward(self):
        """Skip forward 10 seconds"""
        if not self.is_loaded:
            return "No media loaded"
        current_time = self.player.get_time()
        self.player.set_time(current_time + 10000)
        return "Forward +10s"
    
    def rewind(self):
        """Skip backward 10 seconds"""
        if not self.is_loaded:
            return "No media loaded"
        current_time = self.player.get_time()
        self.player.set_time(max(0, current_time - 10000))
        return "Rewind -10s"
    
    def stop(self):
        """Stop playback completely"""
        self.player.stop()
        return "Stopped"
    
    def cleanup(self):
        """Release VLC resources"""
        try:
            self.player.stop()
            self.player.release()
        except:
            pass

# ==================== Main GUI Application ====================
class GestureControllerGUI:
    """
    Main Windows GUI application class.
    This creates the window interface and manages all application components.
    """
    
    def __init__(self, root):
        self.root = root
        self.root.title("Gesture & Voice Controller")
        self.root.geometry("640x600")
        self.root.resizable(False, False)
        
        # Load or initialize custom command map
        self.command_map = self.load_command_map()
        
        # Initialize components
        try:
            self.gesture_detector = GestureDetector()
            self.vlc_controller = VLCController()
            self.voice_detector = VoiceDetector(self.handle_voice_command, self.command_map)
        except Exception as e:
            messagebox.showerror(
                "Initialization Error",
                f"Failed to initialize components:\n\n{str(e)}"
            )
            self.root.destroy()
            return
        
        # Application state variables
        self.is_gesture_running = False
        self.is_voice_running = False
        self.camera = None
        self.last_gesture_time = 0
        self.gesture_cooldown = 1.0  # 1 second between gestures
        
        # Setup the GUI
        self.setup_gui()
        
        # Handle window closing properly
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def load_command_map(self):
        """Load custom commands from JSON or use defaults"""
        config_file = "commands.json"
        default_map = {
            "play_pause": ["play", "pause"],
            "volume_up": ["volume up", "louder"],
            "volume_down": ["volume down", "quieter"],
            "forward": ["forward", "skip ahead"],
            "rewind": ["rewind", "go back"],
            "stop": ["stop", "halt"]
        }
        if os.path.exists(config_file):
            try:
                with open(config_file, "r") as f:
                    loaded = json.load(f)
                    # Validate structure
                    if all(key in loaded for key in default_map) and all(isinstance(val, list) for val in loaded.values()):
                        return loaded
            except Exception:
                pass
        # Save defaults if not exists
        with open(config_file, "w") as f:
            json.dump(default_map, f, indent=4)
        return default_map
    
    def save_command_map(self, new_map):
        """Save custom commands to JSON"""
        config_file = "commands.json"
        with open(config_file, "w") as f:
            json.dump(new_map, f, indent=4)
        self.command_map = new_map
        self.voice_detector.update_command_map(new_map)
    
    def setup_gui(self):
        """
        Creates all GUI elements and layouts them in the window.
        This method builds the entire user interface with all controls and displays.
        """
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill="both", expand=True)
        
        # Video feed display area (for gestures)
        self.video_label = tk.Label(main_frame, bg="black")
        self.video_label.pack(fill="both", expand=True, pady=10)
        
        # Buttons frame
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.pack(fill="x", pady=10)
        
        # Gesture Start/Stop button
        self.gesture_button = ttk.Button(
            buttons_frame, text="Start/Stop Gestures",
            command=self.toggle_gesture_control, width=20
        )
        self.gesture_button.pack(side="left", padx=5)
        
        # Voice toggle button
        self.voice_button = ttk.Button(
            buttons_frame, text="Use Voice",
            command=self.toggle_voice_control, width=15
        )
        self.voice_button.pack(side="left", padx=5)
        
        # Settings button for custom commands
        settings_button = ttk.Button(
            buttons_frame, text="Settings",
            command=self.open_settings, width=10
        )
        settings_button.pack(side="left", padx=5)
        
        # Info button
        info_button = ttk.Button(
            buttons_frame, text="Info",
            command=self.show_info, width=10
        )
        info_button.pack(side="left", padx=5)
        
        # Status display
        self.status_text = tk.StringVar(value="Ready")
        status_label = tk.Label(
            main_frame,
            textvariable=self.status_text,
            font=("Arial", 10),
            fg="green"
        )
        status_label.pack(pady=10)
        
    def open_settings(self):
        """Open a settings window to edit custom voice commands"""
        settings_win = tk.Toplevel(self.root)
        settings_win.title("Voice Command Settings")
        settings_win.geometry("400x400")
        
        ttk.Label(settings_win, text="Edit commands (comma-separated phrases):").pack(pady=10)
        
        entries = {}
        for cmd in self.command_map:
            frame = ttk.Frame(settings_win)
            frame.pack(fill="x", pady=5)
            ttk.Label(frame, text=f"{cmd.replace('_', ' ').title()}:", width=15).pack(side="left")
            entry = ttk.Entry(frame, width=50)
            entry.insert(0, ", ".join(self.command_map[cmd]))
            entry.pack(side="left")
            entries[cmd] = entry
        
        def save_settings():
            new_map = {}
            for cmd, entry in entries.items():
                phrases = [p.strip() for p in entry.get().split(",") if p.strip()]
                if phrases:
                    new_map[cmd] = phrases
                else:
                    messagebox.showwarning("Invalid Input", f"At least one phrase required for {cmd}")
                    return
            self.save_command_map(new_map)
            messagebox.showinfo("Success", "Commands updated and saved!")
            settings_win.destroy()
        
        ttk.Button(settings_win, text="Save", command=save_settings).pack(pady=10)
    
    def show_info(self):
        """
        Show gesture and voice guide in a popup messagebox.
        """
        voice_commands = "\n".join([f"- {cmd.replace('_', ' ').title()}: {', '.join(phrases)}" for cmd, phrases in self.command_map.items()])
        guide_text = f"""
Gestures:
- Fist (0 fingers): Play/Pause
- 1 finger: Volume Down
- 2 fingers: Volume Up
- 3 fingers: Rewind 10s
- 4 fingers: Forward 10s
- 5 fingers (Open palm): Stop

Voice Commands (customizable in Settings):
{voice_commands}
        """
        messagebox.showinfo("Controls Info", guide_text)
    
    def toggle_gesture_control(self):
        """
        Starts or stops the gesture control system.
        This manages the camera and gesture detection thread.
        """
        if not self.is_gesture_running:
            # Start gesture control
            try:
                self.camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)  # Use DirectShow for better Windows compatibility
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                if not self.camera.isOpened():
                    raise Exception("Cannot access camera. Check permissions and device.")
                
                self.is_gesture_running = True
                self.gesture_button.config(text="Stop Gestures")
                self.status_text.set("Gesture control active - Show hand to camera")
                
                # Start video processing in separate thread to keep GUI responsive
                self.video_thread = threading.Thread(target=self.process_video, daemon=True)
                self.video_thread.start()
                
            except Exception as e:
                messagebox.showerror("Camera Error", f"Failed to access camera: {str(e)}\nCheck Windows privacy settings > Camera.")
                self.is_gesture_running = False
        else:
            # Stop gesture control
            self.is_gesture_running = False
            self.gesture_button.config(text="Start Gestures")
            self.status_text.set("Gesture control stopped")
            
            if self.camera:
                self.camera.release()
                self.camera = None
            
            # Clear video display
            self.video_label.config(image='')
    
    def toggle_voice_control(self):
        """
        Starts or stops the voice control system.
        """
        if not self.is_voice_running:
            try:
                self.voice_detector.start_listening()
                self.is_voice_running = True
                self.voice_button.config(text="Stop Voice")
                self.status_text.set("Voice control active - Speak commands")
            except Exception as e:
                messagebox.showerror("Microphone Error", f"Failed to access microphone: {str(e)}\nCheck Windows privacy settings > Microphone.")
                self.is_voice_running = False
        else:
            self.voice_detector.stop_listening()
            self.is_voice_running = False
            self.voice_button.config(text="Use Voice")
            self.status_text.set("Voice control stopped")
    
    def process_video(self):
        """
        Main video processing loop that runs in a separate thread.
        This continuously captures frames, detects gestures, and updates the display.
        """
        while self.is_gesture_running:
            if self.camera and self.camera.isOpened():
                ret, frame = self.camera.read()
                
                if ret:
                    # Mirror the frame for more intuitive control
                    frame = cv2.flip(frame, 1)
                    
                    # Detect gesture and get annotated frame
                    gesture, annotated_frame = self.gesture_detector.detect_gesture(frame)
                    
                    # Execute gesture command if detected
                    if gesture != "none":
                        self.execute_gesture(gesture)
                    
                    # Add text overlay showing current gesture
                    cv2.putText(
                        annotated_frame,
                        f"Gesture: {gesture}",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (0, 255, 0),
                        2
                    )
                    
                    # Convert frame to format suitable for tkinter display
                    frame_rgb = cv2.cvtColor(annotated_frame, cv2.COLOR_BGR2RGB)
                    frame_pil = Image.fromarray(frame_rgb)
                    frame_tk = ImageTk.PhotoImage(image=frame_pil)
                    
                    # Update the GUI with the new frame
                    self.video_label.config(image=frame_tk)
                    self.video_label.image = frame_tk  # Keep reference to prevent garbage collection
                
            time.sleep(0.03)  # ~30 FPS to balance responsiveness and CPU usage
    
    def execute_gesture(self, gesture):
        """
        Executes the media control action corresponding to a detected gesture.
        Includes cooldown logic to prevent rapid repeated commands.
        """
        current_time = time.time()
        
        # Check cooldown to prevent accidental repeated gestures
        if current_time - self.last_gesture_time < self.gesture_cooldown:
            return
        
        result = self.execute_command(gesture)
        if result:
            self.last_gesture_time = current_time
            self.status_text.set(f"Gesture Action: {result}")
    
    def handle_voice_command(self, command):
        """
        Callback for voice commands. Executes the command and updates status.
        """
        result = self.execute_command(command)
        if result:
            # Update status on the main thread to avoid Tkinter threading issues
            self.root.after(0, lambda: self.status_text.set(f"Voice Action: {result}"))
        elif isinstance(command, str) and command.startswith("Voice error"):
            self.root.after(0, lambda: self.status_text.set(command))
    
    def execute_command(self, command):
        """
        Executes a media control command and updates the status display.
        This method is called both by gesture detection and voice commands.
        """
        command_map = {
            "pause": self.vlc_controller.play_pause,
            "play_pause": self.vlc_controller.play_pause,
            "volume_up": self.vlc_controller.volume_up,
            "volume_down": self.vlc_controller.volume_down,
            "forward": self.vlc_controller.forward,
            "rewind": self.vlc_controller.rewind,
            "stop": self.vlc_controller.stop
        }
        
        if command in command_map:
            result = command_map[command]()
            return result
        
        return None
    
    def on_closing(self):
        """
        Cleanup when the application window is closed.
        Ensures all resources are properly released.
        """
        self.is_gesture_running = False
        self.is_voice_running = False
        
        if self.camera:
            self.camera.release()
        
        self.voice_detector.stop_listening()
        self.vlc_controller.cleanup()
        cv2.destroyAllWindows()
        self.root.destroy()

# ==================== Application Entry Point ====================
def launch_control(home_root):
    home_root.destroy()
    root = tk.Tk()
    app = GestureControllerGUI(root)
    root.mainloop()

def main():
    """
    Application entry point that creates and runs the GUI.
    This is the function that gets called when the executable starts.
    """
    try:
        # Check if required libraries are available
        if not MEDIAPIPE_AVAILABLE:
            error_root = tk.Tk()
            error_root.withdraw()
            messagebox.showerror(
                "Missing Dependency",
                "MediaPipe library is not available.\n\nPlease ensure MediaPipe is properly installed."
            )
            error_root.destroy()
            return
        
        if not VLC_AVAILABLE:
            error_root = tk.Tk()
            error_root.withdraw()
            messagebox.showerror(
                "Missing Dependency",
                "VLC library is not available.\n\nMake sure VLC Media Player is installed on your system."
            )
            error_root.destroy()
            return
        
        if not SPEECH_AVAILABLE:
            error_root = tk.Tk()
            error_root.withdraw()
            messagebox.showerror(
                "Missing Dependency",
                "Speech recognition library is not available.\n\nPlease ensure speechrecognition, pyaudio, and pocketsphinx are installed."
            )
            error_root.destroy()
            return
        
        # Create home screen
        home_root = tk.Tk()
        home_root.title("Home")
        home_root.geometry("300x200")
        
        button = ttk.Button(
            home_root,
            text="VLC media player",
            command=lambda: launch_control(home_root),
            width=20
        )
        button.pack(pady=50)
        
        home_root.mainloop()
        
    except Exception as e:
        # Show error dialog if something goes wrong during startup
        error_root = tk.Tk()
        error_root.withdraw()
        messagebox.showerror(
            "Startup Error",
            f"Failed to start application:\n\n{str(e)}"
        )
        error_root.destroy()

if __name__ == "__main__":
    main()