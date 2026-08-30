"""
Humanoid Robot Controller - Pydroid 3 & Arduino Nano Integration

Este módulo é o controlador central do robô humanoide autônomo.
Funcionalidades principais:
1. Comunicação Serial com Arduino Nano via USB OTG (com fallback simulado para testes).
2. Visão Computacional (OpenCV) para detecção de objetos/faces ("olhar" e "rastrear").
3. Aprendizado por Reforço (Q-Learning) com persistência em JSON (`q_table.json`).
4. Integração com a API Google Gemini para voz, raciocínio e conversação interativa.
"""

import json
import os
import random
import time
import urllib.request
import urllib.parse
from typing import Dict, List, Tuple, Optional

try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) com memória persistente JSON.
    """
    def __init__(self, actions: List[str], alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2, filepath: str = "q_table.json"):
        self.actions = actions
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.filepath = filepath
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def get_q_values(self, state: str) -> Dict[str, float]:
        if state not in self.q_table:
            self.q_table[state] = {action: 0.0 for action in self.actions}
        return self.q_table[state]

    def choose_action(self, state: str) -> str:
        q_values = self.get_q_values(state)
        if random.random() < self.epsilon:
            return random.choice(self.actions)
        # Seleciona ação com maior valor Q
        max_val = max(q_values.values())
        best_actions = [a for a, q in q_values.items() if q == max_val]
        return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        q_values = self.get_q_values(state)
        next_q_values = self.get_q_values(next_state)
        max_next_q = max(next_q_values.values()) if next_q_values else 0.0

        current_q = q_values.get(action, 0.0)
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q
        self.save_q_table()

    def save_q_table(self):
        try:
            with open(self.filepath, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[RL] Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
                print(f"[RL] Q-table carregada com {len(self.q_table)} estados.")
            except Exception as e:
                print(f"[RL] Erro ao carregar Q-table, iniciando nova: {e}")
                self.q_table = {}


class SerialBridge:
    """
    Ponte de Comunicação Serial com o Arduino Nano (com modo simulado).
    """
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, simulated: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.simulated = simulated or (serial is None)
        self.ser = None
        self.last_distance = 100.0  # Distância padrão em cm

        if not self.simulated:
            try:
                self.ser = serial.Serial(port, baudrate, timeout=1)
                time.sleep(2)  # Aguardar reset do Arduino
                print(f"[Serial] Conectado na porta {port}")
            except Exception as e:
                print(f"[Serial] Falha ao abrir porta {port}: {e}. Ativando modo simulado.")
                self.simulated = True

    def send_command(self, cmd: str) -> bool:
        if self.simulated:
            print(f"[Serial Simulado] Enviar comando: {cmd}")
            return True
        try:
            self.ser.write((cmd + "\n").encode('utf-8'))
            return True
        except Exception as e:
            print(f"[Serial] Erro ao enviar comando: {e}")
            return False

    def move_servo(self, servo_id: int, angle: int) -> bool:
        return self.send_command(f"MOVE:{servo_id},{angle}")

    def execute_action(self, action: str) -> bool:
        return self.send_command(f"ACTION:{action}")

    def read_telemetry(self) -> Optional[str]:
        if self.simulated:
            # Simula flutuação leve de distância
            self.last_distance = max(5.0, min(300.0, self.last_distance + random.uniform(-5.0, 5.0)))
            return f"DIST:{int(self.last_distance)}"
        try:
            if self.ser and self.ser.in_waiting > 0:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                if line.startswith("DIST:"):
                    try:
                        self.last_distance = float(line.split(":")[1])
                    except ValueError:
                        pass
                return line
        except Exception as e:
            print(f"[Serial] Erro na leitura: {e}")
        return None

    def close(self):
        if self.ser and not self.simulated:
            self.ser.close()


class VisionSystem:
    """
    Sistema de Visão Computacional usando OpenCV (com fallback simulado).
    """
    def __init__(self, camera_index: int = 0, simulated: bool = False):
        self.simulated = simulated or (cv2 is None)
        self.cap = None
        if not self.simulated:
            try:
                self.cap = cv2.VideoCapture(camera_index)
                if not self.cap.isOpened():
                    print("[Visão] Não foi possível abrir a câmera. Ativando modo simulado.")
                    self.simulated = True
            except Exception as e:
                print(f"[Visão] Erro de inicialização da câmera: {e}. Modo simulado ativo.")
                self.simulated = True

    def detect_target(self) -> Tuple[bool, int, int, Tuple[int, int]]:
        """
        Retorna (target_detected, center_x, center_y, frame_shape).
        """
        if self.simulated:
            # Rastreamento simulado
            detected = random.choice([True, False])
            x = random.randint(100, 540) if detected else 0
            y = random.randint(100, 380) if detected else 0
            return detected, x, y, (480, 640)

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return False, 0, 0, (480, 640)

        h, w, _ = frame.shape
        # Exemplo simples: Detecção por cor (ex: Objeto Vermelho/Laranja para pegar)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lower_red1 = np.array([0, 120, 70])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 120, 70])
        upper_red2 = np.array([180, 255, 255])

        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            c = max(contours, key=cv2.contourArea)
            if cv2.contourArea(c) > 500:
                M = cv2.moments(c)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return True, cx, cy, (h, w)

        return False, 0, 0, (h, w)

    def release(self):
        if self.cap and not self.simulated:
            self.cap.release()


class GeminiVoiceBrain:
    """
    Integração com a API do Google Gemini para Inteligência Vocal e Conversação.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    def chat(self, user_prompt: str) -> str:
        if not self.api_key:
            return f"[Gemini Simulado] Recebi sua mensagem: '{user_prompt}'. (Configure GEMINI_API_KEY para respostas reais)."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        data = {
            "contents": [{
                "parts": [{"text": f"Você é o robô humanoide autônomo. Responda de forma curta e simpática em português: {user_prompt}"}]
            }]
        }

        try:
            req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                result = json.loads(response.read().decode('utf-8'))
                text = result['candidates'][0]['content']['parts'][0]['text']
                return text.strip()
        except Exception as e:
            return f"[Gemini Erro] Não foi possível conectar ao Gemini: {e}"


