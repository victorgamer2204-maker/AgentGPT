# -*- coding: utf-8 -*-
"""
Robô Humanoide Autônomo Geral - Controlador Principal em Python
Desenvolvido para execução via Pydroid 3 em tablets Android conectados ao Arduino Nano por USB OTG.

Este script unifica:
  - Interface Gráfica interativa de configuração manual e Expressão Facial do Robô (Olhos virtuais)
  - Comunicação serial robusta bidirecional com suporte a Simulação Inteligente (caso sem cabo físico)
  - Visão Computacional (OpenCV) para rastreamento de rostos e cores
  - Inteligência Artificial Avançada via API Google Gemini
  - Aprendizado por Reforço (Q-Learning) para desvio autônomo de obstáculos com tabela persistente JSON
  - Síntese de fala e entrada por áudio adaptadas para dispositivos Android / Pydroid 3
"""

import os
import sys
import time
import json
import random
import threading
import math
import tkinter as tk
from tkinter import ttk, messagebox

# --- CONFIGURAÇÃO DE SEGURANÇA E FALLBACKS PARA PYDROID 3 ---
# Tenta importar pacotes opcionais/necessários e configura simuladores se falhar
try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False

# Fallback para Voz (TTS/STT)
try:
    import speech_recognition as sr
    HAS_SR = True
except ImportError:
    HAS_SR = False

try:
    from gtts import gTTS
    import pygame
    HAS_GTTS = True
except ImportError:
    try:
        import pyttsx3
        HAS_PYTTSX3 = True
    except ImportError:
        HAS_GTTS = False
        HAS_PYTTSX3 = False


# ==========================================
# 1. GERENCIADOR DE COMUNICAÇÃO SERIAL (COM SIMULADOR)
# ==========================================
class RobotSerial:
    def __init__(self, port="COM3", baudrate=115200, use_simulation=True, on_distance_recv=None):
        self.port = port
        self.baudrate = baudrate
        self.use_simulation = use_simulation
        self.on_distance_recv = on_distance_recv
        self.ser = None
        self.is_connected = False
        self.running = False
        self.read_thread = None
        self.simulated_distance = 150 # Distância inicial simulada em cm
        self.servo_angles = {0: 90, 1: 90, 2: 90, 3: 90, 4: 45, 5: 90}

    def connect(self):
        if self.use_simulation:
            print("[Serial] Iniciando em Modo de Simulação.")
            self.is_connected = True
            self.running = True
            self.read_thread = threading.Thread(target=self._simulation_loop, daemon=True)
            self.read_thread.start()
            return True

        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
            self.is_connected = True
            self.running = True
            self.read_thread = threading.Thread(target=self._read_loop, daemon=True)
            self.read_thread.start()
            print(f"[Serial] Conectado com sucesso na porta {self.port}")
            return True
        except Exception as e:
            print(f"[Serial] Erro ao conectar na porta {self.port}: {e}")
            self.is_connected = False
            return False

    def disconnect(self):
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.is_connected = False
        print("[Serial] Desconectado.")

    def send_servo_command(self, servo_id, angle):
        """Envia comando para mover servo específico: 'S <servo_id> <angulo>\n'"""
        angle = max(0, min(180, angle))
        self.servo_angles[servo_id] = angle
        command = f"S {servo_id} {angle}\n"

        if self.use_simulation:
            print(f"[Serial Simulado Send] {command.strip()}")
            return

        if self.is_connected and self.ser:
            try:
                self.ser.write(command.encode('utf-8'))
            except Exception as e:
                print(f"[Serial] Erro ao enviar comando: {e}")

    def send_ping(self):
        if self.is_connected:
            if self.use_simulation:
                print("[Serial Simulado Send] PING")
            else:
                try:
                    self.ser.write(b"PING\n")
                except Exception as e:
                    print(f"[Serial] Erro ao enviar PING: {e}")

    def _read_loop(self):
        """Loop de leitura da porta serial física."""
        buffer = ""
        while self.running and self.ser and self.ser.is_open:
            try:
                if self.ser.in_waiting > 0:
                    data = self.ser.read(self.ser.in_waiting).decode('utf-8', errors='ignore')
                    buffer += data
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        self._handle_serial_line(line.strip())
                time.sleep(0.01)
            except Exception as e:
                print(f"[Serial Read Loop Error] {e}")
                break

    def _simulation_loop(self):
        """Simulador de comportamento do robô para quando não há Arduino conectado."""
        while self.running:
            # Flutua a distância simulada com base no movimento do servo de desvio (servo ID 5)
            # Se a base estiver virada para longe do obstáculo, a distância aumenta.
            base_angle = self.servo_angles.get(5, 90)

            # Simula ruído e mudança na distância com base na direção base
            angle_diff = abs(90 - base_angle)
            if angle_diff > 20:
                self.simulated_distance += random.randint(2, 8) # Afasta-se do obstáculo
            else:
                self.simulated_distance -= random.randint(1, 5) # Aproxima-se do obstáculo

            # Limites saudáveis de simulação
            if self.simulated_distance < 5:
                self.simulated_distance = 5
            elif self.simulated_distance > 300:
                self.simulated_distance = 150

            line = f"D:{int(self.simulated_distance)}"
            self._handle_serial_line(line)
            time.sleep(0.5)

    def _handle_serial_line(self, line):
        if not line:
            return

        # Se for dado de distância do ultrassônico
        if line.startswith("D:"):
            try:
                dist = int(line.split(":")[1])
                if self.on_distance_recv:
                    self.on_distance_recv(dist)
            except Exception:
                pass
        elif line.startswith("ACK S "):
            print(f"[Serial ACK] {line}")
        elif line == "PONG":
            print("[Serial] Pong Recebido!")
        elif line == "ROBOT_READY":
            print("[Serial] Arduino pronto e rodando!")


