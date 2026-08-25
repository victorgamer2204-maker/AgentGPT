"""
humanoid_robot.py - Controlador Principal do Robô Humanoide Autônomo

Integração com:
- Comunicação Serial USB OTG com Arduino Nano (Servos e HC-SR04).
- Visão Computacional (OpenCV) para olhar, rastrear e detectar objetos/obstáculos.
- Aprendizado por Reforço (Q-Learning) com persistência de memória JSON (q_table.json).
- Interação por Voz / IA Geral via Google Gemini API.
- Interface para configuração manual no tablet (Pydroid 3).
"""

import json
import os
import random
import time
import numpy as np

# Tentar importar cv2 para visão computacional; se indisponível, fallback
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


class SerialBridge:
    """Gerencia a comunicação Serial com o Arduino Nano via USB OTG no Pydroid 3."""

    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, mock=False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock
        self.connected = False
        self.ser = None

        if not self.mock:
            try:
                import serial
                self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
                self.connected = True
            except Exception as e:
                print(f"[SerialBridge] Aviso: Não foi possível conectar a {port}: {e}. Ativando modo simulado (mock).")
                self.mock = True

    def send_command(self, cmd: str) -> str:
        """Envia um comando para o Arduino e lê a resposta."""
        if self.mock or not self.ser:
            # Resposta simulada para testes/offline
            if cmd in ["PING", "DIST"]:
                return "DIST:45"
            return f"OK:{cmd}"

        try:
            self.ser.write(f"{cmd}\n".encode('utf-8'))
            response = self.ser.readline().decode('utf-8').strip()
            return response
        except Exception as e:
            print(f"[SerialBridge] Erro ao enviar comando {cmd}: {e}")
            return f"ERR:{e}"

    def get_distance(self) -> float:
        """Obtém a distância do sensor ultrassônico HC-SR04 em CM."""
        resp = self.send_command("DIST")
        if resp.startswith("DIST:"):
            try:
                return float(resp.split(":")[1])
            except ValueError:
                return 999.0
        return 999.0

    def move_head(self, pan: int, tilt: int) -> str:
        """Ajusta os servos de visão/olhar (pan e tilt)."""
        r1 = self.send_command(f"SERVO:3,{pan}")
        r2 = self.send_command(f"SERVO:5,{tilt}")
        return f"{r1};{r2}"

    def grab(self) -> str:
        """Executa movimento dos braços/gavras para pegar objeto."""
        return self.send_command("GRAB")

    def release(self) -> str:
        """Solta o objeto carregado pelas garras."""
        return self.send_command("RELEASE")

    def avoid_left(self) -> str:
        """Executa movimento de desvio para a esquerda."""
        return self.send_command("AVOID_LEFT")

    def avoid_right(self) -> str:
        """Executa movimento de desvio para a direita."""
        return self.send_command("AVOID_RIGHT")

    def walk_forward(self) -> str:
        """Dá um passo para a frente."""
        return self.send_command("WALK_FORWARD")

    def close(self):
        if self.ser and self.connected:
            self.ser.close()
            self.connected = False


