"""
humanoid_robot.py
Controlador Principal para Robô Humanoide Autônomo executado no Pydroid 3 (Android Tablet).

Funcionalidades:
- Comunicação Serial USB OTG com Arduino Nano (com Fallback para Simulação).
- Visão Computacional (OpenCV) para suporte a múltiplas câmeras (câmera frontal do tablet/cara e externa).
- Aprendizado por Reforço com Q-Learning e Memória Persistente (salva em `q_table.json`).
- Respostas por Voz / Interação com API do Google Gemini.
- Ciclo Principal Autônomo com Capacidades de Olhar, Pegar e Desviar de Obstáculos.
"""

import os
import time
import json
import math
import random
import urllib.request
import numpy as np

# Suporte gracioso para bibliotecas opcionais no Pydroid 3
try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


class SerialInterface:
    """Interface de Comunicação Serial USB OTG com o Arduino Nano."""
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, simulation=False):
        self.simulation = simulation or not SERIAL_AVAILABLE
        self.port = port
        self.baudrate = baudrate
        self.ser = None

        if not self.simulation:
            try:
                self.ser = serial.Serial(port, baudrate, timeout=1)
                time.sleep(2) # Aguarda inicialização do Arduino
                print(f"[SERIAL] Conectado ao Arduino na porta {port}")
            except Exception as e:
                print(f"[SERIAL] Falha ao abrir {port}: {e}. Ativando modo simulação.")
                self.simulation = True
        else:
            print("[SERIAL] Modo Simulação Ativo (sem dispositivo físico conectado).")

    def send_command(self, cmd: str) -> str:
        """Envia um comando para o Arduino e retorna a resposta."""
        if self.simulation:
            if cmd == "PING":
                # Simula uma distância em cm aleatória segura (>20cm)
                return "DIST:45"
            return f"ACK:{cmd}"

        try:
            self.ser.write(f"{cmd}\n".encode('ascii'))
            response = self.ser.readline().decode('ascii').strip()
            return response
        except Exception as e:
            print(f"[SERIAL ERROR] Erro na comunicação: {e}")
            return ""

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()


