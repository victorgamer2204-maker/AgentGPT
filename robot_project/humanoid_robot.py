#!/usr/bin/env python3
"""
Controlador Principal do Robô Humanoide Autônomo
Compatível com Pydroid 3 (Android Tablet com USB OTG) e Arduino Nano.

Funcionalidades:
 - Comunicação Serial OTG com Arduino Nano (Servos + HC-SR04)
 - Visão Computacional com OpenCV (Olhar, Pegar, Rastreamento)
 - Aprendizado por Reforço (Q-Learning) com persistência em JSON (q_table.json)
 - Inteligência Interativa e Voz via API Google Gemini
 - Interface na Tela do Tablet ("Cara do Robô" e Menu Manual)
"""

import os
import sys
import time
import json
import random
import logging
from typing import Dict, Any, Tuple, Optional, List

# Dependência NumPy
try:
    import numpy as np
except ImportError:
    np = None

# Dependência OpenCV
try:
    import cv2
except ImportError:
    cv2 = None

# Dependência PySerial
try:
    import serial
except ImportError:
    serial = None

# Configuração de Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class RobotSerialInterface:
    """Interface de comunicação serial via USB OTG com o Arduino Nano."""

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 9600, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock
        self.ser = None
        self.last_distance = 999.0
        self.servo_angles = [90] * 6  # 0: Head Pan, 1: Head Tilt, 2: Left Arm, 3: Right Arm, 4: Grabber, 5: Legs/Mobility

        if not self.mock and serial is not None:
            self._connect()

    def _connect(self):
        possible_ports = [self.port, "/dev/ttyUSB1", "/dev/ttyACM0", "/dev/ttyACM1"]
        for p in possible_ports:
            try:
                self.ser = serial.Serial(p, self.baudrate, timeout=1)
                self.port = p
                logging.info(f"Conectado ao Arduino Nano na porta {p}")
                return
            except Exception:
                continue
        logging.warning("Não foi possível conectar a nenhuma porta Serial. Ativando modo MOCK.")
        self.mock = True

    def send_servo(self, servo_id: int, angle: int) -> bool:
        """Envia comando para posicionar um servomotor (0 a 5)."""
        angle = max(0, min(180, int(angle)))
        if 0 <= servo_id < 6:
            self.servo_angles[servo_id] = angle

        cmd = f"SERVO:{servo_id}:{angle}\n"
        if self.mock or self.ser is None:
            logging.debug(f"[MOCK SERIAL SEND] {cmd.strip()}")
            return True

        try:
            self.ser.write(cmd.encode('utf-8'))
            return True
        except Exception as e:
            logging.error(f"Erro ao enviar comando serial: {e}")
            return False

    def request_ping(self) -> float:
        """Solicita leitura atualizada do sensor ultrassônico."""
        if self.mock or self.ser is None:
            # Em modo mock, simula distância variante
            return self.last_distance

        try:
            self.ser.write(b"PING\n")
            line = self.ser.readline().decode('utf-8', errors='ignore').strip()
            if line.startswith("DIST:"):
                dist = float(line.split(":")[1])
                self.last_distance = dist
                return dist
        except Exception as e:
            logging.error(f"Erro ao ler sensor serial: {e}")
        return self.last_distance

    def read_telemetry(self) -> Optional[str]:
        """Lê mensagens da serial recebidas do Arduino."""
        if self.mock or self.ser is None:
            return None

        try:
            if self.ser.in_waiting > 0:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                if line.startswith("TELEMETRY:DIST:") or line.startswith("DIST:"):
                    parts = line.split(":")
                    self.last_distance = float(parts[-1])
                return line
        except Exception as e:
            logging.error(f"Erro ao ler telemetria serial: {e}")
        return None

    def close(self):
        if self.ser and hasattr(self.ser, "close"):
            try:
                self.ser.close()
            except Exception:
                pass