class HumanoidRobot:
    """
    Classe principal do Robô Humanoide Autônomo.
    """
    ACTIONS = ["forward", "turn_left", "turn_right", "grab", "look_left", "look_right", "look_center", "stop"]

    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None, simulated: bool = False):
        self.serial = SerialBridge(port=serial_port, simulated=simulated)
        self.vision = VisionSystem(simulated=simulated)
        self.rl_agent = QLearningAgent(actions=self.ACTIONS)
        self.brain = GeminiVoiceBrain(api_key=gemini_api_key)
        self.running = False

    def get_current_state(self) -> Tuple[str, float, bool]:
        # Leitura de telemetria serial
        self.serial.read_telemetry()
        dist = self.serial.last_distance

        # Leitura da visão
        target_found, cx, cy, shape = self.vision.detect_target()

        # Discretização do estado
        if dist < 15.0:
            dist_state = "CLOSE_OBSTACLE"
        elif dist < 40.0:
            dist_state = "MEDIUM_OBSTACLE"
        else:
            dist_state = "CLEAR"

        if target_found:
            w = shape[1]
            if cx < w * 0.4:
                vision_state = "TARGET_LEFT"
            elif cx > w * 0.6:
                vision_state = "TARGET_RIGHT"
            else:
                vision_state = "TARGET_CENTER"
        else:
            vision_state = "NO_TARGET"

        state_str = f"{dist_state}_{vision_state}"
        return state_str, dist, target_found

    def calculate_reward(self, old_state: str, action: str, new_state: str, dist: float, target_found: bool) -> float:
        reward = 0.0

        # Penalidade por colisão/obstáculo muito próximo
        if dist < 15.0:
            if action == "forward":
                reward -= 10.0
            elif action in ["turn_left", "turn_right"]:
                reward += 5.0
        # Recompensa por desviar ou navegar livremente
        elif dist >= 40.0:
            if action == "forward":
                reward += 2.0

        # Recompensa por pegar objeto visível no centro
        if "TARGET_CENTER" in new_state:
            if action == "grab":
                reward += 20.0
            elif action == "stop":
                reward += 2.0
        elif "TARGET_LEFT" in new_state and action == "look_left":
            reward += 3.0
        elif "TARGET_RIGHT" in new_state and action == "look_right":
            reward += 3.0

        return reward

    def step(self) -> Dict[str, str]:
        current_state, dist, target_found = self.get_current_state()
        action = self.rl_agent.choose_action(current_state)

        # Executa ação via hardware
        self.serial.execute_action(action)

        # Pequena pausa para execução do movimento
        time.sleep(0.1)

        next_state, next_dist, next_target = self.get_current_state()
        reward = self.calculate_reward(current_state, action, next_state, next_dist, next_target)

        # Atualiza aprendizado por reforço
        self.rl_agent.learn(current_state, action, reward, next_state)

        return {
            "state": current_state,
            "action": action,
            "reward": str(reward),
            "next_state": next_state,
            "distance": f"{dist:.1f}cm"
        }

    def voice_interact(self, prompt: str) -> str:
        response = self.brain.chat(prompt)
        print(f"[Robô Resposta]: {response}")
        return response

    def shutdown(self):
        self.serial.execute_action("stop")
        self.serial.close()
        self.vision.release()
        print("[Robô] Desligado com sucesso.")


if __name__ == "__main__":
    print("=== Inicializando Controlador do Robô Humanoide ===")
    robot = HumanoidRobot(simulated=True)
    try:
        for i in range(5):
            res = robot.step()
            print(f"Passo {i+1}: Estado={res['state']} | Ação={res['action']} | Recompensa={res['reward']} | Dist={res['distance']}")

        reply = robot.voice_interact("Olá Robô, qual é o seu objetivo hoje?")
        print(f"Voz: {reply}")
    finally:
        robot.shutdown()
