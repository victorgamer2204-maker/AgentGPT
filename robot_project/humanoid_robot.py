"""
Humanoid Robot Controller - Pydroid 3 & Arduino Nano Interface
=============================================================
Este módulo é o controlador central do Robô Humanoide Autônomo.
Recursos integrados:
1. Comunicação Serial com Arduino Nano (ou MockSerial para simulação/testes sem hardware).
2. Aprendizado por Reforço (Q-Learning) com persistência em JSON (`q_table.json`).
3. Visão Computacional (OpenCV) para rastreamento de alvos e direcionamento do olhar (head tracking).
4. Integração Multimodal com Google Gemini API para voz/interação e tomada de decisões em alto nível.
5. Ações autônomas de manipulação ("pegar") e desvio de obstáculos ("desviar").
"""

import json
import math
import os
import random
import time
from typing import Dict, List, Optional, Tuple, Any

try:
    import numpy as np
except ImportError:
    np = None

try:
    import cv2
except ImportError:
    cv2 = None


# ==========================================
# 1. Interface Serial e Mock
# ==========================================

class MockSerial:
    """Mock para simular a comunicação serial com o Arduino Nano em testes ou ambientes sem USB conectado."""
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, timeout: float = 1.0):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.is_open = True
        self._last_cmd = ""
        self._mock_distance = 45.0  # distância simulada em cm

    def write(self, data: bytes) -> int:
        cmd = data.decode("utf-8", errors="ignore").strip()
        self._last_cmd = cmd
        return len(data)

    def readline(self) -> bytes:
        if "READ_DIST" in self._last_cmd or "DIST" in self._last_cmd:
            response = f"DIST:{self._mock_distance}\n"
            self._last_cmd = ""
            return response.encode("utf-8")
        elif "PING" in self._last_cmd:
            self._last_cmd = ""
            return b"PONG\n"
        elif "SET" in self._last_cmd:
            parts = self._last_cmd.split()
            if len(parts) >= 3:
                response = f"ACK SET PIN {parts[1]} -> {parts[2]}\n"
            else:
                response = f"ACK {self._last_cmd}\n"
            self._last_cmd = ""
            return response.encode("utf-8")
        elif "POSE" in self._last_cmd:
            self._last_cmd = ""
            return b"ACK POSE APPLIED\n"
        return b""

    def close(self):
        self.is_open = False


class ArduinoBridge:
    """Gerencia comandos seriais enviados ao Arduino Nano."""
    PIN_HEAD_PAN = 3
    PIN_HEAD_TILT = 5
    PIN_LEFT_ARM = 6
    PIN_RIGHT_ARM = 9
    PIN_GRIPPER = 10
    PIN_LEGS = 11

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, use_mock: bool = False):
        self.use_mock = use_mock
        self.ser = None
        self.current_pose = [90, 90, 90, 90, 0, 90] # [pan, tilt, l_arm, r_arm, gripper, legs]

        if not use_mock:
            try:
                import serial
                self.ser = serial.Serial(port, baudrate, timeout=1.0)
                time.sleep(2.0) # Aguarda reset do Arduino
            except Exception as e:
                print(f"[ArduinoBridge] Não foi possível abrir {port} ({e}). Usando MockSerial.")
                self.ser = MockSerial(port, baudrate)
                self.use_mock = True
        else:
            self.ser = MockSerial(port, baudrate)

    def send_command(self, cmd: str) -> str:
        if self.ser:
            self.ser.write((cmd + "\n").encode("utf-8"))
            time.sleep(0.05)
            if hasattr(self.ser, "readline"):
                response = self.ser.readline().decode("utf-8", errors="ignore").strip()
                return response
        return ""

    def read_distance(self) -> float:
        resp = self.send_command("READ_DIST")
        if resp.startswith("DIST:"):
            try:
                return float(resp.split(":")[1])
            except ValueError:
                pass
        return -1.0

    def set_servo(self, pin: int, angle: int) -> str:
        angle = max(0, min(180, int(angle)))
        return self.send_command(f"SET {pin} {angle}")

    def set_pose(self, pan: int, tilt: int, l_arm: int, r_arm: int, gripper: int, legs: int) -> str:
        self.current_pose = [
            max(0, min(180, int(pan))),
            max(0, min(180, int(tilt))),
            max(0, min(180, int(l_arm))),
            max(0, min(180, int(r_arm))),
            max(0, min(180, int(gripper))),
            max(0, min(180, int(legs)))
        ]
        cmd = f"POSE {' '.join(map(str, self.current_pose))}"
        return self.send_command(cmd)

    def close(self):
        if self.ser and hasattr(self.ser, "close"):
            self.ser.close()


# ==========================================
# 2. Aprendizado por Reforço (Q-Learning)
# ==========================================

