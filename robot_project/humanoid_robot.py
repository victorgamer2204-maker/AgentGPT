"""
Controlador Principal para Robô Humanoide Autônomo
Integrações:
 - Q-Learning (Aprendizado por Reforço com persistência em JSON)
 - Visão Computacional (OpenCV para detecção e rastreamento)
 - Inteligência Artificial de Voz/Linguagem (API Google Gemini com fallback)
 - Interface de Comunicação Serial USB-OTG para Arduino Nano
"""

import json
import math
import os
import random
import time
from typing import Tuple, Dict, Any, Optional

# Tenta importar OpenCV e Serial (com fallbacks para simulação/mock caso esteja sem câmera/hardware físico)
try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

try:
    import serial
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço baseado em Q-Learning.
    Mantém uma memória persistente (q_table.json) para que o robô aprenda com o tempo.
    """

    def __init__(
        self,
        actions: list,
        alpha: float = 0.2,
        gamma: float = 0.9,
        epsilon: float = 0.2,
        memory_file: str = "q_table.json"
    ):
        self.actions = actions
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (epsilon-greedy)
        self.memory_file = memory_file
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_memory()

    def get_state_key(self, distance_zone: str, target_detected: bool, target_pos: str) -> str:
        """Converte as percepções dos sensores e visão em um estado discreto."""
        return f"dist:{distance_zone}|target:{target_detected}|pos:{target_pos}"

    def get_q_value(self, state: str, action: str) -> float:
        """Retorna o Q-value para um par (estado, acao)."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}
        return self.q_table[state].get(action, 0.0)

    def choose_action(self, state: str) -> str:
        """Escolhe uma ação usando a política Epsilon-Greedy."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}

        if random.random() < self.epsilon:
            return random.choice(self.actions)
        else:
            # Pega a ação com maior Q-value
            state_actions = self.q_table[state]
            max_value = max(state_actions.values())
            best_actions = [a for a, v in state_actions.items() if v == max_value]
            return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a Q-table com a equação de Bellman."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.actions}

        current_q = self.q_table[state][action]
        max_next_q = max(self.q_table[next_state].values())

        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q
        self.save_memory()

    def save_memory(self):
        """Salva a Q-table em arquivo JSON para persistência."""
        try:
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[Q-Learning] Erro ao salvar memória: {e}")

    def load_memory(self):
        """Carrega a Q-table do arquivo JSON."""
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[Q-Learning] Memória carregada ({len(self.q_table)} estados).")
            except Exception as e:
                print(f"[Q-Learning] Erro ao carregar memória: {e}. Criando nova.")
                self.q_table = {}
        else:
            self.q_table = {}


class VisionModule:
    """
    Módulo de Visão Computacional com OpenCV.
    Processa imagens das câmeras do tablet Android (olhar/rastrear/pegar).
    """

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None
        self.face_cascade = None

    def initialize(self) -> bool:
        if not HAS_OPENCV:
            print("[Visão] OpenCV não está instalado. Modo de visão simulado ativo.")
            return False

        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            # Tenta carregar classificador Haar para rostos
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            if os.path.exists(cascade_path):
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            return self.cap.isOpened()
        except Exception as e:
            print(f"[Visão] Erro ao inicializar câmera: {e}")
            return False

    def process_frame(self) -> Tuple[bool, str, int]:
        """
        Captura frame e detecta alvos.
        Retorna: (target_detected, target_position_str, offset_x)
        target_position_str: 'LEFT', 'CENTER', 'RIGHT' ou 'NONE'
        """
        if not HAS_OPENCV or self.cap is None or not self.cap.isOpened():
            # Simulação para desenvolvimento
            return False, "NONE", 0

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return False, "NONE", 0

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        height, width = frame.shape[:2]
        center_x = width // 2

        if self.face_cascade is not None:
            faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
            if len(faces) > 0:
                (x, y, w, h) = faces[0]
                face_center_x = x + (w // 2)
                offset_x = face_center_x - center_x

                if offset_x < -50:
                    pos = "LEFT"
                elif offset_x > 50:
                    pos = "RIGHT"
                else:
                    pos = "CENTER"

                return True, pos, offset_x

        return False, "NONE", 0

    def release(self):
        if self.cap is not None:
            self.cap.release()


class GeminiVoiceModule:
    """
    Módulo de Voz e Interação Cognitiva usando a API Google Gemini.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = None

        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-pro")
                print("[Gemini] Conectado à API do Google Gemini.")
            except Exception as e:
                print(f"[Gemini] Falha ao conectar na API Gemini: {e}")

    def respond_to_user(self, prompt: str) -> str:
        """Gera resposta falada/textual interativa para o robô."""
        if self.model:
            try:
                response = self.model.generate_content(
                    f"Você é um robô humanoide autônomo e amigável. Responda sucintamente: {prompt}"
                )
                return response.text.strip()
            except Exception as e:
                return f"Processando: {prompt} (Erro API Gemini: {e})"
        return f"[Voz Robô] Entendido: {prompt}"