class QLearningAgent:
    """Agente de Aprendizado por Reforço com tabela Q persistida em JSON."""

    ACTIONS = [
        "LOOK_CENTER",
        "LOOK_LEFT",
        "LOOK_RIGHT",
        "MOVE_FORWARD",
        "MOVE_BACKWARD",
        "TURN_LEFT",
        "TURN_RIGHT",
        "GRAB_OBJECT",
        "RELEASE_OBJECT",
        "AVOID_OBSTACLE"
    ]

    def __init__(self, filename: str = "q_table.json", alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2):
        self.filename = filename
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load()

    def _get_state_key(self, distance_state: str, vision_target: str, grabbed: bool) -> str:
        return f"dist:{distance_state}|target:{vision_target}|grabbed:{grabbed}"

    def get_q_value(self, state: str, action: str) -> float:
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}
        return self.q_table[state].get(action, 0.0)

    def choose_action(self, state: str) -> str:
        """Escolhe ação baseada na estratégia Epsilon-Greedy."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}

        if random.random() < self.epsilon:
            return random.choice(self.ACTIONS)

        # Escolhe a ação com maior Q
        state_actions = self.q_table[state]
        max_val = max(state_actions.values())
        best_actions = [a for a, q in state_actions.items() if q == max_val]
        return random.choice(best_actions)

    def update(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a tabela Q com a equação do Q-Learning."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.ACTIONS}

        current_q = self.q_table[state][action]
        max_next_q = max(self.q_table[next_state].values())
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q

    def save(self):
        """Persiste a tabela Q no arquivo JSON."""
        try:
            with open(self.filename, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=2)
            logging.debug(f"Q-Table salva em {self.filename}")
        except Exception as e:
            logging.error(f"Erro ao salvar Q-Table: {e}")

    def load(self):
        """Carrega a tabela Q do arquivo JSON caso exita."""
        if os.path.exists(self.filename):
            try:
                with open(self.filename, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
                logging.info(f"Q-Table carregada com {len(self.q_table)} estados de {self.filename}")
            except Exception as e:
                logging.error(f"Erro ao carregar Q-Table: {e}. Criando nova.")
                self.q_table = {}
        else:
            self.q_table = {}


class VisionSystem:
    """Sistema de Visão Computacional para detecção de alvos e obstáculos com OpenCV."""

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None

    def start(self) -> bool:
        if cv2 is None:
            logging.warning("OpenCV não está instalado. Visão rodando em modo simulação.")
            return False
        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            return self.cap.isOpened()
        except Exception as e:
            logging.error(f"Erro ao abrir câmera {self.camera_index}: {e}")
            return False

    def process_frame(self, mock_frame: Optional[Any] = None) -> Tuple[str, Tuple[int, int]]:
        """
        Processa o frame atual da câmera para identificar a posição de um objeto/alvo.
        Retorna (target_position: 'LEFT'|'CENTER'|'RIGHT'|'NONE', (center_x, center_y)).
        """
        if cv2 is None or self.cap is None or not self.cap.isOpened():
            if mock_frame is not None:
                # Simulação para testes
                return mock_frame
            return ("NONE", (0, 0))

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return ("NONE", (0, 0))

        # Conversão para HSV para detectar cor do objeto (ex: objeto colorido/brilhante)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Faixa de cor padrão (Vermelho / Amarelo / Objeto destacável)
        lower_bound = np.array([0, 100, 100])
        upper_bound = np.array([10, 255, 255])
        mask = cv2.inRange(hsv, lower_bound, upper_bound)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest_contour) > 500:
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    width = frame.shape[1]

                    if cx < width / 3:
                        pos = "LEFT"
                    elif cx > (2 * width) / 3:
                        pos = "RIGHT"
                    else:
                        pos = "CENTER"
                    return (pos, (cx, cy))

        return ("NONE", (0, 0))

    def stop(self):
        if self.cap and hasattr(self.cap, "release"):
            self.cap.release()


class GeminiInteractiveAgent:
    """Integração com a API do Google Gemini para conversação interativa, raciocínio e voz."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model_name = "gemini-1.5-flash"

    def generate_response(self, prompt: str, robot_state_summary: str = "") -> str:
        """Gera resposta contextualizada do robô humanoide."""
        if not self.api_key:
            return f"[Gemini offline] Olá! Estou operando autonomamente. Estado atual: {robot_state_summary}."

        full_prompt = (
            "Você é o robô humanoide autônomo interativo operando em um tablet Android com Arduino Nano. "
            f"Estado dos seus sensores e servos: {robot_state_summary}. "
            f"Entrada do usuário/ambiente: '{prompt}'. "
            "Responda de forma concisa, inteligente e amigável em português."
        )

        try:
            # Suporte genérico para requisição HTTP ou SDK se disponível
            import urllib.request
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.api_key}"
            payload = json.dumps({
                "contents": [{"parts": [{"text": full_prompt}]}]
            }).encode('utf-8')

            req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                text = result['candidates'][0]['content']['parts'][0]['text']
                return text.strip()
        except Exception as e:
            logging.error(f"Erro ao consultar Gemini API: {e}")
            return f"[Gemini erro] Modo autônomo ativo. Estado: {robot_state_summary}."