class QLearningAgent:
    """Agente Q-Learning com suporte a tabela Q persistente armazenada em arquivo JSON."""
    def __init__(
        self,
        actions: List[str],
        alpha: float = 0.1,
        gamma: float = 0.9,
        epsilon: float = 0.2,
        filepath: str = "q_table.json"
    ):
        self.actions = actions
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.filepath = filepath
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def _get_state_key(self, state: Any) -> str:
        if isinstance(state, (list, tuple)):
            return "_".join(str(s) for s in state)
        return str(state)

    def get_q_value(self, state_key: str, action: str) -> float:
        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}
        return self.q_table[state_key].get(action, 0.0)

    def choose_action(self, state: Any) -> str:
        state_key = self._get_state_key(state)
        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}

        if random.random() < self.epsilon:
            return random.choice(self.actions)

        # Seleciona ação com maior valor Q
        q_vals = self.q_table[state_key]
        max_v = max(q_vals.values())
        best_actions = [a for a, v in q_vals.items() if v == max_v]
        return random.choice(best_actions)

    def update(self, state: Any, action: str, reward: float, next_state: Any):
        state_key = self._get_state_key(state)
        next_state_key = self._get_state_key(next_state)

        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}
        if next_state_key not in self.q_table:
            self.q_table[next_state_key] = {a: 0.0 for a in self.actions}

        current_q = self.q_table[state_key][action]
        max_next_q = max(self.q_table[next_state_key].values())

        # Fórmula Bellman Q-Learning
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state_key][action] = round(float(new_q), 4)

        self.save_q_table()

    def save_q_table(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[QLearningAgent] Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        if os.path.exists(self.filepath) and os.path.getsize(self.filepath) > 0:
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[QLearningAgent] Q-Table carregada com {len(self.q_table)} estados.")
            except Exception as e:
                print(f"[QLearningAgent] Erro ao carregar Q-table: {e}")
                self.q_table = {}


# ==========================================
# 3. Módulo de Visão Computacional (OpenCV)
# ==========================================

class VisionModule:
    """Módulo de rastreamento visual usando OpenCV."""
    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index

    def detect_target_center(self, frame) -> Optional[Tuple[int, int]]:
        """
        Detecta o centro do maior objeto colorido/contorno no frame simulando ou processando a câmera.
        Retorna (center_x, center_y) ou None se não for encontrado.
        """
        if frame is None or cv2 is None:
            return None

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Exemplo: Máscara para detecção de objeto vermelho/colorido
        lower_red = np.array([0, 120, 70])
        upper_red = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower_red, upper_red)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) > 300:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return (cx, cy)
        return None

    def compute_head_tracking_angles(
        self,
        target_center: Tuple[int, int],
        frame_size: Tuple[int, int],
        current_pan: int,
        current_tilt: int
    ) -> Tuple[int, int]:
        """
        Calcula o ajuste proporcional dos servos Pan/Tilt para alinhar o olhar ao centro do objeto ("olhar").
        """
        cx, cy = target_center
        fw, fh = frame_size
        center_x, center_y = fw / 2.0, fh / 2.0

        err_x = cx - center_x
        err_y = cy - center_y

        # Ganho proporcional de ajuste
        kp = 0.05
        new_pan = current_pan - int(err_x * kp)
        new_tilt = current_tilt + int(err_y * kp)

        new_pan = max(0, min(180, new_pan))
        new_tilt = max(0, min(180, new_tilt))
        return new_pan, new_tilt


# ==========================================
# 4. Agente Gemini (Voz & Inteligência Geral)
# ==========================================

class GeminiVoiceBrain:
    """Interface com a API Google Gemini para conversação e inteligência multimodal de alto nível."""
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = None

        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-1.5-flash")
                print("[GeminiVoiceBrain] Inicializado com sucesso via google.generativeai.")
            except Exception as e:
                print(f"[GeminiVoiceBrain] Aviso na inicialização da API Gemini: {e}")

    def respond_to_user(self, user_text: str) -> str:
        """Gera resposta falada/textual para o usuário."""
        if self.model:
            try:
                prompt = (
                    "Você é o robô humanoide autônomo. Responda de maneira amigável, "
                    "curta e concisa em português do Brasil.\nUsuário: " + user_text
                )
                response = self.model.generate_content(prompt)
                return response.text.strip()
            except Exception as e:
                return f"Processando offline. Erro ao consultar Gemini: {e}"
        return f"Modo Offline: Recebi sua mensagem '{user_text}'."

    def decide_high_level_goal(self, sensor_summary: str) -> str:
        """Determina uma intenção ou meta em alto nível com base nos sensores."""
        if self.model:
            try:
                prompt = (
                    f"Sensores do robô: {sensor_summary}. "
                    "Decida uma ação de alto nível entre: PEGAR, DESVIAR, OLHAR, INTERAGIR, EXPLORAR. "
                    "Responda apenas com a palavra da ação."
                )
                response = self.model.generate_content(prompt)
                action = response.text.strip().upper()
                if action in ["PEGAR", "DESVIAR", "OLHAR", "INTERAGIR", "EXPLORAR"]:
                    return action
            except Exception:
                pass
        return "EXPLORAR"