class SerialBridge:
    """
    Ponte de Comunicação Serial USB-OTG entre o Pydroid 3 e o Arduino Nano.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200):
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self.last_distance = 400.0  # cm

    def connect(self) -> bool:
        if not HAS_SERIAL:
            print("[Serial] PySerial não disponível. Modo de hardware emulador/mock ativado.")
            return False

        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=0.1)
            time.sleep(2)  # Aguarda reinicialização do Arduino
            print(f"[Serial] Conectado ao Arduino Nano em {self.port}.")
            return True
        except Exception as e:
            print(f"[Serial] Não foi possível abrir porta serial {self.port}: {e}. Ativando modo Mock.")
            return False

    def send_command(self, command: str):
        """Envia comando de texto via Serial para o Arduino."""
        cmd_str = f"{command}\n"
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(cmd_str.encode("utf-8"))
            except Exception as e:
                print(f"[Serial Erro Envio]: {e}")
        else:
            print(f"[Mock Serial Out]: {command}")

    def read_data(self) -> Optional[float]:
        """Lê o buffer serial procurando mensagens de telemetria como DIST:<valor>."""
        if self.ser and self.ser.is_open:
            try:
                while self.ser.in_waiting > 0:
                    line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if line.startswith("DIST:"):
                        try:
                            dist = float(line.split(":")[1])
                            self.last_distance = dist
                            return dist
                        except ValueError:
                            pass
            except Exception as e:
                print(f"[Serial Erro Leitura]: {e}")
        return None


class HumanoidRobotController:
    """
    Controlador Geral do Robô Humanoide.
    Orquestra Aprendizado por Reforço, Visão, Comunicação Serial e Interação de Voz.
    """

    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None):
        self.actions = [
            "FORWARD",      # Locomoção para frente
            "BACKWARD",     # Desvio para trás
            "LEFT",         # Girar/Desviar esquerda
            "RIGHT",        # Girar/Desviar direita
            "STOP",         # Parar
            "GRAB",         # Pegar objeto (garra)
            "RELEASE",      # Soltar objeto (garra)
            "LOOK_CENTER",  # Olhar centralizado
            "LOOK_LEFT",    # Olhar esquerda
            "LOOK_RIGHT"    # Olhar direita
        ]

        self.agent = QLearningAgent(actions=self.actions)
        self.vision = VisionModule()
        self.voice = GeminiVoiceModule(api_key=gemini_api_key)
        self.serial_bridge = SerialBridge(port=serial_port)

        self.current_distance = 100.0  # cm
        self.is_holding_object = False

    def get_distance_zone(self, distance_cm: float) -> str:
        """Categoriza a distância em zonas discretas para o Q-Learning."""
        if distance_cm <= 15.0:
            return "DANGER_CLOSE"
        elif distance_cm <= 35.0:
            return "GRAB_ZONE"
        elif distance_cm <= 80.0:
            return "NEAR"
        else:
            return "FAR"

    def calculate_reward(
        self,
        prev_dist: float,
        new_dist: float,
        action: str,
        target_detected: bool,
        distance_zone: str
    ) -> float:
        """Calcula a recompensa para o aprendizado por reforço."""
        reward = 0.0

        # Evitar colisões graves (Desvio)
        if distance_zone == "DANGER_CLOSE":
            if action in ["BACKWARD", "LEFT", "RIGHT"]:
                reward += 10.0  # Recompensa por desviar
            elif action == "FORWARD":
                reward -= 20.0  # Penalidade por colidir

        # Pega de objetos na zona apropriada
        if distance_zone == "GRAB_ZONE" and action == "GRAB":
            reward += 25.0  # Grande recompensa por pegar o objeto no momento certo

        # Rastrear e aproximar-se do alvo detectado pela visão
        if target_detected:
            if action == "FORWARD" and new_dist < prev_dist:
                reward += 5.0
            if action in ["LOOK_LEFT", "LOOK_RIGHT", "LOOK_CENTER"]:
                reward += 2.0

        return reward

    def step(self):
        """Executa um ciclo completo de percepção, decisão, ação e aprendizado."""
        # 1. Atualizar Sensores
        sensor_dist = self.serial_bridge.read_data()
        if sensor_dist is not None:
            self.current_distance = sensor_dist

        dist_zone = self.get_distance_zone(self.current_distance)

        # 2. Visão Computacional
        target_detected, target_pos, _ = self.vision.process_frame()

        # 3. Formar Estado Atual
        current_state = self.agent.get_state_key(dist_zone, target_detected, target_pos)

        # 4. Agente escolhe ação
        action = self.agent.choose_action(current_state)

        # 5. Executa Ação enviando comando Serial
        self.serial_bridge.send_command(f"MOVE:{action}")

        # Atualizar estado interno de manipulação se necessário
        if action == "GRAB":
            self.is_holding_object = True
        elif action == "RELEASE":
            self.is_holding_object = False

        # Simulando novo estado para computar recompensa
        new_dist = self.current_distance
        new_dist_zone = self.get_distance_zone(new_dist)
        next_state = self.agent.get_state_key(new_dist_zone, target_detected, target_pos)

        # 6. Aprendizado
        reward = self.calculate_reward(self.current_distance, new_dist, action, target_detected, dist_zone)
        self.agent.learn(current_state, action, reward, next_state)

        return {
            "state": current_state,
            "action": action,
            "reward": reward,
            "distance": self.current_distance
        }

    def speak_interaction(self, text: str) -> str:
        """Interação por voz/linguagem."""
        return self.voice.respond_to_user(text)


if __name__ == "__main__":
    print("Iniciando Robô Humanoide Autônomo...")
    robot = HumanoidRobotController()
    robot.vision.initialize()
    robot.serial_bridge.connect()

    # Loop de execução de teste por 5 ciclos
    for i in range(5):
        result = robot.step()
        print(f"Ciclo {i+1}: {result}")
        time.sleep(0.5)