class QLearningAgent:
    """Agente de Aprendizado por Reforço (Q-Learning) com persistência em JSON."""

    def __init__(self, actions=None, alpha=0.1, gamma=0.9, epsilon=0.2, storage_file="q_table.json"):
        self.actions = actions or ["WALK_FORWARD", "AVOID_LEFT", "AVOID_RIGHT", "GRAB", "LOOK_CENTER"]
        self.alpha = alpha     # Taxa de aprendizado
        self.gamma = gamma     # Fator de desconto
        self.epsilon = epsilon # Taxa de exploração
        self.storage_file = storage_file
        self.q_table = {}
        self.load_memory()

    def _get_q_row(self, state_str: str) -> dict:
        if state_str not in self.q_table:
            self.q_table[state_str] = {action: 0.0 for action in self.actions}
        return self.q_table[state_str]

    def choose_action(self, state: str) -> str:
        """Escolha de ação baseada na estratégia Epsilon-Greedy."""
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        q_row = self._get_q_row(state)
        max_val = max(q_row.values())
        best_actions = [a for a, v in q_row.items() if v == max_val]
        return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        """Atualização da Q-Table via equação de Bellman."""
        q_row = self._get_q_row(state)
        next_q_row = self._get_q_row(next_state)

        current_q = q_row.get(action, 0.0)
        max_next_q = max(next_q_row.values())

        # Equação de Bellman
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = round(new_q, 4)

    def save_memory(self, filepath=None):
        """Salva a Q-Table em arquivo JSON para memória persistente."""
        target_file = filepath or self.storage_file
        with open(target_file, "w", encoding="utf-8") as f:
            json.dump(self.q_table, f, indent=2)

    def load_memory(self, filepath=None):
        """Carrega a Q-Table a partir do arquivo JSON persistente."""
        target_file = filepath or self.storage_file
        if os.path.exists(target_file):
            try:
                with open(target_file, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
            except Exception as e:
                print(f"[QLearningAgent] Erro ao carregar memória de {target_file}: {e}")
                self.q_table = {}


class ComputerVisionModule:
    """Módulo de Visão Computacional com suporte a OpenCV para câmeras do tablet."""

    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None

    def start_camera(self):
        if CV2_AVAILABLE:
            try:
                self.cap = cv2.VideoCapture(self.camera_index)
            except Exception as e:
                print(f"[ComputerVisionModule] Erro ao iniciar câmera {self.camera_index}: {e}")
                self.cap = None

    def get_frame(self):
        if CV2_AVAILABLE and self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                return frame
        # Se não houver câmera real, retorna uma imagem sintética 320x240
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        return frame

    def detect_object(self, frame=None) -> dict:
        """
        Detecta a presença de objetos na imagem e calcula o desvio em relação ao centro.
        Retorna dicionário com 'detected', 'center_x', 'offset', e 'area'.
        """
        if frame is None:
            frame = self.get_frame()

        h, w, _ = frame.shape
        center_screen_x = w // 2

        if CV2_AVAILABLE and np.any(frame):
            # Exemplo de detecção de cor / contorno
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            # Faixa de cor (ex: vermelho)
            lower_red = np.array([0, 120, 70])
            upper_red = np.array([10, 255, 255])
            mask = cv2.inRange(hsv, lower_red, upper_red)
            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                largest = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(largest)
                if area > 100:
                    x, y, w_box, h_box = cv2.boundingRect(largest)
                    obj_center_x = x + w_box // 2
                    offset = obj_center_x - center_screen_x
                    return {
                        "detected": True,
                        "center_x": obj_center_x,
                        "offset": offset,
                        "area": area
                    }

        return {"detected": False, "center_x": center_screen_x, "offset": 0, "area": 0}

    def stop_camera(self):
        if CV2_AVAILABLE and self.cap:
            self.cap.release()


class GeminiVoiceInteractive:
    """Módulo de Voz e Interatividade usando a API Google Gemini."""

    def __init__(self, api_key=None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.interactive = bool(self.api_key)

    def speak_and_think(self, prompt: str) -> str:
        """Gera resposta interativa por IA baseada na entrada do usuário/sensor."""
        if not self.api_key:
            return f"[Modo Sem Chave Gemini] Recebido: '{prompt}'. Resposta: Robô operacional."

        try:
            # Fallback/Mock para requisição real de API
            import urllib.request
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.api_key}"
            headers = {'Content-Type': 'application/json'}
            data = json.dumps({
                "contents": [{"parts": [{"text": f"Você é o robô humanoide autônomo. Responda brevemente: {prompt}"}]}]
            }).encode('utf-8')
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                result = json.loads(response.read().decode('utf-8'))
                text = result['candidates'][0]['content']['parts'][0]['text']
                return text
        except Exception as e:
            return f"Erro ao acessar API Gemini: {e}"


class HumanoidRobot:
    """Classe Principal de Integração e Orquestração do Robô Humanoide Autônomo."""

    def __init__(self, serial_port="/dev/ttyUSB0", gemini_api_key=None, mock_serial=True):
        self.bridge = SerialBridge(port=serial_port, mock=mock_serial)
        self.agent = QLearningAgent(storage_file="q_table.json")
        self.vision = ComputerVisionModule()
        self.voice = GeminiVoiceInteractive(api_key=gemini_api_key)
        self.config = {
            "obstacle_threshold_cm": 20.0,
            "grab_distance_cm": 10.0,
            "mode": "autonomous"  # "autonomous" ou "manual"
        }

    def get_state(self) -> str:
        """Gera uma representação discreta do estado atual (Visão + Ultrassom)."""
        dist = self.bridge.get_distance()
        vision_info = self.vision.detect_object()

        if dist < self.config["grab_distance_cm"]:
            dist_state = "VERY_CLOSE"
        elif dist < self.config["obstacle_threshold_cm"]:
            dist_state = "OBSTACLE"
        else:
            dist_state = "CLEAR"

        if vision_info["detected"]:
            if vision_info["offset"] < -30:
                obj_state = "OBJ_LEFT"
            elif vision_info["offset"] > 30:
                obj_state = "OBJ_RIGHT"
            else:
                obj_state = "OBJ_CENTER"
        else:
            obj_state = "NO_OBJ"

        return f"{dist_state}_{obj_state}"

    def calculate_reward(self, state: str, action: str, next_state: str) -> float:
        """Calcula a recompensa com base no impacto da ação no estado."""
        reward = 0.0

        if "OBSTACLE" in state:
            if action in ["AVOID_LEFT", "AVOID_RIGHT"]:
                reward += 10.0
            elif action == "WALK_FORWARD":
                reward -= 15.0  # Penalidade por colisão/avançar em obstáculo

        if "VERY_CLOSE" in state and "OBJ" in state:
            if action == "GRAB":
                reward += 20.0  # Sucesso ao pegar
            elif action == "WALK_FORWARD":
                reward -= 5.0

        if "CLEAR" in state and action == "WALK_FORWARD":
            reward += 5.0  # Incentivo para andar em caminho livre

        return reward

    def step(self) -> dict:
        """Executa um ciclo do loop de controle (Percepção -> Ação -> Recompensa -> Aprendizado)."""
        current_state = self.get_state()
        action = self.agent.choose_action(current_state)

        # Execução física no Arduino
        if action == "WALK_FORWARD":
            self.bridge.walk_forward()
        elif action == "AVOID_LEFT":
            self.bridge.avoid_left()
        elif action == "AVOID_RIGHT":
            self.bridge.avoid_right()
        elif action == "GRAB":
            self.bridge.grab()
        elif action == "LOOK_CENTER":
            self.bridge.move_head(90, 90)

        # Nova percepção após ação
        next_state = self.get_state()
        reward = self.calculate_reward(current_state, action, next_state)

        # Atualizar aprendizado por reforço
        self.agent.learn(current_state, action, reward, next_state)
        self.agent.save_memory()

        return {
            "state": current_state,
            "action": action,
            "reward": reward,
            "next_state": next_state
        }

    def shutdown(self):
        self.agent.save_memory()
        self.vision.stop_camera()
        self.bridge.close()


if __name__ == "__main__":
    print("Iniciando Robô Humanoide Autônomo via Pydroid 3...")
    robot = HumanoidRobot(mock_serial=True)
    print("Executando 3 passos autonômos de demonstração:")
    for i in range(3):
        res = robot.step()
        print(f"Passo {i+1}: {res}")
    robot.shutdown()
    print("Encerrado com sucesso.")
