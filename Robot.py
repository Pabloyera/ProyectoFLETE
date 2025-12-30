import asyncio
import threading
import tempfile
import os
import tkinter as tk
from queue import Queue, Empty

# --- LIBRERÍA DE CONEXIÓN ---
try:
    from pybricksdev.ble import find_device
    from pybricksdev.connections.pybricks import PybricksHubBLE
except ImportError:
    pass 

HUB_NAME = "GP - 10"

# ==============================================================================
# 1. CEREBRO DEL ROBOT
# ==============================================================================
CODIGO_ROBOT = """
from pybricks.hubs import PrimeHub
from pybricks.pupdevices import Motor
from pybricks.parameters import Port, Color
from pybricks.tools import wait
import usys as sys
import uselect

hub = PrimeHub()
hub.light.on(Color.RED)

motorA = None   
motor_izq = None 
motor_dir = None 

try:
    motorA = Motor(Port.A) 
except: pass
try:
    motor_izq = Motor(Port.E)
except: pass
try:
    motor_dir = Motor(Port.C)
    motor_dir.reset_angle(0)
except: pass

hub.light.on(Color.GREEN)
print("SISTEMA_LISTO") 

buffer = ""

while True:
    # uselect con timeout 0 es no bloqueante (muy rápido)
    ready = uselect.select([sys.stdin], [], [], 0)[0]
    if ready:
        char = sys.stdin.read(1)
        if char == ';':
            cmd = buffer.strip()
            buffer = "" 
            if len(cmd) > 0:
                action = cmd[0]
                
                # --- STOP ---
                if action == 'S': 
                    if motorA: motorA.stop()
                    if motor_izq: motor_izq.stop()
                
                # --- BOCINA ---
                elif action == 'H':
                    hub.speaker.beep(frequency=400, duration=100)

                # --- TRACCIÓN ---
                elif action == 'F' or action == 'B':
                    try:
                        val = cmd[1:]
                        if val == '': val = '1000'
                        speed = int(val)
                        if action == 'B': speed = -speed
                        
                        # Inversión de motores
                        if motorA: motorA.run(-speed)
                        if motor_izq: motor_izq.run(speed)
                    except: pass
                
                # --- DIRECCIÓN ---
                elif action in ['L', 'R', 'Z']:
                    if motor_dir:
                        try:
                            # wait=False es vital para que no se trabe el avance
                            if action == 'L': motor_dir.run_target(800, -35, wait=False)
                            elif action == 'R': motor_dir.run_target(800, 35, wait=False)
                            elif action == 'Z': motor_dir.run_target(800, 0, wait=False)
                        except: pass
        else:
            if char >= ' ': buffer += char
    
    # Reducimos el wait a 5ms para mayor reactividad
    wait(5)
"""

# ==============================================================================
# 2. GESTOR DE CONEXIÓN
# ==============================================================================
class WorkerBluetooth(threading.Thread):
    def __init__(self, log_queue, status_callback):
        super().__init__(daemon=True)
        self.log_queue = log_queue
        self.status_callback = status_callback
        self.loop = asyncio.new_event_loop()
        self.queue = asyncio.Queue()
        self.hub = None
        self.connected = False

    def run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._main_logic())

    async def _main_logic(self):
        temp_path = None
        try:
            self.log_queue.put(f"📡 Buscando {HUB_NAME}...")
            self.status_callback("BUSCANDO...", "#FF9800") 
            
            try:
                from pybricksdev.ble import find_device
                from pybricksdev.connections.pybricks import PybricksHubBLE
                device = await find_device(HUB_NAME)
            except:
                device = None
                
            if not device:
                self.log_queue.put("❌ No encontrado.")
                self.status_callback("ERROR", "#F44336")
                return

            self.hub = PybricksHubBLE(device)
            await self.hub.connect()
            self.log_queue.put("✅ Conectado. Inyectando código...")
            self.status_callback("CARGANDO...", "#FFEB3B")

            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
                f.write(CODIGO_ROBOT)
                temp_path = f.name

            await self.hub.run(temp_path, wait=False, print_output=False)
            
            self.connected = True
            self.status_callback("ONLINE", "#4CAF50") 
            self.log_queue.put("🎮 ¡LISTO! MODO COMPETENCIA")

            while True:
                cmd = await self.queue.get()
                if self.connected:
                    await self.hub.write(cmd.encode())

        except Exception as e:
            self.log_queue.put(f"Error: {e}")
            self.connected = False
            self.status_callback("ERROR", "#F44336")
        finally:
            if temp_path and os.path.exists(temp_path):
                try: os.remove(temp_path)
                except: pass

    def send(self, cmd):
        if self.connected:
            self.loop.call_soon_threadsafe(self.queue.put_nowait, cmd)

