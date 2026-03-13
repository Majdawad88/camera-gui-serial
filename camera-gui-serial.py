#git clone https://github.com/Majdawad88/camera-gui-serial.git
import tkinter as tk
from tkinter import Button, Frame, scrolledtext
import cv2
from picamera2 import Picamera2
import threading
import sys
import os
import serial
import time

class CameraApp:
    def __init__(self, window):
        """
        Constructor: Sets up the main window, hardware connections, and UI layout.
        """
        self.window = window
        self.window.title("EDC Double-Link: Pi <-> Arduino")
        self.window.geometry("1000x700")
        
        # --- Serial (Arduino) Setup ---
        try:
            # Opens communication with the Arduino. 
            # '/dev/ttyACM0' is the standard Linux port for USB Arduinos.
            # 9600 is the baud rate; timeout=0.1 prevents the code from hanging if data isn't ready.
            self.ser = serial.Serial('/dev/ttyACM0', 9600, timeout=0.1)
        except Exception as e:
            # If the Arduino is not plugged in, we set ser to None to avoid crashes.
            self.ser = None
            print(f"Serial Port /dev/ttyACM0 not found! Error: {e}")

        # Initialize the Raspberry Pi Camera hardware interface
        self.picam2 = Picamera2()
        # Control flag to manage the state of the video thread
        self.is_running = False
        
        # --- UI Layout: Sidebar ---
        # A dark sidebar on the left side of the window for control buttons
        self.sidebar = Frame(window, width=150, bg='#2c3e50')
        self.sidebar.pack(side="left", fill="y")

        # The Toggle Button: Used to start the video or trigger the 'Force Kill' command.
        self.btn = Button(self.sidebar, text="Start Video", command=self.toggle_camera, 
                          width=12, height=2, bg='green', fg='white', font=('Arial', 10, 'bold'))
        self.btn.pack(pady=20, padx=10)

        # --- UI Layout: Main Content Area ---
        # The main black frame on the right side for the video and console
        self.main_area = Frame(window, bg='black')
        self.main_area.pack(side="right", expand=True, fill="both")

        # ScrolledText Console: A terminal-like display for serial communication logs.
        # bg="#1e1e1e" and fg="#00ff00" gives it a classic 'hacker' green-on-black look.
        self.console = scrolledtext.ScrolledText(self.main_area, height=15, bg="#1e1e1e", fg="#00ff00", font=('Consolas', 10))
        self.console.pack(side="bottom", fill="x")

        # A Label that acts as a placeholder while the camera is not active
        self.video_placeholder = tk.Label(self.main_area, text="[ VIDEO FEED IDLE ]", bg="black", fg="white", font=('Arial', 14))
        self.video_placeholder.pack(side="top", expand=True, fill="both")

        # --- Multithreading Setup ---
        # Thread 1: Constantly listens for data coming FROM the Arduino.
        # daemon=True ensures the thread terminates automatically when the app is closed.
        threading.Thread(target=self.serial_read_loop, daemon=True).start()
        
        # Thread 2: Constantly sends 'Ping' messages TO the Arduino every 2 seconds.
        threading.Thread(target=self.broadcast_to_arduino, daemon=True).start()

        # Handle window close (clicking the 'X') gracefully via the cleanup method.
        self.window.protocol("WM_DELETE_WINDOW", self.cleanup)

    def broadcast_to_arduino(self):
        """
        Background loop that sends a recurring 'Ping' message to the Arduino.
        This triggers the Arduino to respond, creating a constant data link.
        """
        count = 0
        while True:
            if self.ser and self.ser.is_open:
                msg = f"Pi Ping {count}\n"
                try:
                    # Send the string as encoded bytes through the serial port
                    self.ser.write(msg.encode('utf-8'))
                    # Display the sent message in the GUI console
                    self.console.insert(tk.END, f"Pi >> Ardui: {msg}")
                    self.console.see(tk.END) # Auto-scroll to the bottom
                    count += 1
                except:
                    pass
            # Wait 2 seconds before sending the next message
            time.sleep(2)

    def serial_read_loop(self):
        """
        Background loop that monitors the serial buffer for incoming Arduino messages.
        """
        while True:
            # Check if there are bytes waiting in the serial buffer
            if self.ser and self.ser.in_waiting > 0:
                try:
                    # Read the line until a newline, decode to string, and strip whitespace
                    line = self.ser.readline().decode('utf-8').rstrip()
                    if line:
                        # Log the message received from the Arduino
                        self.console.insert(tk.END, f"Ardui >> Pi: {line}\n")
                        self.console.see(tk.END)
                except:
                    pass

    def video_loop(self):
        """
        The camera processing loop. Captures frames and displays them using OpenCV.
        """
        try:
            # Step 1: Configure the Pi Camera resolution and format
            config = self.picam2.create_preview_configuration(main={"format": "RGB888", "size": (640, 480)})
            self.picam2.configure(config)
            self.picam2.start()
            
            # Step 2: Create an OpenCV window to display the stream
            cv2.namedWindow("IntegratedFeed", cv2.WINDOW_NORMAL)
            
            while self.is_running:
                # Step 3: Capture the current frame as a NumPy array
                frame = self.picam2.capture_array()
                # Step 4: Show the frame in the OpenCV window
                cv2.imshow("IntegratedFeed", frame)
                
                # Step 5: Refresh the window and check for keyboard 'q' quit signal
                if cv2.waitKey(1) & 0xFF == ord('q'): 
                    break
            
            # Close resources if loop is exited
            self.picam2.stop()
            cv2.destroyAllWindows()
        except Exception as e:
            print(f"Video Error: {e}")
            self.is_running = False

    def toggle_camera(self):
        """
        Switches the camera feed on, or executes a system-wide force kill of Python.
        """
        if not self.is_running:
            # Start the camera thread
            self.is_running = True
            self.btn.config(text="Stop & Kill", bg='red')
            threading.Thread(target=self.video_loop, daemon=True).start()
        else:
            # FORCE KILL: Immediately terminates ALL Python processes via the Linux shell.
            # Useful for emergency stops in hardware environments.
            print("[SYSTEM] Force Killing all processes...")
            os.system("sudo pkill -9 python3")

    def cleanup(self):
        """
        Standard cleanup to release hardware and close the window properly.
        """
        self.is_running = False
        if self.ser: self.ser.close() # Close serial port
        self.window.destroy()        # Close Tkinter window
        sys.exit(0)                  # Terminate script execution

if __name__ == "__main__":
    # Create the root window and launch the application
    root = tk.Tk()
    app = CameraApp(root)
    root.mainloop()
