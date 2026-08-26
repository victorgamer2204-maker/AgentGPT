"""
Robô Humanoide Autônomo Geral - Controlador Python (Pydroid 3 / Android Tablet)
---------------------------------------------------------------------------------
Este controlador gerencia:
1. Comunicação Serial com Arduino Nano (Servos + Sensor Ultrassônico HC-SR04).
2. Aprendizado por Reforço (Q-Learning) com persistência em JSON (`q_table.json`).
3. Visão Computacional (Processamento de Câmeras/OpenCV, detecção de objetos/cor/movimento).
4. Integração com Google Gemini API para inteligência geral, raciocínio e voz/interação.
5. Interface de Tablet (expressões faciais em tela e modo de configuração manual).
"""

import json
import os
import random
import sys
import time
from typing import Dict, List, Optional, Tuple, Any

# Dependência do NumPy para cálculos numéricos e RL
import numpy as np

# Tenta importar pyserial para comunicação física OTG USB com Arduino
try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

# Tenta importar OpenCV para visão computacional
try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

# Tenta importar google-generativeai para API Gemini
try:
    import google.generativeai as genai
    HAS_GEMINI = True
except ImportError:
    HAS_GEMINI = False


# ==============================================================================
# 1. BRIDGE DE COMUNICAÇÃO SERIAL (ARDUINO NANO)
# ==============================================================================
class RobotHardwareBridge:
    """
    Gerencia a comunicação de baixo nível com o Arduino Nano via cabo OTG.
    Possui modo 'mock/simulação' para testes em ambientes sem hardware conectado.
    """

    def __init__(self, port: Optional[str] = None, baudrate: int = 9600, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock or (not HAS_SERIAL)
        self.serial_conn = None
        self.connected = False

        # Estado atual dos servos (graus 0-180)
        self.servo_positions = {
            'head_pan': 90,   # Pino 3
            'head_tilt': 90,  # Pino 5
            'arm_left': 90,   # Pino 6
            'arm_right': 90,  # Pino 9
            'grip_left': 0,   # Pino 10
            'grip_right': 0   # Pino 11
        }
        self.last_distance_cm = 100.0

        if not self.mock:
            self.connect()

    def connect(self) -> bool:
        if self.mock:
            self.connected = True
            return True

        try:
            if not self.port:
                ports = list(serial.tools.list_ports.comports())
                for p in ports:
                    if "USB" in p.description or "ttyUSB" in p.device or "ttyACM" in p.device:
                        self.port = p.device
                        break
                if not self.port and ports:
                    self.port = ports[0].device

            if self.port:
                self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1.0)
                time.sleep(2) # Aguarda reset do Arduino
                self.connected = True
                return True
        except Exception as e:
            print(f"[HardwareBridge] Falha ao conectar na serial: {e}. Alternando para modo simulado.")
            self.mock = True
            self.connected = True
            return False
        return False

    def send_command(self, command: str) -> str:
        """Envia um comando textual para o Arduino e aguarda a resposta."""
        if self.mock:
            return self._handle_mock_command(command)

        if not self.serial_conn or not self.serial_conn.is_open:
            return "ERR:NOT_CONNECTED"

        try:
            full_cmd = f"{command.strip()}\n"
            self.serial_conn.write(full_cmd.encode('utf-8'))
            response = self.serial_conn.readline().decode('utf-8').strip()
            return response
        except Exception as e:
            return f"ERR:SERIAL_EXCEPTION:{e}"

    def _handle_mock_command(self, command: str) -> str:
        cmd = command.strip()
        if cmd == "PING":
            return f"PONG:DIST={self.last_distance_cm}"
        elif cmd == "DIST":
            return f"DIST:{self.last_distance_cm}"
        elif cmd.startswith("SERVO:"):
            parts = cmd.split(":")
            if len(parts) == 3:
                pin, angle = int(parts[1]), int(parts[2])
                pin_map = {3: 'head_pan', 5: 'head_tilt', 6: 'arm_left', 9: 'arm_right', 10: 'grip_left', 11: 'grip_right'}
                if pin in pin_map:
                    self.servo_positions[pin_map[pin]] = angle
                return f"ACK:SERVO:{pin}={angle}"
        elif cmd.startswith("POS:"):
            parts = cmd.split(":")
            if len(parts) == 7:
                angles = [int(p) for p in parts[1:]]
                keys = ['head_pan', 'head_tilt', 'arm_left', 'arm_right', 'grip_left', 'grip_right']
                for k, v in zip(keys, angles):
                    self.servo_positions[k] = v
                return "ACK:POS_UPDATED"
        return "ACK:MOCK_OK"

    def set_servo(self, pin: int, angle: int) -> str:
        angle = max(0, min(180, angle))
        return self.send_command(f"SERVO:{pin}:{angle}")

    def set_pose(self, head_pan: int, head_tilt: int, arm_l: int, arm_r: int, grip_l: int, grip_r: int) -> str:
        return self.send_command(f"POS:{head_pan}:{head_tilt}:{arm_l}:{arm_r}:{grip_l}:{grip_r}")

    def get_distance(self) -> float:
        resp = self.send_command("DIST")
        if resp.startswith("DIST:"):
            try:
                self.last_distance_cm = float(resp.split(":")[1])
            except ValueError:
                pass
        return self.last_distance_cm


