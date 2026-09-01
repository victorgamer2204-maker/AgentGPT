"""
Controlador Python para Robô Humanoide Autônomo com Pydroid 3 e Arduino Nano.

Funcionalidades:
- Aprendizado por Reforço (Q-Learning) com memória persistente JSON.
- Visão Computacional (OpenCV) para detecção/rastreamento de objetos.
- Interação por Voz e Inteligência Cognitiva via API Google Gemini.
- Comunicação Serial via USB OTG para controle de servomotores e sensores do Arduino Nano.
"""

import json
import os
import random
import time
import urllib.request
import urllib.error
import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None

try:
    import serial
except ImportError:
    serial = None


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço baseado em Q-Learning.
    Mantém tabela Q e salva/carrega o estado em formato JSON.
    """
    def __init__(self, actions, alpha=0.1, gamma=0.9, epsilon=0.2, storage_file="q_table.json"):
        self.actions = actions
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.storage_file = storage_file
        self.q_table = {}
        self.load_q_table()

    def _get_q_values(self, state):
        if state not in self.q_table:
            self.q_table[state] = {str(a): 0.0 for a in self.actions}
        return self.q_table[state]

    def choose_action(self, state):
        """Escolhe uma ação usando a política epsilon-greedy."""
        if random.random() < self.epsilon:
            return random.choice(self.actions)
        q_vals = self._get_q_values(state)
        max_val = max(q_vals.values())
        best_actions = [a for a, v in q_vals.items() if v == max_val]
        chosen = random.choice(best_actions)
        return int(chosen) if isinstance(self.actions[0], int) else chosen

    def learn(self, state, action, reward, next_state):
        """Atualiza o valor Q para a transição de estado/ação."""
        q_vals = self._get_q_values(state)
        next_q_vals = self._get_q_values(next_state)
        current_q = q_vals[str(action)]
        max_next_q = max(next_q_vals.values())

        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        q_vals[str(action)] = round(new_q, 4)

    def save_q_table(self):
        """Salva a tabela Q em um arquivo JSON para persistência."""
        try:
            with open(self.storage_file, "w") as f:
                json.dump(self.q_table, f, indent=2)
            return True
        except Exception as e:
            print(f"Erro ao salvar tabela Q: {e}")
            return False

    def load_q_table(self):
        """Carrega a tabela Q persistida a partir de um arquivo JSON."""
        if os.path.exists(self.storage_file):
            try:
                with open(self.storage_file, "r") as f:
                    self.q_table = json.load(f)
                return True
            except Exception as e:
                print(f"Erro ao carregar tabela Q: {e}")
                self.q_table = {}
        return False


class SerialCommunicator:
    """
    Gerencia a comunicação Serial via USB OTG com o Arduino Nano.
    """
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, timeout=1):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_conn = None
        self.last_distance = 999.0
        self.connect()

    def connect(self):
        if serial is None:
            print("[AVISO] Módulo 'pyserial' não instalado. Modo simulação ativo.")
            return False
        try:
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
            time.sleep(2)  # Aguarda inicialização do Arduino
            print(f"Conectado à porta serial: {self.port}")
            return True
        except Exception as e:
            print(f"[AVISO] Não foi possível conectar ao Arduino em {self.port}: {e}. Modo simulação ativo.")
            self.serial_conn = None
            return False

    def send_servo_command(self, pin, angle):
        """Envia comando para ajustar o ângulo de um servomotor específico."""
        cmd = f"SERVO:{pin}:{angle}\n"
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(cmd.encode('utf-8'))
                return True
            except Exception as e:
                print(f"Erro ao enviar comando serial: {e}")
                return False
        else:
            # Simulação
            return True

    def read_sensor_data(self):
        """Lê os dados retornados pelo Arduino (ex: sensor ultrassônico HC-SR04)."""
        if self.serial_conn and self.serial_conn.is_open:
            try:
                while self.serial_conn.in_waiting > 0:
                    line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                    if line.startswith("DIST:"):
                        dist_str = line.split(":")[1]
                        self.last_distance = float(dist_str)
            except Exception as e:
                print(f"Erro ao ler porta serial: {e}")
        return self.last_distance


class ComputerVisionModule:
    """
    Módulo de Visão Computacional para detecção de cores, objetos e rastreamento.
    """
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None

    def initialize_camera(self):
        if cv2 is None:
            print("[AVISO] OpenCV não instalado. Modo visão desativado.")
            return False
        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            return self.cap.isOpened()
        except Exception as e:
            print(f"[AVISO] Erro ao abrir câmera {self.camera_index}: {e}")
            return False

    def detect_target_object(self, frame, lower_hsv=np.array([35, 50, 50]), upper_hsv=np.array([85, 255, 255])):
        """
        Detecta objetos de determinada faixa de cor no frame (padrão: verde) para ações de 'olhar' ou 'pegar'.
        Retorna (center_x, center_y, area) ou None se não encontrado.
        """
        if frame is None:
            return None

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, lower_hsv, upper_hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)
            if area > 300: # Filtra ruídos pequenos
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return (cx, cy, area)
        return None

    def release(self):
        if self.cap:
            self.cap.release()


class GeminiVoiceAssistant:
    """
    Integração com a API Google Gemini para conversação e inteligência interativa por voz/texto.
    """
    def __init__(self, api_key=None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")

    def ask(self, prompt, context="Você é o robô humanoide autônomo interativo. Responda de forma concisa e amigável."):
        """Envia um prompt para a API Gemini e retorna a resposta gerada."""
        if not self.api_key:
            return "Chave de API Gemini não configurada. Por favor, defina a variável GEMINI_API_KEY."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{
                "parts": [{"text": f"{context}\n\nPergunta do usuário: {prompt}"}]
            }]
        }

        try:
            data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(url, data=data, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=10) as response:
                res_body = response.read().decode('utf-8')
                res_json = json.loads(res_body)
                text_response = res_json['candidates'][0]['content']['parts'][0]['text']
                return text_response.strip()
        except Exception as e:
            return f"Erro ao comunicar com a API Gemini: {e}"


class HumanoidRobotController:
    """
    Controlador Principal do Robô Humanoide Autônomo.
    Integra comunicação Serial, Visão Computacional, Q-Learning e Gemini AI.
    """
    def __init__(self, serial_port="/dev/ttyUSB0", gemini_api_key=None):
        # Ações do robô: 0 = Frente, 1 = Virar Esquerda, 2 = Virar Direita, 3 = Pegar, 4 = Parar
        self.actions = [0, 1, 2, 3, 4]
        self.rl_agent = QLearningAgent(actions=self.actions)
        self.serial = SerialCommunicator(port=serial_port)
        self.vision = ComputerVisionModule()
        self.gemini = GeminiVoiceAssistant(api_key=gemini_api_key)

        # Mapeamento de pinos dos servos
        self.PINS = {
            "CABECA_PAN": 3,
            "CABECA_TILT": 5,
            "BRACO_ESQ": 6,
            "BRACO_DIR": 9,
            "GARRA": 10,
            "BASE_PERNA": 11
        }

    def get_state(self, distance, vision_target):
        """
        Calcula o estado discretizado do ambiente.
        Exemplo de estados:
        - "OBSTACLE_NEAR"
        - "TARGET_LEFT", "TARGET_CENTER", "TARGET_RIGHT"
        - "CLEAR"
        """
        if distance < 20.0:
            return "OBSTACLE_NEAR"
        elif vision_target is not None:
            cx, cy, area = vision_target
            if cx < 200:
                return "TARGET_LEFT"
            elif cx > 440:
                return "TARGET_RIGHT"
            else:
                return "TARGET_CENTER"
        else:
            return "CLEAR"

    def execute_action(self, action):
        """Executa comandos para os servomotores com base na ação escolhida."""
        if action == 0:  # Frente
            self.serial.send_servo_command(self.PINS["BASE_PERNA"], 120)
            self.serial.send_servo_command(self.PINS["CABECA_TILT"], 90)
        elif action == 1:  # Virar Esquerda
            self.serial.send_servo_command(self.PINS["CABECA_PAN"], 135)
            self.serial.send_servo_command(self.PINS["BASE_PERNA"], 70)
        elif action == 2:  # Virar Direita
            self.serial.send_servo_command(self.PINS["CABECA_PAN"], 45)
            self.serial.send_servo_command(self.PINS["BASE_PERNA"], 110)
        elif action == 3:  # Pegar (Mover Braços e Garra)
            self.serial.send_servo_command(self.PINS["BRACO_DIR"], 140)
            self.serial.send_servo_command(self.PINS["GARRA"], 120)
            time.sleep(0.5)
            self.serial.send_servo_command(self.PINS["GARRA"], 30)  # Fechar garra
        elif action == 4:  # Parar / Posição Neutra
            self.serial.send_servo_command(self.PINS["CABECA_PAN"], 90)
            self.serial.send_servo_command(self.PINS["CABECA_TILT"], 90)
            self.serial.send_servo_command(self.PINS["GARRA"], 90)

    def calculate_reward(self, state, action, distance, vision_target):
        """Calcula a recompensa para a ação executada no estado atual."""
        if state == "OBSTACLE_NEAR":
            if action in [1, 2]:  # Desviar é positivo quando há obstáculo perto
                return 10.0
            elif action == 0:     # Continuar em frente com obstáculo é negativo
                return -20.0
        elif state == "TARGET_CENTER":
            if action == 3:      # Tentar pegar quando o alvo está centralizado
                return 15.0
            elif action == 0:
                return 5.0
        elif state == "CLEAR":
            if action == 0:      # Mover para frente quando livre
                return 2.0

        return -1.0  # Penalidade padrão por passo

    def run_step(self, frame=None):
        """Executa um ciclo do loop principal de controle e aprendizado."""
        distance = self.serial.read_sensor_data()
        vision_target = self.vision.detect_target_object(frame) if frame is not None else None

        current_state = self.get_state(distance, vision_target)
        action = self.rl_agent.choose_action(current_state)

        self.execute_action(action)

        # Simular leitura pós-ação para obter novo estado
        new_distance = self.serial.read_sensor_data()
        next_state = self.get_state(new_distance, vision_target)

        reward = self.calculate_reward(current_state, action, new_distance, vision_target)
        self.rl_agent.learn(current_state, action, reward, next_state)

        # Salva o aprendizado
        self.rl_agent.save_q_table()

        return {
            "state": current_state,
            "action": action,
            "reward": reward,
            "distance": distance,
            "has_target": vision_target is not None
        }


if __name__ == "__main__":
    print("Iniciando Controlador do Robô Humanoide Autônomo...")
    controller = HumanoidRobotController()
    print("Executando ciclo inicial de teste...")
    result = controller.run_step()
    print(f"Resultado da iteração: {result}")
