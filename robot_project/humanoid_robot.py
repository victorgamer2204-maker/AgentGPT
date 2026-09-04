#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Controlador do Robô Humanoide Autônomo para Pydroid 3 (Android) / PC
---------------------------------------------------------------------
Este módulo integra:
1. Comunicação Serial com Arduino Nano via USB OTG.
2. Agente de Aprendizado por Reforço (Q-Learning) com persistência de memória em JSON.
3. Rastreamento e Visão Computacional (OpenCV).
4. Processamento de Voz e Inteligência Geral via Google Gemini API.
5. Interface Interativa no Tablet (Modo Rosto/Tela de Configuração).
"""

import os
import sys
import json
import time
import random

# Suporte gracioso para bibliotecas opcionais em ambientes limitados
try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
except ImportError:
    cv2 = None


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) para tomada de decisão
    e navegação/desvio de obstáculos com memória persistente.
    """

    def __init__(self, actions=None, alpha=0.1, gamma=0.9, epsilon=0.2, storage_file="q_table.json"):
        self.actions = actions or ["move_forward", "turn_left", "turn_right", "look_around", "grab_object"]
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (epsilon-greedy)
        self.storage_file = storage_file
        self.q_table = {}
        self.load_q_table()

    def _get_state_key(self, state):
        """Converte estado (dict ou tuple) em chave string para a Q-Table."""
        if isinstance(state, dict):
            return json.dumps(state, sort_keys=True)
        return str(state)

    def choose_action(self, state, explore=True):
        """Escolhe ação usando estratégia Epsilon-Greedy."""
        state_key = self._get_state_key(state)
        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}

        if explore and random.random() < self.epsilon:
            return random.choice(self.actions)

        # Escolhe a ação com maior valor Q
        q_values = self.q_table[state_key]
        max_val = max(q_values.values())
        best_actions = [a for a, val in q_values.items() if val == max_val]
        return random.choice(best_actions)

    def learn(self, state, action, reward, next_state):
        """Atualiza o valor Q de acordo com a equação de Bellman."""
        state_key = self._get_state_key(state)
        next_state_key = self._get_state_key(next_state)

        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}
        if next_state_key not in self.q_table:
            self.q_table[next_state_key] = {a: 0.0 for a in self.actions}

        predict = self.q_table[state_key][action]
        target = reward + self.gamma * max(self.q_table[next_state_key].values())
        self.q_table[state_key][action] += self.alpha * (target - predict)
        self.save_q_table()

    def save_q_table(self):
        """Salva a tabela Q em disco (Memória Persistente)."""
        try:
            with open(self.storage_file, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[RL] Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        """Carrega a tabela Q da memória persistente."""
        if os.path.exists(self.storage_file):
            try:
                with open(self.storage_file, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
                print(f"[RL] Memória persistente carregada ({len(self.q_table)} estados).")
            except Exception as e:
                print(f"[RL] Erro ao carregar Q-table, iniciando nova: {e}")
                self.q_table = {}


class SerialRobotBridge:
    """
    Ponte de Comunicação Serial com o Arduino Nano via USB OTG.
    """

    def __init__(self, port="/dev/ttyUSB0", baudrate=9600, mock=False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock or (serial is None)
        self.conn = None

        if not self.mock:
            try:
                self.conn = serial.Serial(self.port, self.baudrate, timeout=1)
                time.sleep(2)  # Aguarda reset do Arduino
                print(f"[SERIAL] Conectado ao Arduino na porta {self.port}")
            except Exception as e:
                print(f"[SERIAL] Falha ao conectar na porta {self.port}: {e}. Modo simulação ativado.")
                self.mock = True

    def send_command(self, cmd):
        """Envia um comando string para o Arduino Nano."""
        if self.mock:
            print(f"[SIMULATOR] Comando enviado: {cmd}")
            return "OK:SIMULATED"

        try:
            full_cmd = f"{cmd.strip()}\n"
            self.conn.write(full_cmd.encode('utf-8'))
            response = self.conn.readline().decode('utf-8').strip()
            return response
        except Exception as e:
            print(f"[SERIAL] Erro ao enviar comando: {e}")
            return f"ERROR:{e}"

    def move_servo(self, pin, angle):
        """Define o ângulo de um servomotor no Arduino."""
        return self.send_command(f"SERVO:{pin}:{angle}")

    def read_distance(self):
        """Lê a distância medida pelo sensor HC-SR04."""
        if self.mock:
            # Simula distância aleatória para testes
            return random.randint(10, 100)

        res = self.send_command("DISTANCE")
        if res.startswith("DISTANCE:"):
            try:
                return float(res.split(":")[1])
            except ValueError:
                return -1.0
        return -1.0

    def close(self):
        if self.conn and self.conn.is_open:
            self.conn.close()


class ComputerVisionModule:
    """
    Módulo de Visão Computacional para detecção e rastreamento de objetos.
    """

    def __init__(self, camera_index=0, mock=False):
        self.camera_index = camera_index
        self.mock = mock or (cv2 is None)
        self.cap = None

        if not self.mock:
            try:
                self.cap = cv2.VideoCapture(self.camera_index)
                if not self.cap.isOpened():
                    print(f"[VISION] Câmera {self.camera_index} não pôde ser aberta. Usando modo mock.")
                    self.mock = True
            except Exception as e:
                print(f"[VISION] Erro OpenCV: {e}. Usando modo mock.")
                self.mock = True

    def detect_objects(self):
        """
        Captura um frame e detecta a presença de objetos/alvos.
        Retorna dict com status de detecção e coordenadas relativas.
        """
        if self.mock:
            detected = random.choice([True, False])
            return {
                "object_detected": detected,
                "center_x": random.randint(0, 640) if detected else -1,
                "center_y": random.randint(0, 480) if detected else -1,
                "label": "objeto_teste" if detected else "nenhum"
            }

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return {"object_detected": False, "center_x": -1, "center_y": -1, "label": "nenhum"}

        # Exemplo leve de processamento em tons de cinza / contornos no OpenCV
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        _, thresh = cv2.threshold(blur, 60, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) > 500:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return {"object_detected": True, "center_x": cx, "center_y": cy, "label": "alvo_detectado"}

        return {"object_detected": False, "center_x": -1, "center_y": -1, "label": "nenhum"}

    def release(self):
        if self.cap:
            self.cap.release()


class GeminiVoiceBrain:
    """
    Módulo de Inteligência de Voz e Raciocínio de Alto Nível integrado com a API Google Gemini.
    """

    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.mock = not bool(self.api_key)

        if self.mock:
            print("[GEMINI] Chave API do Gemini não fornecida. Respostas serão simuladas.")

    def process_voice_and_think(self, prompt, context=""):
        """
        Processa solicitações em linguagem natural e gera respostas/comandos.
        """
        if self.mock:
            return f"[Robô Humanoide Simulado]: Entendi sua mensagem '{prompt}'. Como robô autônomo, estou monitorando meus sensores."

        # Exemplo de chamada HTTP/API mockable caso a lib google.generativeai não esteja instalada no Pydroid 3
        try:
            import urllib.request
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.api_key}"
            headers = {'Content-Type': 'application/json'}
            body = {
                "contents": [{
                    "parts": [{"text": f"Você é a inteligência central de um robô humanoide autônomo. Contexto atual dos sensores: {context}. Mensagem do usuário: {prompt}"}]
                }]
            }
            req = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), headers=headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                return res_data['candidates'][0]['content']['parts'][0]['text']
        except Exception as e:
            return f"[GEMINI Fallback]: Erro ao conectar com a API Gemini ({e}). Processando ação internamente."


class HumanoidRobotController:
    """
    Controlador Principal do Robô Humanoide integrando todos os sub-sistemas.
    """

    # Definição dos pinos dos servomotores no Nano
    HEAD_PAN_PIN = 3   # Olhar Esquerda/Direita
    HEAD_TILT_PIN = 5  # Olhar Cima/Baixo
    ARM_LEFT_PIN = 6   # Braço Esquerdo
    ARM_RIGHT_PIN = 9  # Braço Direito
    GRABBER_PIN = 10   # Garra/Pega
    BASE_TURRET_PIN = 13 # Movimento de Rotação/Desvio

    def __init__(self, serial_port="/dev/ttyUSB0", gemini_api_key=None, mock_hardware=False):
        self.bridge = SerialRobotBridge(port=serial_port, mock=mock_hardware)
        self.rl_agent = QLearningAgent()
        self.vision = ComputerVisionModule(mock=mock_hardware)
        self.brain = GeminiVoiceBrain(api_key=gemini_api_key)
        self.expression = "NEUTRAL"
        self.is_running = False

    def get_current_state(self):
        """Coleta estado atual dos sensores e visão."""
        distance = self.bridge.read_distance()
        vision_info = self.vision.detect_objects()

        # Discretiza a distância para simplificar o espaço de estados no Q-learning
        if distance < 0:
            dist_category = "UNKNOWN"
        elif distance < 15:
            dist_category = "TOO_CLOSE"
        elif distance < 40:
            dist_category = "NEAR"
        else:
            dist_category = "CLEAR"

        return {
            "distance": dist_category,
            "object_detected": vision_info["object_detected"]
        }

    def execute_action(self, action):
        """Executa comandos nos servos correspondentes à ação decidida."""
        print(f"[ACTION] Executando ação: {action}")

        if action == "move_forward":
            self.bridge.move_servo(self.BASE_TURRET_PIN, 90)
            self.expression = "HAPPY"
        elif action == "turn_left":
            self.bridge.move_servo(self.BASE_TURRET_PIN, 45)
            self.bridge.move_servo(self.HEAD_PAN_PIN, 45)
            self.expression = "THINKING"
        elif action == "turn_right":
            self.bridge.move_servo(self.BASE_TURRET_PIN, 135)
            self.bridge.move_servo(self.HEAD_PAN_PIN, 135)
            self.expression = "THINKING"
        elif action == "look_around":
            self.bridge.move_servo(self.HEAD_PAN_PIN, 30)
            time.sleep(0.2)
            self.bridge.move_servo(self.HEAD_PAN_PIN, 150)
            self.expression = "LOOKING"
        elif action == "grab_object":
            # Pega objeto movendo braços e fecho de garra
            self.bridge.move_servo(self.ARM_LEFT_PIN, 120)
            self.bridge.move_servo(self.ARM_RIGHT_PIN, 120)
            self.bridge.move_servo(self.GRABBER_PIN, 180) # Fecha garra
            self.expression = "GRABBING"

    def compute_reward(self, state, action, next_state):
        """Calcula a recompensa para a transição de estado no RL."""
        reward = 0.0

        # Penalidade por estar muito próximo de obstáculos (colisão/desvio)
        if next_state["distance"] == "TOO_CLOSE":
            reward -= 10.0
            if action in ["turn_left", "turn_right"]:
                reward += 5.0 # Bonifica ação de desvio
        elif next_state["distance"] == "CLEAR":
            reward += 2.0

        # Recompensa por detectar e pegar objeto
        if state["object_detected"] and action == "grab_object":
            reward += 15.0

        return reward

    def step(self):
        """Passo único do ciclo de controle autônomo."""
        state = self.get_current_state()
        action = self.rl_agent.choose_action(state)
        self.execute_action(action)

        time.sleep(0.3)
        next_state = self.get_current_state()
        reward = self.compute_reward(state, action, next_state)

        self.rl_agent.learn(state, action, reward, next_state)
        return state, action, reward, next_state

    def interact_with_user(self, user_input):
        """Processa comando de voz ou texto interativo via Gemini."""
        state = self.get_current_state()
        context_str = f"Distancia obstaculo: {state['distance']}, Objeto visivel: {state['object_detected']}"
        response = self.brain.process_voice_and_think(user_input, context=context_str)
        return response

    def render_tablet_ui(self):
        """Exibe no terminal/tela do tablet o estado e cara do robô."""
        faces = {
            "HAPPY": "  (^_^)  [Robô Feliz]",
            "THINKING": "  (o_o)? [Pensando...]",
            "LOOKING": "  (O_O)  [Olhando ao redor]",
            "GRABBING": "  (>_<)  [Pegando objeto]",
            "NEUTRAL": "  (-_-)  [Standby]"
        }
        face = faces.get(self.expression, "  (-_-)")
        print("\n" + "="*40)
        print("     ROBÔ HUMANOIDE AUTÔNOMO - TALBET UI")
        print("="*40)
        print(f" Rosto do Robô: {face}")
        print(f" Memória Persistente (Q-table): {len(self.rl_agent.q_table)} estados gravados")
        print("="*40)


if __name__ == "__main__":
    controller = HumanoidRobotController(mock_hardware=True)
    print("Iniciando ciclo autônomo do robô (Modo demonstração)...")
    for _ in range(3):
        st, act, rw, nst = controller.step()
        controller.render_tablet_ui()
        time.sleep(0.5)

    ans = controller.interact_with_user("Olá robô, qual o seu status?")
    print(f"Resposta Gemini/Voz: {ans}")