# ==========================================
# 5. Controlador Principal do Robô Humanoide
# ==========================================

class HumanoidRobotController:
    """Controlador unificado do Robô Humanoide Autônomo."""
    ACTIONS = ["AVANCAR", "RECUAR", "VIRAR_ESQUERDA", "VIRAR_DIREITA", "PEGAR", "DESVIAR", "PARAR"]

    def __init__(self, port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None, use_mock: bool = True):
        self.arduino = ArduinoBridge(port=port, use_mock=use_mock)
        self.rl_agent = QLearningAgent(actions=self.ACTIONS, filepath="q_table.json")
        self.vision = VisionModule()
        self.brain = GeminiVoiceBrain(api_key=gemini_api_key)

    def get_discretized_state(self, distance_cm: float, target_detected: bool) -> Tuple[str, bool]:
        """Discretiza o estado contínuo para a Q-Table do aprendizado por reforço."""
        if distance_cm < 0:
            dist_cat = "SEM_LEITURA"
        elif distance_cm < 20.0:
            dist_cat = "MUITO_PERTO"
        elif distance_cm < 50.0:
            dist_cat = "MEDIO"
        else:
            dist_cat = "LIVRE"
        return (dist_cat, target_detected)

    def execute_action(self, action: str) -> str:
        """Executa a ação selecionada nos servos via Arduino Bridge."""
        pan, tilt, l_arm, r_arm, gripper, legs = self.arduino.current_pose

        if action == "AVANCAR":
            legs = 120
        elif action == "RECUAR":
            legs = 60
        elif action == "VIRAR_ESQUERDA":
            legs = 45
            pan = min(180, pan + 15)
        elif action == "VIRAR_DIREITA":
            legs = 135
            pan = max(0, pan - 15)
        elif action == "PEGAR":
            # Animação de pega: estende braços e fecha garra
            l_arm = 140
            r_arm = 140
            gripper = 180 # Fechada
        elif action == "DESVIAR":
            # Desvio: recua e vira corpo
            legs = 40
            pan = 150
            l_arm = 90
            r_arm = 90
            gripper = 0
        elif action == "PARAR":
            legs = 90

        self.arduino.set_pose(pan, tilt, l_arm, r_arm, gripper, legs)
        return action

    def calculate_reward(self, distance: float, action: str) -> float:
        """Calcula a recompensa do reforço baseada na distância e ação."""
        if distance > 0 and distance < 15.0:
            # Perto demais de um obstáculo
            if action in ["AVANCAR", "PEGAR"]:
                return -10.0 # Penalidade por colisão iminente
            elif action in ["DESVIAR", "RECUAR"]:
                return 5.0 # Recompensa por desviar a tempo
        elif distance >= 15.0 and distance < 50.0:
            if action == "PEGAR":
                return 10.0 # Objeto no alcance ideal de pega
            elif action == "AVANCAR":
                return 2.0
        else:
            if action == "AVANCAR":
                return 1.0
        return 0.0

    def step(self, frame=None, user_input: Optional[str] = None) -> Dict[str, Any]:
        """Ciclo de controle principal executado continuamente."""
        # 1. Leitura dos Sensores
        distance = self.arduino.read_distance()
        target_center = self.vision.detect_target_center(frame) if frame is not None else None
        target_detected = target_center is not None

        # 2. Olhar / Tracking da Cabeça
        if target_detected and frame is not None:
            h, w = frame.shape[:2]
            p_angle, t_angle = self.vision.compute_head_tracking_angles(
                target_center, (w, h), self.arduino.current_pose[0], self.arduino.current_pose[1]
            )
            self.arduino.set_servo(ArduinoBridge.PIN_HEAD_PAN, p_angle)
            self.arduino.set_servo(ArduinoBridge.PIN_HEAD_TILT, t_angle)

        # 3. Aprendizado por Reforço
        state = self.get_discretized_state(distance, target_detected)
        action = self.rl_agent.choose_action(state)
        self.execute_action(action)

        # Observar próximo estado e aplicar recompensa
        next_distance = self.arduino.read_distance()
        next_state = self.get_discretized_state(next_distance, target_detected)
        reward = self.calculate_reward(distance, action)
        self.rl_agent.update(state, action, reward, next_state)

        # 4. Voz / Interação com Gemini
        speech_response = ""
        if user_input:
            speech_response = self.brain.respond_to_user(user_input)

        return {
            "distance": distance,
            "target_detected": target_detected,
            "state": state,
            "action": action,
            "reward": reward,
            "speech_response": speech_response
        }


if __name__ == "__main__":
    print("Iniciando Controlador do Robô Humanoide Autônomo...")
    controller = HumanoidRobotController(use_mock=True)
    for i in range(5):
        result = controller.step(user_input="Olá robô, qual seu status?" if i == 0 else None)
        print(f"Passo {i+1}: {result}")
        time.sleep(0.1)
