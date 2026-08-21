"""
humanoid_robot.py
Controlador do Robô Humanoide Autônomo com Aprendizado por Reforço,
Visão Computacional (OpenCV), Comunicação Serial Arduino Nano e API Gemini.
"""

import os
import json
import time
import random
import logging
import urllib.request
import urllib.error
import numpy as np

# Configuração de logs em português
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False
    logging.warning("OpenCV não instalado. Módulo de visão operará em modo simulação.")

try:
    import serial
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False
    logging.warning("pyserial não instalado. Módulo de hardware operará em modo simulação.")


class ArduinoBridge:
    """
    Ponte de comunicação Serial entre o Pydroid 3 (Android) e o Arduino Nano.
    Gerencia o envio de comandos aos servomotores e a leitura de sensores.
    """
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, timeout=1, mock=False):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.mock = mock or (not HAS_SERIAL)
        self.ser = None
        self.simulated_angles = [90, 90, 90, 90, 90]
        self.simulated_distance = 100.0

        if not self.mock:
            try:
                self.ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
                time.sleep(2)  # Aguarda reinicialização do Arduino
                logging.info(f"Conectado ao Arduino Nano na porta {self.port}")
            except Exception as e:
                logging.error(f"Erro ao abrir porta serial {self.port}: {e}. Ativando modo simulação.")
                self.mock = True

    def send_command(self, command: str) -> str:
        """Envia um comando string via Serial e aguarda resposta."""
        if self.mock:
            return self._handle_mock_command(command)

        try:
            full_cmd = (command.strip() + "\n").encode('utf-8')
            self.ser.write(full_cmd)
            response = self.ser.readline().decode('utf-8', errors='ignore').strip()
            return response
        except Exception as e:
            logging.error(f"Erro na comunicação serial: {e}")
            return ""

    def _handle_mock_command(self, command: str) -> str:
        command = command.strip()
        if command == "PING":
            return "PONG"
        elif command == "DIST":
            return f"DIST:{int(self.simulated_distance)}"
        elif command.startswith("MOVE:"):
            parts = command.split(":")
            if len(parts) == 3:
                s_id, angle = int(parts[1]), int(parts[2])
                if 0 <= s_id < 5:
                    self.simulated_angles[s_id] = max(0, min(180, angle))
                return f"ACK:MOVE:{s_id}:{angle}"
        elif command.startswith("ALL:"):
            parts = command[4:].split(",")
            if len(parts) == 5:
                self.simulated_angles = [max(0, min(180, int(p))) for p in parts]
                return "ACK:ALL"
        return "ACK"

    def move_servo(self, servo_id: int, angle: int) -> str:
        """Move um servomotor específico (0=Pan, 1=Tilt, 2=ArmL, 3=ArmR, 4=Steer)."""
        return self.send_command(f"MOVE:{servo_id}:{angle}")

    def set_all_servos(self, pan: int, tilt: int, arm_l: int, arm_r: int, steer: int) -> str:
        """Define a posição de todos os 5 servomotores."""
        return self.send_command(f"ALL:{pan},{tilt},{arm_l},{arm_r},{steer}")

    def read_distance(self) -> float:
        """Lê a distância em cm obtida pelo sensor ultrassônico HC-SR04."""
        res = self.send_command("DIST")
        if res.startswith("DIST:"):
            try:
                return float(res.split(":")[1])
            except ValueError:
                pass
        return self.simulated_distance

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()


class VisualSystem:
    """
    Sistema de Visão Computacional para o robô humanoide.
    Processa frames de imagem da câmera do tablet, detecta rostos/objetos
    e calcula o rastreamento do olhar (head tracking).
    """
    def __init__(self, frame_width=640, frame_height=480):
        self.width = frame_width
        self.height = frame_height
        self.face_cascade = None

        if HAS_OPENCV:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            if os.path.exists(cascade_path):
                self.face_cascade = cv2.CascadeClassifier(cascade_path)

    def detect_targets(self, frame):
        """
        Detecta objetos/rostos no frame fornecido.
        Retorna uma lista de caixas delimitadoras [(x, y, w, h)].
        """
        if frame is None:
            return []

        if HAS_OPENCV and self.face_cascade is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
            return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]
        else:
            # Em simulação sem OpenCV ou sem câmera, simula detecção ocasional
            return []

    def calculate_tracking_angles(self, target_box, current_pan=90, current_tilt=90):
        """
        Calcula os ajustes de ângulo (Pan/Tilt) da cabeça para centralizar o alvo visual.
        """
        if not target_box:
            return current_pan, current_tilt

        x, y, w, h = target_box
        center_x = x + w / 2.0
        center_y = y + h / 2.0

        error_x = center_x - (self.width / 2.0)
        error_y = center_y - (self.height / 2.0)

        # Proporcional de ganho para o pan e tilt
        k_p = 0.05
        new_pan = current_pan - int(error_x * k_p)
        new_tilt = current_tilt + int(error_y * k_p)

        new_pan = max(0, min(180, new_pan))
        new_tilt = max(0, min(180, new_tilt))

        return new_pan, new_tilt


class ReinforcementLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) com Memória Persistente em JSON.
    Permite ao robô aprender ações otimizadas ao longo do tempo (ex: desviar de obstáculos, pegar objetos).
    """
    def __init__(self, storage_path="q_table.json", alpha=0.1, gamma=0.9, epsilon=0.2):
        self.storage_path = storage_path
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração

        # Ações possíveis do robô
        self.actions = [
            "MOVE_FORWARD",  # Avançar
            "TURN_LEFT",      # Virar para a esquerda
            "TURN_RIGHT",     # Virar para a direita
            "LOOK_AROUND",    # Olhar em volta
            "GRAB_OBJECT"     # Ação de pega
        ]

        self.q_table = {}
        self.load_q_table()

    def _get_state_key(self, distance_category: str, target_position: str) -> str:
        """Gera a chave de estado combinando distância e posição do alvo visual."""
        return f"{distance_category}_{target_position}"

    def get_q_value(self, state: str, action: str) -> float:
        return self.q_table.get(state, {}).get(action, 0.0)

    def choose_action(self, state: str) -> str:
        """Escolhe uma ação usando política Epsilon-Greedy."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}

        if random.random() < self.epsilon:
            return random.choice(self.actions)
        else:
            q_values = self.q_table[state]
            max_value = max(q_values.values())
            best_actions = [a for a, q in q_values.items() if q == max_value]
            return random.choice(best_actions)

    def update_q(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a tabela Q com a equação do Q-Learning e salva na memória persistente."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.actions}

        old_value = self.q_table[state][action]
        next_max = max(self.q_table[next_state].values())

        # Fórmula de Bellman do Q-Learning
        new_value = old_value + self.alpha * (reward + self.gamma * next_max - old_value)
        self.q_table[state][action] = round(new_value, 4)

        self.save_q_table()

    def save_q_table(self):
        """Salva a tabela Q em disco (memória persistente JSON)."""
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            logging.error(f"Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        """Carrega a tabela Q salva anteriormente, se existir."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                logging.info(f"Q-Table carregada com sucesso de {self.storage_path}")
            except Exception as e:
                logging.error(f"Erro ao carregar Q-table: {e}")
                self.q_table = {}


class GeminiVoiceAssistant:
    """
    Integração com a API do Google Gemini para raciocínio de alto nível,
    resposta em linguagem natural e voz/interatividade.
    """
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    def ask_gemini(self, prompt: str, system_instruction: str = None) -> str:
        """
        Envia uma requisição HTTP REST para o modelo Gemini 1.5 Flash.
        Não requer dependências compiladas pesadas, ideal para Pydroid 3.
        """
        if not self.api_key:
            return "Chave de API do Gemini não configurada. Operando em modo de resposta local."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.api_key}"

        contents = []
        if system_instruction:
            contents.append({
                "role": "user",
                "parts": [{"text": f"Instruções do Sistema: {system_instruction}"}]
            })
        contents.append({
            "role": "user",
            "parts": [{"text": prompt}]
        })

        payload = {
            "contents": contents
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'}
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                candidates = res_data.get('candidates', [])
                if candidates:
                    parts = candidates[0].get('content', {}).get('parts', [])
                    if parts:
                        return parts[0].get('text', '').strip()
        except urllib.error.URLError as e:
            logging.error(f"Erro na requisição Gemini API: {e}")
        except Exception as e:
            logging.error(f"Erro inesperado no Gemini Assistant: {e}")

        return "Desculpe, ocorreu uma falha na conexão com minha inteligência Gemini."


class HumanoidRobotController:
    """
    Controlador Principal do Robô Humanoide Autônomo.
    Integra comunicação Arduino, Visão Computacional, Q-Learning e Assistente Gemini.
    """
    def __init__(self, serial_port="/dev/ttyUSB0", gemini_api_key=None, q_table_path="q_table.json", mock=False):
        self.arduino = ArduinoBridge(port=serial_port, mock=mock)
        self.vision = VisualSystem()
        self.rl_agent = ReinforcementLearningAgent(storage_path=q_table_path)
        self.assistant = GeminiVoiceAssistant(api_key=gemini_api_key)

        # Estados dos servomotores
        self.pan = 90
        self.tilt = 90
        self.arm_left = 90
        self.arm_right = 90
        self.steer = 90

    def categorize_distance(self, distance_cm: float) -> str:
        """Categoriza a distância do obstáculo para descretização do estado do Q-Learning."""
        if distance_cm < 15:
            return "PERIGO_MUITO_PERTO"
        elif distance_cm < 35:
            return "PERTO"
        elif distance_cm < 80:
            return "MEDIO"
        else:
            return "LIVRE"

    def categorize_target_position(self, target_box) -> str:
        """Categoriza a posição do alvo no campo visual."""
        if not target_box:
            return "SEM_ALVO"
        x, y, w, h = target_box
        center_x = x + w / 2.0
        if center_x < self.vision.width * 0.35:
            return "ESQUERDA"
        elif center_x > self.vision.width * 0.65:
            return "DIREITA"
        else:
            return "CENTRO"

    def execute_action(self, action: str):
        """Executa comandos nos motores de acordo com a ação do agente de RL."""
        logging.info(f"Executando Ação: {action}")
        if action == "MOVE_FORWARD":
            # Locomoção para frente e braços em repouso
            self.steer = 90
            self.arm_left = 60
            self.arm_right = 60
        elif action == "TURN_LEFT":
            self.steer = 45
        elif action == "TURN_RIGHT":
            self.steer = 135
        elif action == "LOOK_AROUND":
            self.pan = (self.pan + 30) % 180
            self.tilt = 90
        elif action == "GRAB_OBJECT":
            # Ação de pega: move os braços para frente
            self.arm_left = 150
            self.arm_right = 150

        self.arduino.set_all_servos(self.pan, self.tilt, self.arm_left, self.arm_right, self.steer)

    def compute_reward(self, distance_cm: float, action: str, target_pos: str) -> float:
        """
        Calcula a recompensa/punição para o aprendizado por reforço.
        Pune colisões e recompensa o avanço livre e a pega quando um alvo está no centro.
        """
        reward = 0.0
        # Colisão ou perigo extremo
        if distance_cm < 15:
            reward -= 10.0
            if action == "MOVE_FORWARD":
                reward -= 20.0
        elif distance_cm > 40:
            if action == "MOVE_FORWARD":
                reward += 5.0
            elif action in ["TURN_LEFT", "TURN_RIGHT"]:
                reward -= 1.0  # Evita giros desnecessários sem obstáculos

        # Recompensa por olhar/pegar alvo centralizado
        if target_pos == "CENTRO":
            if action == "GRAB_OBJECT":
                reward += 15.0
            elif action == "MOVE_FORWARD":
                reward += 8.0

        return reward

    def step(self, current_frame=None):
        """
        Executa um ciclo completo de percepção, decisão, ação e aprendizado.
        """
        # 1. Percepção sensorial
        distance = self.arduino.read_distance()
        targets = self.vision.detect_targets(current_frame)
        target_box = targets[0] if targets else None

        # Rastreamento de olhar se alvo presente
        if target_box:
            self.pan, self.tilt = self.vision.calculate_tracking_angles(target_box, self.pan, self.tilt)

        # 2. Definição do Estado do RL
        dist_cat = self.categorize_distance(distance)
        target_pos = self.categorize_target_position(target_box)
        current_state = self.rl_agent._get_state_key(dist_cat, target_pos)

        # 3. Escolha de Ação pelo RL
        action = self.rl_agent.choose_action(current_state)

        # 4. Execução da Ação
        self.execute_action(action)

        # Aguarda breve momento para o ambiente reagir
        time.sleep(0.1)

        # 5. Nova percepção e Recompensa
        new_distance = self.arduino.read_distance()
        new_targets = self.vision.detect_targets(current_frame)
        new_target_box = new_targets[0] if new_targets else None
        new_dist_cat = self.categorize_distance(new_distance)
        new_target_pos = self.categorize_target_position(new_target_box)
        next_state = self.rl_agent._get_state_key(new_dist_cat, new_target_pos)

        reward = self.compute_reward(new_distance, action, new_target_pos)

        # 6. Atualização do Aprendizado por Reforço
        self.rl_agent.update_q(current_state, action, reward, next_state)

        return {
            "state": current_state,
            "action": action,
            "reward": reward,
            "next_state": next_state,
            "distance_cm": distance
        }

    def interact_with_user(self, user_text: str) -> str:
        """Processa entrada de fala/texto do usuário utilizando a API do Gemini."""
        system_instruction = (
            "Você é o robô humanoide autônomo conversacional. Responda de forma amigável, "
            "curta e prestativa em português. Você possui visão computacional, capacidade de pega, "
            "desvio de obstáculos com sensor ultrassônico e servomotores controlados por Arduino Nano."
        )
        return self.assistant.ask_gemini(user_text, system_instruction=system_instruction)


if __name__ == "__main__":
    robot = HumanoidRobotController(mock=True)
    logging.info("Iniciando simulação de teste do robô humanoide...")
    for i in range(5):
        result = robot.step()
        logging.info(f"Passo {i+1}: {result}")