# ==========================================
# 2. INTERFACE GRÁFICA TKINTER (CARA DO ROBÔ + MANUAL)
# ==========================================
class HumanoidRobotApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Humanoid Robot Controller")
        self.root.geometry("800x600")

        # Instância da comunicação serial (padrão: Simulação Ativa)
        self.robot_serial = RobotSerial(use_simulation=True, on_distance_recv=self.update_ultrasonic_data)

        # Variáveis de monitoramento do robô
        self.distance = 100
        self.servo_positions = {0: 90, 1: 90, 2: 90, 3: 90, 4: 45, 5: 90}

        # Configurar estrutura de abas
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)

        self.tab_face = ttk.Frame(self.notebook)
        self.tab_control = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_face, text="🤖 Rosto Interativo")
        self.notebook.add(self.tab_control, text="⚙️ Configurações & Manual")

        self.build_face_tab()
        self.build_control_tab()

        # Inicializa a conexão serial padrão
        self.robot_serial.connect()

        # Inicia loop de piscar de olhos e atualizações visuais do rosto
        self.blink_eyes_loop()

    def build_face_tab(self):
        """Cria o Canvas do rosto do robô (olhos interativos e painel rápido de status)."""
        # Canvas preto para simular a tela do tablet como rosto
        self.canvas = tk.Canvas(self.tab_face, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Inicializa o desenho dos olhos virtuais
        self.eye_state = "normal" # normal, blinking, happy, angry
        self.draw_eyes()

        # Rodapé de status rápido sobreposto no Canvas
        self.status_label = tk.Label(
            self.tab_face,
            text="Distância: -- cm | Estado: Autônomo Geral | Conexão: Simulação",
            bg="black",
            fg="#00FF00",
            font=("Consolas", 12)
        )
        self.status_label.pack(side="bottom", fill="x")

    def build_control_tab(self):
        """Cria controles manuais de hardware, conexão serial e configurações."""
        main_frame = ttk.Frame(self.tab_control, padding="10")
        main_frame.pack(fill="both", expand=True)

        # --- Conexão Serial ---
        serial_lf = ttk.LabelFrame(main_frame, text="Conexão Serial USB OTG (Arduino Nano)", padding="10")
        serial_lf.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5, padx=5)

        ttk.Label(serial_lf, text="Porta Serial:").grid(row=0, column=0, sticky="w")
        self.port_var = tk.StringVar(value="/dev/ttyUSB0" if os.name != 'nt' else "COM3")
        self.port_entry = ttk.Entry(serial_lf, textvariable=self.port_var, width=15)
        self.port_entry.grid(row=0, column=1, sticky="w", padx=5)

        self.sim_var = tk.BooleanVar(value=True)
        self.sim_check = ttk.Checkbutton(serial_lf, text="Modo Simulação (sem hardware)", variable=self.sim_var, command=self.toggle_simulation_mode)
        self.sim_check.grid(row=0, column=2, sticky="w", padx=10)

        self.btn_connect = ttk.Button(serial_lf, text="Conectar", command=self.handle_serial_connect)
        self.btn_connect.grid(row=0, column=3, padx=5)

        # --- Controle Manual de Servomotores ---
        servos_lf = ttk.LabelFrame(main_frame, text="Controle Manual dos Servomotores", padding="10")
        servos_lf.grid(row=1, column=0, sticky="nsew", pady=5, padx=5)

        # Sliders para cada servo do robô
        self.servo_sliders = {}
        servo_names = {
            0: "Olhar Horiz (Pan)",
            1: "Olhar Vert (Tilt)",
            2: "Braço Esquerdo",
            3: "Braço Direito",
            4: "Garra (Pegar)",
            5: "Base (Desviar)"
        }

        for idx, (servo_id, name) in enumerate(servo_names.items()):
            ttk.Label(servos_lf, text=name).grid(row=idx, column=0, sticky="w", pady=2)

            # Determina ângulo padrão padrão
            default_angle = 45 if servo_id == 4 else 90

            slide = ttk.Scale(
                servos_lf,
                from_=0,
                to=180,
                value=default_angle,
                command=lambda val, s_id=servo_id: self.on_slider_move(s_id, val)
            )
            slide.grid(row=idx, column=1, sticky="ew", padx=10)

            lbl_val = ttk.Label(servos_lf, text=str(default_angle))
            lbl_val.grid(row=idx, column=2, sticky="w")

            self.servo_sliders[servo_id] = (slide, lbl_val)

        # --- Configurações da IA Gemini ---
        ai_lf = ttk.LabelFrame(main_frame, text="Configuração IA Google Gemini", padding="10")
        ai_lf.grid(row=1, column=1, sticky="nsew", pady=5, padx=5)

        ttk.Label(ai_lf, text="Gemini API Key:").grid(row=0, column=0, sticky="w")
        self.api_key_var = tk.StringVar(value=os.environ.get("GEMINI_API_KEY", ""))
        self.api_key_entry = ttk.Entry(ai_lf, textvariable=self.api_key_var, show="*", width=25)
        self.api_key_entry.grid(row=0, column=1, sticky="w", padx=5, pady=2)

        self.btn_save_key = ttk.Button(ai_lf, text="Salvar Chave", command=self.save_api_key)
        self.btn_save_key.grid(row=0, column=2, padx=5)

        # Chat Interativo Simulado de IA
        ttk.Label(ai_lf, text="Interagir com o Robô (Texto/Comando):").grid(row=1, column=0, columnspan=3, sticky="w", pady=(10, 2))
        self.chat_input = ttk.Entry(ai_lf, width=35)
        self.chat_input.grid(row=2, column=0, columnspan=2, sticky="ew", padx=2)

        self.btn_send_chat = ttk.Button(ai_lf, text="Falar", command=self.handle_chat_input)
        self.btn_send_chat.grid(row=2, column=2, padx=2)

        self.chat_output = tk.Text(ai_lf, height=8, width=40, font=("Consolas", 9), wrap="word")
        self.chat_output.grid(row=3, column=0, columnspan=3, pady=5, sticky="nsew")

        # Layout weights
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)

    def draw_eyes(self):
        """Desenha ou redesenha os olhos interativos no canvas com base no estado atual."""
        self.canvas.delete("all")

        # Tamanho do Canvas dinâmico
        width = self.canvas.winfo_width() if self.canvas.winfo_width() > 1 else 800
        height = self.canvas.winfo_height() if self.canvas.winfo_height() > 1 else 500

        # Coordenadas dos centros dos olhos
        left_eye_center = (width * 0.35, height * 0.45)
        right_eye_center = (width * 0.65, height * 0.45)

        eye_radius = min(width, height) * 0.12
        pupil_radius = eye_radius * 0.5

        # Cor de destaque futurista (Ciano Neon)
        eye_color = "#00FFFF"
        pupil_color = "#005577"

        # Se for estado de desvio ou perigo (muito perto do obstáculo), pisca em vermelho
        if self.distance < 30:
            eye_color = "#FF0055"
            pupil_color = "#550011"

        if self.eye_state == "normal":
            # Olho Esquerdo
            self.canvas.create_oval(
                left_eye_center[0] - eye_radius, left_eye_center[1] - eye_radius,
                left_eye_center[0] + eye_radius, left_eye_center[1] + eye_radius,
                fill=eye_color, outline=eye_color, width=3
            )
            self.canvas.create_oval(
                left_eye_center[0] - pupil_radius, left_eye_center[1] - pupil_radius,
                left_eye_center[0] + pupil_radius, left_eye_center[1] + pupil_radius,
                fill=pupil_color, outline=""
            )
            # Olho Direito
            self.canvas.create_oval(
                right_eye_center[0] - eye_radius, right_eye_center[1] - eye_radius,
                right_eye_center[0] + eye_radius, right_eye_center[1] + eye_radius,
                fill=eye_color, outline=eye_color, width=3
            )
            self.canvas.create_oval(
                right_eye_center[0] - pupil_radius, right_eye_center[1] - pupil_radius,
                right_eye_center[0] + pupil_radius, right_eye_center[1] + pupil_radius,
                fill=pupil_color, outline=""
            )

        elif self.eye_state == "blinking":
            # Apenas linhas horizontais representando olhos fechados
            self.canvas.create_line(
                left_eye_center[0] - eye_radius, left_eye_center[1],
                left_eye_center[0] + eye_radius, left_eye_center[1],
                fill=eye_color, width=12, capstyle="round"
            )
            self.canvas.create_line(
                right_eye_center[0] - eye_radius, right_eye_center[1],
                right_eye_center[0] + eye_radius, right_eye_center[1],
                fill=eye_color, width=12, capstyle="round"
            )

        elif self.eye_state == "happy":
            # Olhos em formato de arco/arco-íris sorridentes
            self.canvas.create_arc(
                left_eye_center[0] - eye_radius, left_eye_center[1] - eye_radius,
                left_eye_center[0] + eye_radius, left_eye_center[1] + eye_radius,
                start=0, extent=180, fill=eye_color, outline=eye_color
            )
            self.canvas.create_arc(
                right_eye_center[0] - eye_radius, right_eye_center[1] - eye_radius,
                right_eye_center[0] + eye_radius, right_eye_center[1] + eye_radius,
                start=0, extent=180, fill=eye_color, outline=eye_color
            )

        elif self.eye_state == "angry":
            # Olhos estreitados e inclinados
            self.canvas.create_polygon(
                left_eye_center[0] - eye_radius, left_eye_center[1] - eye_radius * 0.5,
                left_eye_center[0] + eye_radius, left_eye_center[1] - eye_radius,
                left_eye_center[0] + eye_radius, left_eye_center[1] + eye_radius * 0.5,
                left_eye_center[0] - eye_radius, left_eye_center[1] + eye_radius,
                fill=eye_color
            )
            self.canvas.create_polygon(
                right_eye_center[0] - eye_radius, right_eye_center[1] - eye_radius,
                right_eye_center[0] + eye_radius, right_eye_center[1] - eye_radius * 0.5,
                right_eye_center[0] + eye_radius, right_eye_center[1] + eye_radius,
                right_eye_center[0] - eye_radius, right_eye_center[1] + eye_radius * 0.5,
                fill=eye_color
            )

    def blink_eyes_loop(self):
        """Simula comportamento autônomo natural de piscar de olhos e variação de humor."""
        # Altera para estado piscando de forma aleatória e rápida
        if self.eye_state == "normal" and random.random() < 0.2:
            self.eye_state = "blinking"
            self.draw_eyes()
            self.root.after(150, self.restore_eye_state)
        else:
            self.draw_eyes()

        # Agenda o próximo ciclo de piscadas
        self.root.after(random.randint(1500, 4000), self.blink_eyes_loop)

    def restore_eye_state(self):
        self.eye_state = "normal"
        self.draw_eyes()

    def toggle_simulation_mode(self):
        # Desconecta se já estiver rodando
        self.robot_serial.disconnect()

        # Conecta no novo modo
        self.robot_serial.use_simulation = self.sim_var.get()
        self.robot_serial.port = self.port_var.get()
        self.robot_serial.connect()

        conn_text = "Simulação" if self.robot_serial.use_simulation else f"Arduino ({self.port_var.get()})"
        self.status_label.config(text=f"Distância: {self.distance} cm | Estado: Autônomo Geral | Conexão: {conn_text}")

    def handle_serial_connect(self):
        self.robot_serial.disconnect()
        self.robot_serial.use_simulation = self.sim_var.get()
        self.robot_serial.port = self.port_var.get()

        if self.robot_serial.connect():
            conn_text = "Simulação" if self.robot_serial.use_simulation else f"Arduino ({self.port_var.get()})"
            messagebox.showinfo("Sucesso", f"Conectado com sucesso no modo: {conn_text}")
            self.status_label.config(text=f"Distância: {self.distance} cm | Estado: Autônomo Geral | Conexão: {conn_text}")
        else:
            messagebox.showerror("Erro", "Falha ao conectar. Verifique a porta ou use o Modo Simulação.")

    def on_slider_move(self, servo_id, value):
        angle = int(float(value))
        # Atualiza label do valor do servo
        if servo_id in self.servo_sliders:
            self.servo_sliders[servo_id][1].config(text=str(angle))

        # Envia comando via serial
        self.robot_serial.send_servo_command(servo_id, angle)
        self.servo_positions[servo_id] = angle

    def update_ultrasonic_data(self, distance):
        """Recebe o dado lido e atualiza a UI e os sistemas."""
        self.distance = distance
        conn_text = "Simulação" if self.robot_serial.use_simulation else f"Arduino ({self.port_var.get()})"
        self.status_label.config(text=f"Distância: {self.distance} cm | Estado: Autônomo Geral | Conexão: {conn_text}")

        # Altera o visual do rosto dinamicamente caso encontre um obstáculo próximo
        if self.distance < 30:
            if self.eye_state != "angry":
                self.eye_state = "angry"
                self.draw_eyes()
        else:
            if self.eye_state == "angry":
                self.eye_state = "normal"
                self.draw_eyes()

    def save_api_key(self):
        key = self.api_key_var.get().strip()
        os.environ["GEMINI_API_KEY"] = key
        messagebox.showinfo("IA Gemini", "Chave de API salva com sucesso no ambiente!")

    def log_chat(self, sender, text):
        self.chat_output.insert(tk.END, f"{sender}: {text}\n\n")
        self.chat_output.see(tk.END)

    def handle_chat_input(self):
        text = self.chat_input.get().strip()
        if not text:
            return

        self.log_chat("Você", text)
        self.chat_input.delete(0, tk.END)

        # Cria uma thread secundária para não travar a interface gráfica enquanto a IA processa
        threading.Thread(target=self.process_chat_with_gemini, args=(text,), daemon=True).start()

    def process_chat_with_gemini(self, message):
        """Processa o texto via Gemini API com fallback inteligente de regras do robô."""
        response_text = ""
        api_key = self.api_key_var.get().strip() or os.environ.get("GEMINI_API_KEY", "")

        if HAS_GEMINI and api_key:
            try:
                genai.configure(api_key=api_key)
                # Modelo generativo clássico leve ideal para dispositivos móveis
                model = genai.GenerativeModel('gemini-pro')
                prompt = f"Você é a mente de um robô humanoide autônomo e interativo chamado 'Nano-Bot'. Responda de forma curta, prestativa e carismática em português. Pergunta: {message}"
                response = model.generate_content(prompt)
                response_text = response.text
            except Exception as e:
                response_text = f"Tive um problema ao processar meu cérebro Gemini ({e}). Mas como robô inteligente, posso te responder offline!"

        # Regras locais / Fallback de resposta offline caso sem API do Gemini ou erro
        if not response_text:
            msg_lower = message.lower()
            if "olha" in msg_lower or "olhar" in msg_lower:
                response_text = "Estou ajustando meus sensores para focar a visão em você!"
                self.on_slider_move(0, 90) # Pan centralizado
                self.on_slider_move(1, 100) # Tilt levemente elevado
            elif "pega" in msg_lower or "braço" in msg_lower:
                response_text = "Movendo meus braços mecânicos e fechando a garra para segurar o objeto."
                self.on_slider_move(2, 130) # Braço esquerdo levanta
                self.on_slider_move(3, 130) # Braço direito levanta
                self.on_slider_move(4, 150) # Fecha a garra
            elif "desvia" in msg_lower or "obstáculo" in msg_lower:
                response_text = "Girando minha base para desviar de obstáculos e recalcular a rota autônoma."
                self.on_slider_move(5, 45) # Gira base para desviar
            else:
                response_text = "Entendido! Como um robô humanoide, estou sempre aprendendo e pronto para ajudar."

        # Atualiza a UI e faz a síntese de fala
        self.root.after(0, lambda: self.log_chat("Robô", response_text))
        self.eye_state = "happy"
        self.root.after(0, self.draw_eyes)
        self.root.after(1500, self.restore_eye_state)

        # Executa síntese de voz
        speak_text(response_text)