class QLearningBrain:
    """Módulo de Aprendizado por Reforço (Q-Learning) com Memória Persistente."""
    def __init__(self, filepath="q_table.json", alpha=0.1, gamma=0.9, epsilon=0.2):
        self.filepath = filepath
        self.alpha = alpha     # Taxa de aprendizado
        self.gamma = gamma     # Fator de desconto
        self.epsilon = epsilon # Taxa de exploração (epsilon-greedy)

        # Ações possíveis do robô
        self.actions = ["MOVE_FORWARD", "MOVE_BACKWARD", "TURN_LEFT", "TURN_RIGHT", "GRAB", "LOOK_AROUND"]
        self.q_table = {}
        self.load_q_table()

    def get_q_value(self, state: str, action: str) -> float:
        return self.q_table.get(state, {}).get(action, 0.0)

    def choose_action(self, state: str) -> str:
        """Escolhe uma ação baseando-se na política epsilon-greedy."""
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        if state not in self.q_table or not self.q_table[state]:
            return random.choice(self.actions)

        # Escolhe a ação com o maior Q-Value
        state_actions = self.q_table[state]
        best_action = max(state_actions, key=state_actions.get)
        return best_action

    def learn(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a Q-table usando a fórmula de atualização do Q-Learning."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.actions}

        old_value = self.q_table[state][action]
        next_max = max(self.q_table[next_state].values()) if self.q_table[next_state] else 0.0

        # Atualização Q-Learning
        new_value = (1 - self.alpha) * old_value + self.alpha * (reward + self.gamma * next_max)
        self.q_table[state][action] = new_value
        self.save_q_table()

    def load_q_table(self):
        """Carrega a tabela Q salva em JSON (Memória Persistente)."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[RL MEMORY] Tabela Q carregada com sucesso ({len(self.q_table)} estados).")
            except Exception as e:
                print(f"[RL MEMORY] Erro ao carregar {self.filepath}: {e}")
                self.q_table = {}
        else:
            self.q_table = {}

    def save_q_table(self):
        """Salva a tabela Q em JSON para memória persistente."""
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[RL MEMORY] Erro ao salvar {self.filepath}: {e}")


class GeminiVoiceAssistant:
    """Módulo de Voz e Inteligência Geral usando a API do Google Gemini."""
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    def chat(self, prompt: str) -> str:
        """Envia mensagem para a API do Gemini e retorna resposta."""
        if not self.api_key:
            return f"[Gemini Simulação]: Recebi seu comando '{prompt}'. Chave API não configurada."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }]
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode("utf-8"))
                text = result['candidates'][0]['content']['parts'][0]['text']
                return text
        except Exception as e:
            return f"[Gemini Erro]: Não foi possível obter resposta: {e}"


class ComputerVisionModule:
    """Módulo de Visão Computacional (OpenCV) para Câmeras do Tablet."""
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None
        if CV2_AVAILABLE:
            try:
                self.cap = cv2.VideoCapture(camera_index)
            except Exception:
                self.cap = None

    def process_frame(self):
        """Lê um frame da câmera e detecta objetos/recursos visuais."""
        if not CV2_AVAILABLE or self.cap is None or not self.cap.isOpened():
            # Simulação visual se a câmera não estiver disponível
            return {"target_detected": False, "target_center": (0, 0), "message": "Visão Simulada"}

        ret, frame = self.cap.read()
        if not ret:
            return {"target_detected": False, "target_center": (0, 0), "message": "Sem sinal da câmera"}

        # Processamento simples (detecção por cor / contorno para exemplo de demonstração)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Faixa de cor vermelha para rastrear objeto a ser pego
        lower_red = np.array([0, 120, 70])
        upper_red = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower_red, upper_red)

        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) > 500:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return {"target_detected": True, "target_center": (cx, cy), "message": "Objeto Vermelho Detectado"}

        return {"target_detected": False, "target_center": (0, 0), "message": "Nenhum alvo detectado"}

    def release(self):
        if self.cap and self.cap.isOpened():
            self.cap.release()


class HumanoidRobotController:
    """Controlador Geral Integrado do Robô Humanoide Autônomo."""
    def __init__(self, serial_port="/dev/ttyUSB0", gemini_api_key=None, simulation=False):
        self.serial = SerialInterface(port=serial_port, simulation=simulation)
        self.brain = QLearningBrain()
        self.gemini = GeminiVoiceAssistant(api_key=gemini_api_key)
        self.vision = ComputerVisionModule()
        self.pan_angle = 90
        self.tilt_angle = 90

    def read_distance(self) -> float:
        """Obtém a distância lida pelo sensor ultrassônico do Arduino."""
        resp = self.serial.send_command("PING")
        if resp.startswith("DIST:"):
            try:
                return float(resp.split(":")[1])
            except ValueError:
                pass
        return 999.0

    def look(self, pan: int, tilt: int):
        """Direciona o olhar/cabeça do robô."""
        self.pan_angle = max(0, min(180, pan))
        self.tilt_angle = max(0, min(180, tilt))
        return self.serial.send_command(f"LOOK:{self.pan_angle},{self.tilt_angle}")

    def grab(self, angle: int = 120):
        """Move o braço para pegar ou soltar algo."""
        return self.serial.send_command(f"ARM:{angle}")

    def move(self, direction: str):
        """Comanda o movimento do robô (F, B, L, R, S)."""
        return self.serial.send_command(f"MOVE:{direction}")

    def get_current_state(self) -> str:
        """Determina o estado atual com base nos sensores e visão."""
        dist = self.read_distance()
        vision_info = self.vision.process_frame()

        if dist < 15.0:
            obstacle_state = "OBSTACLE_CLOSE"
        elif dist < 40.0:
            obstacle_state = "OBSTACLE_MEDIUM"
        else:
            obstacle_state = "CLEAR"

        target_state = "TARGET_VISIBLE" if vision_info["target_detected"] else "NO_TARGET"
        return f"{obstacle_state}_{target_state}"

    def execute_action(self, action: str):
        """Executa a ação escolhida pelo robô."""
        if action == "MOVE_FORWARD":
            self.move("F")
        elif action == "MOVE_BACKWARD":
            self.move("B")
        elif action == "TURN_LEFT":
            self.move("L")
        elif action == "TURN_RIGHT":
            self.move("R")
        elif action == "GRAB":
            self.grab(120)
        elif action == "LOOK_AROUND":
            self.look(random.randint(40, 140), random.randint(40, 90))
        else:
            self.move("S")

    def step(self):
        """Executa um ciclo do algoritmo de aprendizagem e controle."""
        state = self.get_current_state()
        action = self.brain.choose_action(state)

        self.execute_action(action)
        time.sleep(0.5)

        next_state = self.get_current_state()

        # Recompensa baseada no sucesso de desvio e interação
        dist = self.read_distance()
        if "OBSTACLE_CLOSE" in next_state:
            reward = -10.0 # Punido se bater/ficar muito perto de obstáculo
        elif action == "GRAB" and "TARGET_VISIBLE" in state:
            reward = +20.0 # Recompensado ao pegar objeto detectado pela visão
        elif "CLEAR" in next_state and action in ["MOVE_FORWARD", "LOOK_AROUND"]:
            reward = +2.0
        else:
            reward = 0.0

        self.brain.learn(state, action, reward, next_state)
        return state, action, reward, next_state

    def speak_and_think(self, prompt: str) -> str:
        """Interface conversacional para interatividade e voz."""
        response = self.gemini.chat(prompt)
        print(f"[VOZ ROBÔ]: {response}")
        return response


if __name__ == "__main__":
    print("=== Inicializando Robô Humanoide Autônomo ===")
    robot = HumanoidRobotController(simulation=True)
    robot.speak_and_think("Olá robô, qual seu status de inicialização?")

    print("Executando 5 ciclos autônomos de aprendizado por reforço...")
    for i in range(5):
        st, act, rew, nxt = robot.step()
        print(f"Passo {i+1}: Estado={st} -> Ação={act} -> Recompensa={rew} -> NovoEstado={nxt}")

    print("=== Execução Finalizada com Sucesso ===")