class HumanoidRobotDisplay:
    """Interface gráfica/terminal no tablet ("Cara do Robô" e tela de configuração)."""

    FACES = {
        "HAPPY": "  ( ^ _ ^ )  \n  [  ===  ]  ",
        "LOOKING": "  ( o _ o )  \n  [  ---  ]  ",
        "GRABBING": "  ( > _ < )  \n  [  ==O  ]  ",
        "AVOIDING": r"  ( O _ O! ) \n  [  / \  ]  ",
        "NEUTRAL": "  ( - _ - )  \n  [  ---  ]  "
    }

    def render_robot_face(self, face_key: str, status_msg: str):
        face = self.FACES.get(face_key, self.FACES["NEUTRAL"])
        print("\n" + "="*40)
        print("          HUMANOID ROBOT FACE           ")
        print("="*40)
        print(face)
        print("-" * 40)
        print(f"Status: {status_msg}")
        print("="*40 + "\n")

    def render_config_menu(self):
        print("\n--- MENU DE CONFIGURAÇÃO MANUAL (TABLET) ---")
        print("1. Ajustar Chave de API do Gemini")
        print("2. Testar Movimento dos Servos (Olhar / Pega / Desvia)")
        print("3. Visualizar Tabela Q (Aprendizado por Reforço)")
        print("4. Resetar Aprendizado (Limpar q_table.json)")
        print("5. Retornar ao Modo Autônomo")
        print("--------------------------------------------")