# ==========================================
# 3. INTERAÇÃO POR VOZ ADAPTADA (TTS/STT)
# ==========================================
def speak_text(text):
    """Função de Síntese de Fala (Text-To-Speech) com múltiplos fallbacks de bibliotecas."""
    print(f"[Voz do Robô]: {text}")

    def run_tts():
        if HAS_GTTS:
            try:
                # Gera arquivo mp3 e o reproduz via pygame
                tts = gTTS(text=text, lang='pt', slow=False)
                tts.save("voice_output.mp3")
                pygame.mixer.init()
                pygame.mixer.music.load("voice_output.mp3")
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.1)
                pygame.mixer.music.unload()
                os.remove("voice_output.mp3")
                return
            except Exception as e:
                print(f"[TTS gTTS Error] Falha de internet ou salvamento: {e}. Tentando fallback local.")

        if HAS_PYTTSX3:
            try:
                engine = pyttsx3.init()
                engine.setProperty('rate', 160)
                engine.say(text)
                engine.runAndWait()
                return
            except Exception as e:
                print(f"[TTS pyttsx3 Error] {e}")

        # Fallback para Android Pydroid usando o sistema Android via Termux se disponível
        try:
            os.system(f"termux-tts-speak '{text}'")
        except Exception:
            pass

    # Executa em thread para evitar gargalos na interface e movimentos
    threading.Thread(target=run_tts, daemon=True).start()