# ==============================================================================
# 3. INTERFAZ GRÁFICA 
# ==============================================================================

class BotonTactil(tk.Button):
    def __init__(self, parent, bg_normal, bg_hover, on_press_cmd, on_release_cmd=None, send_func=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.bg_normal = bg_normal
        self.bg_hover = bg_hover
        self.on_press_cmd = on_press_cmd
        self.on_release_cmd = on_release_cmd
        self.send_func = send_func 
        
        self.config(
            bg=self.bg_normal, fg="white", activebackground=self.bg_hover, activeforeground="white",
            bd=0, relief="flat", cursor="hand2", font=("Segoe UI", 10, "bold")
        )
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<ButtonPress-1>", self.on_press)
        self.bind("<ButtonRelease-1>", self.on_release)

    def on_enter(self, e): self['bg'] = self.bg_hover
    def on_leave(self, e): self['bg'] = self.bg_normal
    
    def on_press(self, e):
        self.config(relief="sunken")
        if self.send_func and self.on_press_cmd:
            self.send_func(self.on_press_cmd)
            
    def on_release(self, e):
        self.config(relief="flat")
        if self.send_func and self.on_release_cmd:
            self.send_func(self.on_release_cmd)

    def simular_press(self):
        self.config(relief="sunken", bg=self.bg_hover)
    
    def simular_release(self):
        self.config(relief="flat", bg=self.bg_normal)

class RobotInterface:
    def __init__(self, root):
        self.root = root
        self.root.overrideredirect(True) 
        self.root.geometry("600x780") 
        self.root.configure(bg="#FAFAFA")
        
        self.root.bind("<ButtonPress-1>", self.start_move)
        self.root.bind("<ButtonRelease-1>", self.stop_move)
        self.root.bind("<B1-Motion>", self.do_move)
        self._drag_data = {"x": 0, "y": 0}

        self.log_queue = Queue()
        self.worker = None

        # --- ESTADO DE MOVIMIENTO (NUEVO) ---
        # Guardamos el último comando enviado para no repetirlo (Anti-Spam)
        self.last_traccion = "S;"
        self.last_direccion = "Z;"
        
        self.velocidad_actual = 800 
        self.keys_pressed = set() # Set para tracking de teclas activas
        
        self.marcha_index = 1 
        self.velocidades_list = [400, 800, 1500]

        # COLORES
        self.C_HEADER = "#03A9F4"
        self.C_BTN_MAIN = "#FFC107"
        self.C_BTN_HOVER = "#FFD54F"
        self.C_ACTIVO = "#FF6F00" 

        # --- HEADER ---
        header = tk.Frame(root, bg=self.C_HEADER, height=60)
        header.pack(fill="x", side="top")
        
        tk.Label(header, text="GP-10", bg=self.C_HEADER, fg="white", 
                 font=("Segoe UI", 16, "bold")).pack(side="left", padx=25)

        btn_close = tk.Button(header, text="X", bg="#E91E63", fg="white", bd=0, 
                              font=("Arial", 12, "bold"), command=self.cerrar_app)
        btn_close.pack(side="right", padx=(10, 20), pady=10)

        self.btn_connect = tk.Button(header, text="CONECTAR", bg="#0277BD", fg="white", bd=0,
                                     font=("Segoe UI", 10, "bold"), command=self.iniciar_conexion, width=14)
        self.btn_connect.pack(side="right", padx=10, pady=10)

        self.lbl_status = tk.Label(header, text="OFFLINE", bg="#CFD8DC", font=("Segoe UI", 9, "bold"))
        self.lbl_status.pack(side="right", padx=5)

        # --- CUERPO ---
        main = tk.Frame(root, bg="#FAFAFA")
        main.pack(expand=True, fill="both", padx=30, pady=10)

        # --- CAJA DE CAMBIOS ---
        tk.Label(main, text="CAJA DE CAMBIOS (Shift: Subir / Ctrl: Bajar)", bg="#FAFAFA", fg="#757575", font=("Segoe UI", 10, "bold")).pack(pady=(5,5))
        frame_gear = tk.Frame(main, bg="#FAFAFA")
        frame_gear.pack()

        self.btn_m1 = tk.Button(frame_gear, text="1ª LENTA", font=("Segoe UI", 9, "bold"), width=12, bd=0,
                                command=lambda: self.set_velocidad_manual(0))
        self.btn_m2 = tk.Button(frame_gear, text="2ª NORMAL", font=("Segoe UI", 9, "bold"), width=12, bd=0,
                                command=lambda: self.set_velocidad_manual(1))
        self.btn_m3 = tk.Button(frame_gear, text="3ª SPORT", font=("Segoe UI", 9, "bold"), width=12, bd=0,
                                command=lambda: self.set_velocidad_manual(2))
        self.btn_m1.grid(row=0, column=0, padx=5)
        self.btn_m2.grid(row=0, column=1, padx=5)
        self.btn_m3.grid(row=0, column=2, padx=5)
        self.botones_marchas = [self.btn_m1, self.btn_m2, self.btn_m3]

        # --- CONTROL MANUAL ---
        tk.Label(main, text="CONTROL (WASD + ESPACIO)", bg="#FAFAFA", fg="#757575", font=("Segoe UI", 10, "bold")).pack(pady=(15, 5))
        frame_joy = tk.Frame(main, bg="#FAFAFA")
        frame_joy.pack()

        self.btn_avanzar = self.crear_boton_tactil(frame_joy, "▲ (W)", 0, 1, "F800;", "S;")
        self.btn_izq = self.crear_boton_tactil(frame_joy, "◄ (A)", 1, 0, "L;", "Z;")
        self.btn_bocina = self.crear_boton_tactil(frame_joy, "🔊 BOCINA", 1, 1, "H;", None)
        self.btn_der = self.crear_boton_tactil(frame_joy, "► (D)", 1, 2, "R;", "Z;")
        self.btn_retro = self.crear_boton_tactil(frame_joy, "▼ (S)", 2, 1, "B800;", "S;")

        tk.Frame(main, height=1, bg="#E0E0E0").pack(fill="x", pady=15, padx=50)

        # --- ACCESOS RÁPIDOS ---
        tk.Label(main, text="MANIOBRAS (Q / E - Z / C)", bg="#FAFAFA", fg="#757575", font=("Segoe UI", 10, "bold")).pack(pady=5)
        frame_spec = tk.Frame(main, bg="#FAFAFA")
        frame_spec.pack()

        self.btn_qa = self.crear_boton_tactil(frame_spec, "↪ (Q)", 0, 0, "L;F800;", "S;Z;", width=22)
        self.btn_ea = self.crear_boton_tactil(frame_spec, "↩ (E)", 0, 1, "R;F800;", "S;Z;", width=22)
        self.btn_za = self.crear_boton_tactil(frame_spec, "↙ (Z)", 1, 0, "L;B800;", "S;Z;", width=22)
        self.btn_ca = self.crear_boton_tactil(frame_spec, "↘ (C)", 1, 1, "R;B800;", "S;Z;", width=22)

        # --- CONSOLA ---
        frame_console = tk.Frame(root, bg="#263238", height=80)
        frame_console.pack(fill="x", side="bottom")
        self.console = tk.Text(frame_console, height=5, bg="#263238", fg="#00E676", font=("Consolas", 9), bd=0)
        self.console.pack(fill="both", padx=10, pady=5)
        self.root.after(100, self.update_logs)

        # Iniciar en marcha 2
        self.set_velocidad_manual(1)

        # --- EVENTOS DE TECLADO ---
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)

    def crear_boton_tactil(self, parent, text, r, c, press, release=None, width=15):
        b = BotonTactil(parent, bg_normal=self.C_BTN_MAIN, bg_hover=self.C_BTN_HOVER, 
                        on_press_cmd=press, on_release_cmd=release, 
                        send_func=self.enviar, text=text, width=width, height=2)
        b.grid(row=r, column=c, padx=8, pady=8)
        return b

    def set_velocidad_manual(self, index):
        if index < 0 or index > 2: return
        self.marcha_index = index
        self.actualizar_velocidad()

    def subir_marcha(self):
        if self.marcha_index < 2:
            self.marcha_index += 1
            self.actualizar_velocidad()
            
    def bajar_marcha(self):
        if self.marcha_index > 0:
            self.marcha_index -= 1
            self.actualizar_velocidad()

    def actualizar_velocidad(self):
        velocidad = self.velocidades_list[self.marcha_index]
        self.velocidad_actual = velocidad
        
        for btn in self.botones_marchas:
            btn.config(bg="#E0E0E0", fg="black")
        self.botones_marchas[self.marcha_index].config(bg=self.C_ACTIVO, fg="white")

        self.btn_avanzar.on_press_cmd = f"F{velocidad};"
        self.btn_retro.on_press_cmd = f"B{velocidad};"
        self.btn_qa.on_press_cmd = f"L;F{velocidad};"
        self.btn_ea.on_press_cmd = f"R;F{velocidad};"
        self.btn_za.on_press_cmd = f"L;B{velocidad};"
        self.btn_ca.on_press_cmd = f"R;B{velocidad};"
        
        self.log_queue.put(f"⚙️ Marcha: {velocidad}")

    # ==========================================================================
    # LÓGICA DE PROCESAMIENTO DE ESTADO 
    # ==========================================================================
    def procesar_movimiento(self):
        """
        Revisa TODAS las teclas presionadas y determina qué enviar.
        Esto evita conflictos (ej: apretar W y S a la vez) y suaviza el movimiento.
        """
        keys = self.keys_pressed
        v = self.velocidad_actual
        
        # 1. Determinar Tracción (Adelante/Atras/Stop)
        cmd_traccion = "S;" # Por defecto Stop
        
        if 'w' in keys and 's' not in keys:
            cmd_traccion = f"F{v};"
            self.btn_avanzar.simular_press()
            self.btn_retro.simular_release()
        elif 's' in keys and 'w' not in keys:
            cmd_traccion = f"B{v};"
            self.btn_retro.simular_press()
            self.btn_avanzar.simular_release()
        else:
            # Si ninguna o ambas están presionadas -> Stop
            self.btn_avanzar.simular_release()
            self.btn_retro.simular_release()

        # 2. Determinar Dirección (Izq/Der/Centro)
        cmd_direccion = "Z;" # Por defecto Centro
        
        if 'a' in keys and 'd' not in keys:
            cmd_direccion = "L;"
            self.btn_izq.simular_press()
            self.btn_der.simular_release()
        elif 'd' in keys and 'a' not in keys:
            cmd_direccion = "R;"
            self.btn_der.simular_press()
            self.btn_izq.simular_release()
        else:
            self.btn_izq.simular_release()
            self.btn_der.simular_release()

        # --- CASOS ESPECIALES (Q/E/Z/C) ---
        # Estos sobrescriben la lógica estándar si están presionados
        if 'q' in keys: 
            cmd_traccion = f"F{v};"
            cmd_direccion = "L;"
            self.btn_qa.simular_press()
        else: self.btn_qa.simular_release()
            
        if 'e' in keys:
            cmd_traccion = f"F{v};"
            cmd_direccion = "R;"
            self.btn_ea.simular_press()
        else: self.btn_ea.simular_release()
        
        if 'z' in keys:
            cmd_traccion = f"B{v};"
            cmd_direccion = "L;"
            self.btn_za.simular_press()
        else: self.btn_za.simular_release()
            
        if 'c' in keys:
            cmd_traccion = f"B{v};"
            cmd_direccion = "R;"
            self.btn_ca.simular_press()
        else: self.btn_ca.simular_release()
        
        if 'space' in keys:
            self.enviar("H;")
            self.btn_bocina.simular_press()
        else:
            self.btn_bocina.simular_release()

        # 3. ENVIAR SOLO SI CAMBIÓ EL ESTADO (Anti-Spam)
        if cmd_traccion != self.last_traccion:
            self.enviar(cmd_traccion)
            self.last_traccion = cmd_traccion
            
        if cmd_direccion != self.last_direccion:
            self.enviar(cmd_direccion)
            self.last_direccion = cmd_direccion

    # --- LÓGICA DEL TECLADO ---
    def on_key_press(self, event):
        key = event.keysym.lower()
        
        # Marchas
        if 'shift' in key: self.subir_marcha(); return
        elif 'control' in key: self.bajar_marcha(); return
            
        if key in self.keys_pressed: return 
        self.keys_pressed.add(key)
        self.procesar_movimiento() # Recalcular estado

    def on_key_release(self, event):
        key = event.keysym.lower()
        if 'shift' in key or 'control' in key: return

        if key in self.keys_pressed:
            self.keys_pressed.remove(key)
            self.procesar_movimiento() # Recalcular estado

    def enviar(self, cmd):
        if self.worker: self.worker.send(cmd)
        else: self.log_queue.put(f"Simulado: {cmd}")

    def iniciar_conexion(self):
        if self.worker and self.worker.is_alive(): return
        self.btn_connect.config(text="...", state="disabled")
        self.worker = WorkerBluetooth(self.log_queue, self.actualizar_estado)
        self.worker.start()

    def actualizar_estado(self, txt, col):
        self.root.after(0, lambda: self._upd(txt, col))

    def _upd(self, txt, col):
        self.lbl_status.config(text=txt, bg=col, fg="white" if col!="#FFFF00" else "black")
        if "ONLINE" in txt: self.btn_connect.config(text="CONECTADO", bg="#4CAF50")

    def update_logs(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                self.console.insert("end", f"> {msg}\n")
                self.console.see("end")
        except Empty: pass
        self.root.after(100, self.update_logs)

    def start_move(self, e): self._drag_data["x"] = e.x; self._drag_data["y"] = e.y
    def stop_move(self, e): self._drag_data["x"] = None; self._drag_data["y"] = None
    def do_move(self, e):
        dx = e.x - self._drag_data["x"]
        dy = e.y - self._drag_data["y"]
        self.root.geometry(f"+{self.root.winfo_x() + dx}+{self.root.winfo_y() + dy}")
    def cerrar_app(self):
        os._exit(0)

if __name__ == "__main__":
    root = tk.Tk()
    app = RobotInterface(root)
    root.mainloop()