# ==============================================================================
# 2. MOTOR DE APRENDIZADO POR REFORÇO (Q-LEARNING E MEMÓRIA PERSISTENTE)
# ==============================================================================
class PersistentQLearningAgent:
    """
    Agente de Aprendizado por Reforço Q-Learning.
    Aprende a tomar decisões (ações) com base no estado dos sensores e visão.
    A Q-Table é salva/carregada persistentemente num arquivo JSON.
    """

    def __init__(self, actions: List[str], storage_file: str = "q_table.json",
                 alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2):
        self.actions = actions
        self.storage_file = storage_file
        self.alpha = alpha     # Taxa de aprendizado
        self.gamma = gamma     # Fator de desconto para recompensas futuras
        self.epsilon = epsilon # Taxa de exploração (epsilon-greedy)
        self.q_table: Dict[str, Dict[str, float]] = {}

        self.load_q_table()

    def _get_q_vector(self, state: str) -> Dict[str, float]:
        if state not in self.q_table:
            self.q_table[state] = {action: 0.0 for action in self.actions}
        return self.q_table[state]

    def choose_action(self, state: str) -> str:
        """Escolhe uma ação usando a política Epsilon-Greedy."""
        q_vector = self._get_q_vector(state)
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        # Pega a ação com maior Q-value
        max_val = max(q_vector.values())
        best_actions = [act for act, val in q_vector.items() if val == max_val]
        return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a Q-table de acordo com a equação do Q-Learning."""
        q_vector = self._get_q_vector(state)
        next_q_vector = self._get_q_vector(next_state)

        current_q = q_vector.get(action, 0.0)
        max_next_q = max(next_q_vector.values()) if next_q_vector else 0.0

        # Equação de Bellman
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q

        # Salva persistentemente
        self.save_q_table()

    def save_q_table(self):
        try:
            with open(self.storage_file, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[RL Agent] Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        if os.path.exists(self.storage_file):
            try:
                with open(self.storage_file, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[RL Agent] Memória persistente carregada de {self.storage_file} com {len(self.q_table)} estados.")
            except Exception as e:
                print(f"[RL Agent] Erro ao carregar Q-table: {e}. Criando nova tabela.")
                self.q_table = {}


# ==============================================================================
# 3. SISTEMA DE VISÃO COMPUTACIONAL (OPENCV)
# ==============================================================================
class ComputerVisionSystem:
    """
    Gerencia as câmeras do tablet (frontal para interação facial, traseira/secundária para ambiente).
    Realiza processamento de imagens, detecção de objetos/rastreamento e cálculo de centroide.
    """

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None
        if HAS_OPENCV:
            self.cap = cv2.VideoCapture(camera_index)

    def capture_frame(self) -> Optional[Any]:
        if not HAS_OPENCV or self.cap is None or not self.cap.isOpened():
            return self._generate_mock_frame()

        ret, frame = self.cap.read()
        if not ret:
            return self._generate_mock_frame()
        return frame

    def _generate_mock_frame(self) -> Any:
        # Cria um frame sintético em branco/preto 300x300
        return np.zeros((300, 300, 3), dtype=np.uint8)

    def detect_target_object(self, frame: Any) -> Tuple[bool, int, int, str]:
        """
        Analisa o frame para detectar objetos (ex: cor/movimento) e retorna
        (detectado?, x_centro, y_centro, tipo_de_estado).
        """
        if frame is None:
            return False, 0, 0, "no_object"

        h, w, _ = frame.shape
        center_x, center_y = w // 2, h // 2

        if HAS_OPENCV and np.any(frame):
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            # Exemplo de cor verde/objeto
            lower_bound = np.array([35, 50, 50])
            upper_bound = np.array([85, 255, 255])
            mask = cv2.inRange(hsv, lower_bound, upper_bound)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                largest_contour = max(contours, key=cv2.contourArea)
                if cv2.contourArea(largest_contour) > 500:
                    M = cv2.moments(largest_contour)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m01"] / M["m00"])

                        pos_str = "center"
                        if cx < w * 0.4:
                            pos_str = "left"
                        elif cx > w * 0.6:
                            pos_str = "right"

                        return True, cx, cy, f"object_{pos_str}"

        return False, center_x, center_y, "no_object"

    def release(self):
        if HAS_OPENCV and self.cap and self.cap.isOpened():
            self.cap.release()


# ==============================================================================
# 4. INTEGRAÇÃO DE VOZ E INTELIGÊNCIA GERAL COM GOOGLE GEMINI
# ==============================================================================
class GeminiVoiceController:
    """
    Interface com a API Google Gemini para conversação interativa, raciocínio contextual
    e geração de respostas para interação por voz e tomada de decisões.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model = None

        if HAS_GEMINI and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-pro")
                print("[Gemini] API Gemini configurada com sucesso!")
            except Exception as e:
                print(f"[Gemini] Erro ao inicializar Gemini: {e}")

    def generate_response(self, prompt: str, system_context: str = "") -> str:
        """Gera resposta via Gemini ou modo fallback simulado."""
        if not self.model:
            return f"[Robô Humanoide - Resposta Simulada]: Recebi a mensagem '{prompt}'. (Configure GEMINI_API_KEY para respostas reais da IA)."

        try:
            full_prompt = f"Você é um robô humanoide autônomo com inteligência geral. {system_context}\nUsuário: {prompt}"
            response = self.model.generate_content(full_prompt)
            return response.text
        except Exception as e:
            return f"Erro na chamada do Gemini: {e}"

    def speak(self, text: str):
        """
        Executa a saída de áudio/voz do robô no tablet Android.
        No Pydroid 3, pode utilizar TTS do sistema via eSpeak ou pyttsx3.
        """
        print(f"[Robô Fala]: {text}")