# ==========================================
# 4. APRENDIZADO POR REFORÇO (Q-LEARNING PERSISTENTE)
# ==========================================
class RobotQLearning:
    def __init__(self, filepath="q_table.json", learning_rate=0.2, discount_factor=0.9, epsilon=0.3):
        self.filepath = filepath
        self.lr = learning_rate
        self.gamma = discount_factor
        self.epsilon = epsilon

        # Ações do robô para navegação e desvio
        # 0 = Seguir em frente (Base 90)
        # 1 = Girar Esquerda (Base 45)
        # 2 = Girar Direita (Base 135)
        self.actions = [0, 1, 2]

        # Estados mapeados por intervalos de distância do sensor HC-SR04:
        # "perto" (< 30 cm)
        # "medio" (30 cm a 80 cm)
        # "longe" (> 80 cm)
        self.states = ["perto", "medio", "longe"]
        self.q_table = self.load_q_table()

    def load_q_table(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r') as f:
                    print("[Q-Learning] Tabela Q carregada com sucesso do arquivo persistente.")
                    return json.load(f)
            except Exception as e:
                print(f"[Q-Learning] Erro ao ler {self.filepath}, criando nova tabela. {e}")

        # Cria tabela Q padrão zerada
        q_tab = {}
        for state in self.states:
            q_tab[state] = {str(action): 0.0 for action in self.actions}
        return q_tab

    def save_q_table(self):
        try:
            with open(self.filepath, 'w') as f:
                json.dump(self.q_table, f, indent=4)
                print("[Q-Learning] Tabela Q persistida localmente com sucesso.")
        except Exception as e:
            print(f"[Q-Learning] Falha ao persistir tabela Q: {e}")

    def get_state(self, distance):
        if distance < 30:
            return "perto"
        elif distance <= 80:
            return "medio"
        else:
            return "longe"

    def choose_action(self, state):
        """Estratégia Epsilon-Greedy para escolha de ação inteligente."""
        if random.random() < self.epsilon:
            # Exploração
            return random.choice(self.actions)
        else:
            # Explotação (escolhe melhor ação baseada na recompensa esperada)
            state_actions = self.q_table[state]
            best_action = max(state_actions, key=state_actions.get)
            return int(best_action)

    def learn(self, state, action, reward, next_state):
        """Atualização da fórmula clássica de Q-Learning."""
        old_value = self.q_table[state][str(action)]
        next_max = max(self.q_table[next_state].values())

        # Fórmula de Bellman simplificada
        new_value = old_value + self.lr * (reward + self.gamma * next_max - old_value)
        self.q_table[state][str(action)] = round(new_value, 4)

        # Salva o progresso
        self.save_q_table()


# ==========================================
# 5. VISÃO COMPUTACIONAL (OPENCV)
# ==========================================
class RobotVision:
    def __init__(self, camera_index=0, on_target_detected=None):
        self.camera_index = camera_index
        self.on_target_detected = on_target_detected
        self.cap = None
        self.running = False
        self.thread = None

    def start_capture(self):
        if not HAS_OPENCV:
            print("[Vision] OpenCV não está instalado. Simulação de visão ativa.")
            return False

        self.running = True
        self.thread = threading.Thread(target=self._vision_loop, daemon=True)
        self.thread.start()
        print(f"[Vision] Captura de câmera {self.camera_index} iniciada em segundo plano.")
        return True

    def stop_capture(self):
        self.running = False
        if self.cap:
            self.cap.release()

    def _vision_loop(self):
        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            print(f"[Vision] Erro ao abrir câmera {self.camera_index}. Câmera desabilitada.")
            return

        while self.running:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            # Inverte horizontalmente para efeito espelho natural no tablet
            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape

            # --- Rastreamento Simples por Filtro de Cor (ex: Cor Vermelha de um objeto) ---
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            # Intervalo de vermelho
            lower_red1 = np.array([0, 120, 70])
            upper_red1 = np.array([10, 255, 255])
            lower_red2 = np.array([170, 120, 70])
            upper_red2 = np.array([180, 255, 255])

            mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
            mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
            mask = mask1 + mask2

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                # Seleciona o maior objeto vermelho encontrado
                largest_contour = max(contours, key=cv2.contourArea)
                if cv2.contourArea(largest_contour) > 500:
                    M = cv2.moments(largest_contour)
                    if M["m00"] > 0:
                        cX = int(M["m10"] / M["m00"])
                        cY = int(M["m01"] / M["m00"])

                        # Normaliza as posições de -1.0 a 1.0 em relação ao centro da imagem
                        target_x = (cX - (w / 2)) / (w / 2)
                        target_y = ((h / 2) - cY) / (h / 2)

                        if self.on_target_detected:
                            # Retorna o offset do alvo para que o pan/tilt se mova
                            self.on_target_detected(target_x, target_y)

            # Pequeno intervalo para não sobrecarregar CPU no Pydroid
            time.sleep(0.1)


# ==========================================
# 6. UNIFICAÇÃO DA LÓGICA AUTÔNOMA DO ROBÔ
# ==========================================
class AutonomousBrain:
    def __init__(self, app_ui):
        self.ui = app_ui
        self.q_learn = RobotQLearning()
        self.vision = RobotVision(on_target_detected=self.aim_gaze_at_target)

        # Inicia loop autônomo de tomada de decisão (Q-Learning)
        self.running = True
        self.decision_thread = threading.Thread(target=self.autonomous_decision_loop, daemon=True)
        self.decision_thread.start()

        # Inicia visão computacional
        self.vision.start_capture()

    def aim_gaze_at_target(self, target_x, target_y):
        """Ajusta os servos de Pan/Tilt (Olhar) do Arduino com base na visão do OpenCV."""
        # Se o alvo está à esquerda (target_x < -0.2), move o Pan (servo 0) para a esquerda (aumenta o ângulo)
        # Se o alvo está à direita (target_x > 0.2), move o Pan para a direita (diminui o ângulo)
        current_pan = self.ui.servo_positions.get(0, 90)
        current_tilt = self.ui.servo_positions.get(1, 90)

        # Sensibilidade de movimento dos servos
        step = 5

        if target_x < -0.15:
            new_pan = min(180, current_pan + step)
        elif target_x > 0.15:
            new_pan = max(0, current_pan - step)
        else:
            new_pan = current_pan

        if target_y < -0.15:
            new_tilt = max(0, current_tilt - step)
        elif target_y > 0.15:
            new_tilt = min(180, current_tilt + step)
        else:
            new_tilt = current_tilt

        if new_pan != current_pan or new_tilt != current_tilt:
            self.ui.root.after(0, lambda: self.ui.on_slider_move(0, new_pan))
            self.ui.root.after(0, lambda: self.ui.on_slider_move(1, new_tilt))

    def autonomous_decision_loop(self):
        """Loop que executa ações de desvio e aprendizado por reforço periodicamente."""
        print("[Brain] Loop autônomo iniciado.")

        while self.running:
            # Lê o estado de proximidade atual através do sensor ultrassônico
            current_dist = self.ui.distance
            state = self.q_learn.get_state(current_dist)

            # Escolhe ação baseada na política de exploração/explotação
            action = self.q_learn.choose_action(state)

            # Executa a ação fisicamente nos servos
            # Ação 0: Seguir reto (Base em 90 graus)
            # Ação 1: Desviar à esquerda (Base em 45 graus)
            # Ação 2: Desviar à direita (Base em 135 graus)
            if action == 0:
                self.ui.root.after(0, lambda: self.ui.on_slider_move(5, 90))
            elif action == 1:
                self.ui.root.after(0, lambda: self.ui.on_slider_move(5, 45))
            elif action == 2:
                self.ui.root.after(0, lambda: self.ui.on_slider_move(5, 135))

            # Aguarda o efeito físico do movimento se consolidar
            time.sleep(1.0)

            # Coleta o novo estado e calcula a recompensa (Reward)
            next_dist = self.ui.distance
            next_state = self.q_learn.get_state(next_dist)

            # Função de Recompensa (Reward Model):
            # Se colidiu/muito perto (< 30cm) -> Penalidade severa (-15)
            # Se manteve ou aumentou a distância segura (> 80cm) -> Recompensa (+10)
            # Se está em nível intermediário e se afastou -> Recompensa moderada (+5)
            if next_dist < 30:
                reward = -15
            elif next_dist > current_dist:
                reward = 10
            else:
                reward = -5 if next_dist < 80 else 2

            # Executa aprendizado atualizando a Tabela Q
            self.q_learn.learn(state, action, reward, next_state)

            # Delay antes da próxima tomada de decisão inteligente
            time.sleep(1.0)


# ==========================================
# MAIN EXECUTION ENTRY POINT
# ==========================================
if __name__ == "__main__":
    # Garante inicialização limpa do Mixer de som do Pygame se disponível
    if HAS_GTTS:
        try:
            pygame.mixer.init()
        except Exception:
            pass

    # Cria janela Tkinter principal do Tablet
    root = tk.Tk()

    # Instancia o aplicativo
    app = HumanoidRobotApp(root)

    # Inicializa o cérebro autônomo (unifica visão, q-learning, tomada de decisão)
    brain = AutonomousBrain(app)

    # Boas-vindas faladas
    speak_text("Olá! Eu sou o Nano-Bot, seu robô autônomo. Estou pronto para interagir e aprender com o tempo.")

    # Executa interface gráfica principal
    try:
        root.mainloop()
    finally:
        # Garante finalização saudável das threads em segundo plano ao fechar o app
        brain.running = False
        brain.vision.stop_capture()
        app.robot_serial.disconnect()
        print("[System] Sistema do Robô finalizado com sucesso.")
