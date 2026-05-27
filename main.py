import tkinter as tk
from tkinter import ttk
import threading
import time

# ==========================================
# 1. SHARED STATE (Thread-Safe Memory Container)
# ==========================================
class SystemState:
    def __init__(self):
        # The master lock protecting ALL variables in this class
        self.lock = threading.Lock()
        
        # Physical metrics
        self.current_temp = 20.0  # Starts at room temperature
        self.heater_power = 0.0   # Current output percentage (0.0 to 100.0%)
        
        # Control metrics (Modified by GUI sliders, read by PID thread)
        self.target_temp = 80.0
        self.Kp = 2.0
        self.Ki = 0.5
        self.Kd = 1.0

# Instantiate the shared memory block globally so all threads can see it
state = SystemState()

# ==========================================
# 2. THE PHYSICS ENGINE THREAD
# ==========================================
def physics_engine():
    print("[Physics Engine] Thread active.")
    room_temp = 20.0
    time_step = 0.1  # Runs every 100ms
    
    while True:
        with state.lock:
            # 1. Natural Heat Loss (Newton's Law of Cooling)
            # The vat loses heat proportional to how much hotter it is than the room
            heat_loss = (state.current_temp - room_temp) * 0.02
            state.current_temp -= heat_loss
            
            # 2. Heat Gain from Element
            # Electrical energy converted to thermal energy based on heater power
            heat_gain = state.heater_power * 0.15
            state.current_temp += heat_gain
            
            # Safety clamp: Ensure temperature never drops below room temperature
            if state.current_temp < room_temp:
                state.current_temp = room_temp
                
        time.sleep(time_step)

# ==========================================
# 3. THE PID CONTROLLER THREAD
# ==========================================
def pid_controller():
    print("[PID Controller] Thread active.")
    previous_error = 0.0
    integral = 0.0
    time_step = 0.1  # Polling frequency (dt = 0.1 seconds)
    
    while True:
        with state.lock:
            # 1. Calculate current error
            error = state.target_temp - state.current_temp
            
            # 2. Proportional Term (P)
            P_out = state.Kp * error
            
            # 3. Integral Term (I) with windup protection
            integral += error * time_step
            # Prevent integral windup (clamping the accumulated history)
            integral = max(min(integral, 100.0), -100.0)
            I_out = state.Ki * integral
            
            # 4. Derivative Term (D)
            derivative = (error - previous_error) / time_step
            D_out = state.Kd * derivative
            
            # 5. Total Manipulated Variable (Total Power Output)
            total_output = P_out + I_out + D_out
            
            # 6. Clamp power output to real-world hardware limits (0% to 100%)
            state.heater_power = max(min(total_output, 100.0), 0.0)
            
            # Save error for the next derivative step
            previous_error = error
            
        time.sleep(time_step)

# ==========================================
# 4. THE GUI / HMI DASHBOARD (Main Thread)
# ==========================================
class PIDDashboard:
    def __init__(self, root):
        self.root = root
        self.root.title("Integratus AI - Thermal Control Testbench")
        self.root.geometry("450x500")
        self.root.config(bg="#1e1e1e")

        # Set up modern dark UI styling
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Horizontal.TScale", background="#1e1e1e", troughcolor="#2d2d30")
        style.configure("TProgressbar", thickness=15, background="#007acc")

        # Tkinter variables to manage slider positions
        self.target_var = tk.DoubleVar(value=state.target_temp)
        self.kp_var = tk.DoubleVar(value=state.Kp)
        self.ki_var = tk.DoubleVar(value=state.Ki)
        self.kd_var = tk.DoubleVar(value=state.Kd)

        # --- LIVE READOUT PANEL ---
        readout_frame = tk.Frame(self.root, bg="#252526", padx=15, pady=15, bd=1, relief=tk.SOLID)
        readout_frame.pack(fill=tk.X, padx=20, pady=15)

        self.temp_label = tk.Label(readout_frame, text="Current Temp: 20.00 °C", font=("Segoe UI", 16, "bold"), bg="#252526", fg="#ffffff")
        self.temp_label.pack(anchor="w")

        self.power_label = tk.Label(readout_frame, text="Heater Power: 0.0%", font=("Segoe UI", 12), bg="#252526", fg="#aaaaaa")
        self.power_label.pack(anchor="w", pady=(5, 5))

        self.power_bar = ttk.Progressbar(readout_frame, orient=tk.HORIZONTAL, mode='determinate', length=400)
        self.power_bar.pack(fill=tk.X, pady=5)

        # --- SLIDER CONTROLS PANEL ---
        tk.Label(self.root, text="Control System Tuner", font=("Segoe UI", 12, "bold"), bg="#1e1e1e", fg="#007acc").pack(anchor="w", padx=20, pady=(10, 5))

        self.create_slider("Target Temp (°C)", self.target_var, 20, 200)
        self.create_slider("Proportional (Kp)", self.kp_var, 0, 10)
        self.create_slider("Integral (Ki)", self.ki_var, 0, 5)
        self.create_slider("Derivative (Kd)", self.kd_var, 0, 5)

        # --- SPAWN BACKGROUND WORKERS ---
        # Setting daemon=True ensures these background loops die when the window is closed
        threading.Thread(target=physics_engine, daemon=True).start()
        threading.Thread(target=pid_controller, daemon=True).start()

        # Kick off the periodic UI refreshing loop
        self.update_gui()

    def create_slider(self, label_text, variable, min_val, max_val):
        frame = tk.Frame(self.root, bg="#1e1e1e")
        frame.pack(fill=tk.X, padx=20, pady=6)
        
        tk.Label(frame, text=label_text, bg="#1e1e1e", fg="#ffffff", width=18, anchor="w").pack(side=tk.LEFT)
        
        value_label = tk.Label(frame, text=f"{variable.get():.1f}", bg="#1e1e1e", fg="#00ff00", width=6)
        value_label.pack(side=tk.RIGHT)

        def update_label(val):
            parsed_val = float(val)
            value_label.config(text=f"{parsed_val:.1f}")
            
            # Safely write the human adjustments down into the shared state class
            with state.lock:
                if "Target" in label_text: state.target_temp = parsed_val
                elif "Prop" in label_text: state.Kp = parsed_val
                elif "Inte" in label_text: state.Ki = parsed_val
                elif "Deri" in label_text: state.Kd = parsed_val

        ttk.Scale(frame, from_=min_val, to=max_val, variable=variable, orient=tk.HORIZONTAL, command=update_label).pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=10)

    def update_gui(self):
        # Safely pull snapshot values out of the background loop's memory space
        with state.lock:
            current_temp_snapshot = state.current_temp
            heater_power_snapshot = state.heater_power
            target_snapshot = state.target_temp

        # Push the gathered data to the display elements
        self.temp_label.config(text=f"Current Temp: {current_temp_snapshot:.2f} °C / {target_snapshot:.1f} °C")
        self.power_label.config(text=f"Heater Power Output: {heater_power_snapshot:.1f}%")
        self.power_bar['value'] = heater_power_snapshot

        # Schedule the next interface repaint pass in 100ms
        self.root.after(100, self.update_gui)

if __name__ == "__main__":
    root = tk.Tk()
    app = PIDDashboard(root)
    root.mainloop()