# ==============================================================================
# 5. GERENCIADOR DO ROBÔ HUMANOIDE COMPLETO E INTERFACE FACIAL
# ==============================================================================
class AutonomousHumanoidRobot:
    """
    Controlador central unificando Hardware, Visão, Aprendizado por Reforço,
    Inteligência Gemini e Interface de Tela do Tablet.
    """

    def __init__(self, gemini_key: Optional[str] = None):
        print("==================================================")
        print("  INICIALIZANDO SISTEMA ROBÔ HUMANOIDE AUTÔNOMO  ")
        print("==================================================")

        self.hardware = RobotHardwareBridge()
        self.vision = ComputerVisionSystem()
        self.gemini = GeminiVoiceController(api_key=gemini_key)

        # Ações possíveis do robô
        self.actions = [
            "look_left", "look_right", "look_center",
            "grab_object", "release_object",
            "step_forward", "step_backward", "avoid_obstacle"
        ]

        self.rl_agent = PersistentQLearningAgent(actions=self.actions)
        self.current_expression = "HAPPY"

    def get_current_sensor_state(self) -> Tuple[str, float]:
        """Lê os sensores e retorna uma chave de estado discretizada para o RL."""
        dist = self.hardware.get_distance()
        frame = self.vision.capture_frame()
        obj_found, cx, cy, obj_state = self.vision.detect_target_object(frame)

        # Categoriza a distância
        if dist < 15.0:
            dist_cat = "near"
        elif dist < 50.0:
            dist_cat = "medium"
        else:
            dist_cat = "far"

        state_key = f"dist_{dist_cat}_vision_{obj_state}"
        return state_key, dist

    def execute_action(self, action: str):
        """Executa a ação física correspondente nos servos do robô."""
        print(f"[Ação Executada]: {action}")
        if action == "look_left":
            self.hardware.set_servo(3, 140) # Pan esquerda
        elif action == "look_right":
            self.hardware.set_servo(3, 40)  # Pan direita
        elif action == "look_center":
            self.hardware.set_servo(3, 90)
            self.hardware.set_servo(5, 90)
        elif action == "grab_object":
            self.hardware.set_servo(6, 45)  # Baixar braço
            self.hardware.set_servo(10, 90) # Fechar garra
        elif action == "release_object":
            self.hardware.set_servo(10, 0)  # Abrir garra
            self.hardware.set_servo(6, 90)  # Subir braço
        elif action == "avoid_obstacle":
            self.hardware.set_servo(3, 40)  # Olhar para o lado para desviar
            self.current_expression = "SURPRISED"

    def calculate_reward(self, state: str, action: str, dist: float) -> float:
        """Calcula o feedback de recompensa para o aprendizado por reforço."""
        reward = 0.0
        # Recompensa desviar de obstáculos muito próximos
        if dist < 15.0:
            if action == "avoid_obstacle" or action == "step_backward":
                reward += 10.0
            else:
                reward -= 10.0 # Penaliza se estiver prestes a colidir

        # Recompensa interagir com objetos visíveis
        if "object_center" in state and action == "grab_object":
            reward += 15.0

        return reward

    def run_autonomous_step(self):
        """Ciclo autônomo do robô (Perceber -> Decidir -> Agir -> Aprender)."""
        state, dist = self.get_current_sensor_state()
        action = self.rl_agent.choose_action(state)

        self.execute_action(action)
        time.sleep(0.1)

        next_state, next_dist = self.get_current_sensor_state()
        reward = self.calculate_reward(state, action, dist)

        self.rl_agent.learn(state, action, reward, next_state)

    def draw_tablet_face(self) -> str:
        """Retorna uma representação ASCII do rosto do robô para a tela do tablet."""
        faces = {
            "HAPPY":   " ( ^ _ ^ ) ",
            "SURPRISED": " ( o _ o ) ",
            "NEUTRAL": " ( - _ - ) ",
            "THINKING": " ( ~ _ ~ ) "
        }
        return faces.get(self.current_expression, " ( ^ _ ^ ) ")

    def manual_configuration_menu(self):
        """Menu interativo para configurar e testar o robô no tablet."""
        while True:
            print("\n==================================================")
            print(f" ROSTO DO ROBÔ NO TABLET: {self.draw_tablet_face()}")
            print("==================================================")
            print("1. Executar Passo Autônomo (Visão + RL)")
            print("2. Testar Todos os Servos (Posição Neutra)")
            print("3. Conversar com o Robô (Gemini Voice/AI)")
            print("4. Ver Tabela de Aprendizado Persistente (Q-Table)")
            print("5. Testar Sensor Ultrassônico de Distância")
            print("6. Sair")
            print("--------------------------------------------------")

            try:
                choice = input("Escolha uma opção (1-6): ").strip()
            except EOFError:
                break

            if choice == "1":
                self.run_autonomous_step()
            elif choice == "2":
                self.hardware.set_pose(90, 90, 90, 90, 0, 0)
                print("Servos configurados para posição neutra.")
            elif choice == "3":
                user_msg = input("Sua fala para o robô: ")
                response = self.gemini.generate_response(user_msg)
                self.gemini.speak(response)
            elif choice == "4":
                print(f"Q-Table atual ({len(self.rl_agent.q_table)} estados):")
                print(json.dumps(self.rl_agent.q_table, indent=2))
            elif choice == "5":
                d = self.hardware.get_distance()
                print(f"Distância do sensor HC-SR04: {d:.2f} cm")
            elif choice == "6":
                print("Encerrando controlador do robô.")
                break
            else:
                print("Opção inválida.")


if __name__ == "__main__":
    robot = AutonomousHumanoidRobot()
    robot.manual_configuration_menu()