class HumanoidRobotController:
    """Controlador orquestrador do robô humanoide."""

    def __init__(self, serial_port: str = "/dev/ttyUSB0", mock: bool = False):
        self.serial = RobotSerialInterface(port=serial_port, mock=mock)
        self.rl_agent = QLearningAgent()
        self.vision = VisionSystem()
        self.gemini = GeminiInteractiveAgent()
        self.display = HumanoidRobotDisplay()

        self.grabbed_object = False
        self.mode = "AUTONOMOUS"  # AUTONOMOUS, MANUAL, INTERACTIVE

    def get_distance_state(self, dist_cm: float) -> str:
        if dist_cm < 15.0:
            return "NEAR"
        elif dist_cm < 45.0:
            return "MEDIUM"
        else:
            return "FAR"

    def execute_action(self, action: str):
        """Mapeia a ação do agente RL para movimentos nos servos do Arduino Nano."""
        if action == "LOOK_CENTER":
            self.serial.send_servo(0, 90) # Pan
            self.serial.send_servo(1, 90) # Tilt
        elif action == "LOOK_LEFT":
            self.serial.send_servo(0, 45)
        elif action == "LOOK_RIGHT":
            self.serial.send_servo(0, 135)
        elif action == "GRAB_OBJECT":
            self.serial.send_servo(2, 45)  # Braço esquerdo desce
            self.serial.send_servo(3, 45)  # Braço direito desce
            self.serial.send_servo(4, 120) # Garra fecha
            self.grabbed_object = True
        elif action == "RELEASE_OBJECT":
            self.serial.send_servo(4, 30)  # Garra abre
            self.grabbed_object = False
        elif action == "MOVE_FORWARD":
            self.serial.send_servo(5, 120) # Perna avança
        elif action == "MOVE_BACKWARD":
            self.serial.send_servo(5, 60)
        elif action == "TURN_LEFT":
            self.serial.send_servo(5, 30)
        elif action == "TURN_RIGHT":
            self.serial.send_servo(5, 150)
        elif action == "AVOID_OBSTACLE":
            self.serial.send_servo(5, 45)  # Desvia
            self.serial.send_servo(0, 135) # Olha para o lado oposto

    def compute_reward(self, prev_dist_state: str, action: str, current_dist_state: str, vision_target: str) -> float:
        """Calcula a recompensa do reforço baseada na segurança e objetivo."""
        reward = 0.0

        # Penalidade severa por colisão próxima ao tentar avançar
        if prev_dist_state == "NEAR" and action == "MOVE_FORWARD":
            reward -= 10.0

        # Recompensa por desviar de obstáculos quando muito próximo
        if prev_dist_state == "NEAR" and action in ["AVOID_OBSTACLE", "TURN_LEFT", "TURN_RIGHT", "MOVE_BACKWARD"]:
            reward += 5.0

        # Recompensa por olhar e pegar objeto quando detectado
        if vision_target != "NONE" and action in ["LOOK_CENTER", "GRAB_OBJECT"]:
            reward += 8.0

        # Recompensa leve por explorar com segurança em distância longe/média
        if current_dist_state in ["MEDIUM", "FAR"] and action == "MOVE_FORWARD":
            reward += 1.0

        return reward

    def step(self):
        """Executa um ciclo do loop autônomo."""
        # 1. Leitura de sensores e visão
        dist_cm = self.serial.request_ping()
        dist_state = self.get_distance_state(dist_cm)
        vision_target, _ = self.vision.process_frame()

        # 2. Formatar estado RL
        state = self.rl_agent._get_state_key(dist_state, vision_target, self.grabbed_object)

        # 3. Escolher e executar ação
        action = self.rl_agent.choose_action(state)
        self.execute_action(action)

        # 4. Observar novo estado e calcular recompensa
        new_dist_cm = self.serial.request_ping()
        new_dist_state = self.get_distance_state(new_dist_cm)
        new_vision_target, _ = self.vision.process_frame()
        next_state = self.rl_agent._get_state_key(new_dist_state, new_vision_target, self.grabbed_object)

        reward = self.compute_reward(dist_state, action, new_dist_state, vision_target)

        # 5. Atualizar Q-Learning e persistir
        self.rl_agent.update(state, action, reward, next_state)
        self.rl_agent.save()

        # 6. Atualizar tela do tablet
        face_key = "HAPPY"
        if dist_state == "NEAR":
            face_key = "AVOIDING"
        elif self.grabbed_object:
            face_key = "GRABBING"
        elif vision_target != "NONE":
            face_key = "LOOKING"

        status = f"Dist: {dist_cm:.1f}cm | Visao: {vision_target} | Acao: {action} | Recompensa: {reward:.1f}"
        self.display.render_robot_face(face_key, status)

    def run_interactive_prompt(self, user_text: str) -> str:
        """Processa interação por texto/voz com o robô."""
        summary = f"Dist: {self.serial.last_distance}cm, Grabbed: {self.grabbed_object}"
        response = self.gemini.generate_response(user_text, summary)
        return response

    def shutdown(self):
        self.rl_agent.save()
        self.vision.stop()
        self.serial.close()


if __name__ == "__main__":
    print("Iniciando Controlador do Robô Humanoide no Pydroid 3...")
    controller = HumanoidRobotController(mock=True)
    try:
        # Roda alguns ciclos de teste
        for i in range(5):
            print(f"\n--- Ciclo Autônomo {i+1} ---")
            controller.step()
            time.sleep(0.5)

        # Exemplo de interação por voz/texto com Gemini
        resp = controller.run_interactive_prompt("Olá robô, qual é sua função?")
        print(f"\nResposta Interativa do Robô: {resp}\n")
    finally:
        controller.shutdown()
