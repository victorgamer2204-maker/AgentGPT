#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Controlador Principal do Robô Humanoide Autônomo para Pydroid 3 / Android
--------------------------------------------------------------------------
Integração de:
 - Aprendizado por Reforço (Q-Learning) com memória persistente JSON
 - Visão Computacional (OpenCV) para desvio, percepção e foco do olhar
 - Inteligência Artificial Conversacional e Raciocínio (Google Gemini API)
 - Comunicação Serial Bidirecional via USB OTG com Arduino Nano
"""

import os
import sys
import json
import time
import random
import urllib.request
import urllib.error
import numpy as np

# Tentar importar OpenCV e serial com tratamento gracioso de erros para simulação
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
    Agente de Aprendizado por Reforço baseado em Q-Learning
    com suporte à persistência de estado em JSON.
    """
    def __init__(self, actions=None, alpha=0.1, gamma=0.9, epsilon=0.2, q_table_file="q_table.json", memory_file="memory.json"):
        if actions is None:
            self.actions = ['MOVE_FORWARD', 'MOVE_BACKWARD', 'TURN_LEFT', 'TURN_RIGHT', 'GRAB_OBJECT', 'LOOK_AROUND', 'STOP']
        else:
            self.actions = actions

        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração
        self.q_table_file = q_table_file
        self.memory_file = memory_file
        self.q_table = {}
        self.short_term_memory = []

        self.load_memory()

    def get_state_key(self, distance_cm, object_position, head_pan):
        """
        Discretiza o estado contínuo do ambiente em uma chave string legível.
        - distance_cm: 'PERIGO' (<15), 'PROXIMO' (15-35), 'SEGURO' (>=35)
        - object_position: 'NENHUM', 'ESQUERDA', 'CENTRO', 'DIREITA'
        - head_pan: 'ESQUERDA' (<60), 'CENTRO' (60-120), 'DIREITA' (>120)
        """
        if distance_cm < 15:
            dist_cat = "PERIGO"
        elif distance_cm < 35:
            dist_cat = "PROXIMO"
        else:
            dist_cat = "SEGURO"

        obj_cat = object_position.upper() if object_position else "NENHUM"

        if head_pan < 60:
            pan_cat = "ESQUERDA"
        elif head_pan > 120:
            pan_cat = "DIREITA"
        else:
            pan_cat = "CENTRO"

        return f"D:{dist_cat}|OBJ:{obj_cat}|PAN:{pan_cat}"

    def get_q_values(self, state_key):
        if state_key not in self.q_table:
            self.q_table[state_key] = {action: 0.0 for action in self.actions}
        return self.q_table[state_key]

    def choose_action(self, state_key):
        """Escolhe uma ação usando a política Epsilon-Greedy."""
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        q_vals = self.get_q_values(state_key)
        max_val = max(q_vals.values())
        best_actions = [a for a, q in q_vals.items() if q == max_val]
        return random.choice(best_actions)

    def learn(self, state_key, action, reward, next_state_key):
        """Atualiza a tabela Q e registra na memória persistente."""
        q_vals = self.get_q_values(state_key)
        next_q_vals = self.get_q_values(next_state_key)

        best_next_q = max(next_q_vals.values())
        q_vals[action] += self.alpha * (reward + self.gamma * best_next_q - q_vals[action])

        # Registrar evento na memória de curto prazo
        memory_entry = {
            "timestamp": time.time(),
            "state": state_key,
            "action": action,
            "reward": reward,
            "next_state": next_state_key
        }
        self.short_term_memory.append(memory_entry)
        if len(self.short_term_memory) > 100:
            self.short_term_memory.pop(0)

        self.save_memory()

    def save_memory(self):
        """Salva a Q-Table e o histórico de memória em arquivos JSON."""
        try:
            with open(self.q_table_file, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=2)
            with open(self.memory_file, 'w', encoding='utf-8') as f:
                json.dump(self.short_term_memory, f, indent=2)
        except Exception as e:
            print(f"[ERRO Q-Learning] Falha ao salvar memória: {e}")

    def load_memory(self):
        """Carrega a Q-Table e o histórico de memória se existirem."""
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
            except Exception as e:
                print(f"[ERRO Q-Learning] Falha ao carregar Q-Table: {e}")

        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, 'r', encoding='utf-8') as f:
                    self.short_term_memory = json.load(f)
            except Exception as e:
                print(f"[ERRO Q-Learning] Falha ao carregar histórico: {e}")


class SerialBridge:
    """
    Ponte de comunicação serial bidirecional com o Arduino Nano via USB OTG.
    Possui modo simulado transparente para testes sem hardware conectado.
    """
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, simulated=False):
        self.simulated = simulated
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self.last_distance = 50.0

        if not self.simulated and serial is not None:
            try:
                self.ser = serial.Serial(port, baudrate, timeout=1)
                time.sleep(2) # Aguardar reset do Arduino
                print(f"[SerialBridge] Conectado ao Arduino na porta {port}")
            except Exception as e:
                print(f"[SerialBridge] Aviso: Não foi possível abrir porta {port}. Mudando para modo simulado. Erro: {e}")
                self.simulated = True
        else:
            self.simulated = True

    def send_command(self, command):
        """Envia um comando serial para o Arduino."""
        cmd_str = f"{command.strip()}\n"
        if self.simulated or self.ser is None:
            # Simular resposta de sucesso
            return {"status": "OK", "command": command, "simulated": True}

        try:
            self.ser.write(cmd_str.encode('utf-8'))
            line = self.ser.readline().decode('utf-8').strip()
            if line:
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    return {"status": "RAW", "response": line}
            return {"status": "NO_RESPONSE"}
        except Exception as e:
            print(f"[SerialBridge] Erro ao enviar comando: {e}")
            return {"status": "ERROR", "message": str(e)}

    def read_telemetry(self):
        """Lê os dados mais recentes transmitidos pelo Arduino."""
        if self.simulated or self.ser is None:
            # Simular flutuação da distância do sensor
            self.last_distance += random.uniform(-2.0, 2.0)
            self.last_distance = max(5.0, min(200.0, self.last_distance))
            return {"distance_cm": round(self.last_distance, 1), "head_pan": 90, "head_tilt": 90}

        try:
            if self.ser.in_waiting > 0:
                line = self.ser.readline().decode('utf-8').strip()
                data = json.loads(line)
                if "telemetry" in data:
                    return data["telemetry"]
                return data
        except Exception:
            pass

        return {"distance_cm": self.last_distance, "head_pan": 90, "head_tilt": 90}


class VisionProcessor:
    """
    Processador de Visão Computacional via OpenCV
    Capacidades: detecção de objetos, rastreamento de cor/posição e estimativa de posição.
    """
    def __init__(self, camera_index=0, simulated=False):
        self.simulated = simulated
        self.camera_index = camera_index
        self.cap = None

        if not self.simulated and cv2 is not None:
            try:
                self.cap = cv2.VideoCapture(camera_index)
                if not self.cap.isOpened():
                    print(f"[Visao] Câmera {camera_index} indisponível. Usando modo simulado.")
                    self.simulated = True
            except Exception as e:
                print(f"[Visao] Erro ao abrir câmera: {e}. Usando modo simulado.")
                self.simulated = True
        else:
            self.simulated = True

    def process_frame(self, frame=None):
        """
        Processa um frame e retorna informações sobre objetos detectados.
        Retorna um dicionário contendo:
         - object_detected: bool
         - position: 'ESQUERDA', 'CENTRO', 'DIREITA', ou 'NENHUM'
         - bbox: tuple (x, y, w, h)
        """
        if frame is None and (self.simulated or self.cap is None or not self.cap.isOpened()):
            # Simulação determinística/aleatória para testes
            has_obj = random.choice([True, True, False])
            pos = random.choice(['ESQUERDA', 'CENTRO', 'DIREITA']) if has_obj else 'NENHUM'
            return {
                "object_detected": has_obj,
                "position": pos,
                "bbox": (100, 100, 50, 50) if has_obj else None,
                "simulated": True
            }

        if frame is None and self.cap is not None:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                return {"object_detected": False, "position": "NENHUM", "bbox": None, "simulated": False}

        if cv2 is None or frame is None:
            return {"object_detected": False, "position": "NENHUM", "bbox": None, "simulated": True}

        # Converter para HSV e detectar objetos coloridos (ex: objeto vermelho)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Intervalo para cor vermelha
        lower_red1 = np.array([0, 120, 70])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 120, 70])
        upper_red2 = np.array([180, 255, 255])

        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        height, width, _ = frame.shape
        object_detected = False
        position = "NENHUM"
        bbox = None

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest_contour) > 300:
                x, y, w, h = cv2.boundingRect(largest_contour)
                object_detected = True
                bbox = (x, y, w, h)
                cx = x + w / 2

                if cx < width / 3:
                    position = "ESQUERDA"
                elif cx > (2 * width) / 3:
                    position = "DIREITA"
                else:
                    position = "CENTRO"

        return {
            "object_detected": object_detected,
            "position": position,
            "bbox": bbox,
            "simulated": False
        }

    def release(self):
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()


class GeminiBrain:
    """
    Integração com a API do Google Gemini para conversação e inteligência de alto nível.
    """
    def __init__(self, api_key=None, model="gemini-1.5-flash"):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.model = model

    def query(self, prompt, context=""):
        """Envia um prompt para o modelo Gemini e retorna a resposta gerada."""
        if not self.api_key:
            return f"[Gemini Offline] Recebido: '{prompt}'. (Configure GEMINI_API_KEY para respostas completas)."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}

        system_instruction = (
            "Você é o robô humanoide autônomo interativo. Responda de forma sucinta, amigável "
            "e inteligente ao usuário em português."
        )
        payload = {
            "contents": [{
                "parts": [{
                    "text": f"{system_instruction}\n\nContexto Atual do Robô: {context}\n\nUsuário: {prompt}"
                }]
            }]
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode('utf-8'),
                headers=headers,
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                text = res_data['candidates'][0]['content']['parts'][0]['text']
                return text.strip()
        except Exception as e:
            return f"[Gemini Offline] Falha de comunicação com a API Gemini: {e}"


class HumanoidRobot:
    """
    Classe principal de controle do Robô Humanoide Autônomo.
    Orquestra o Agente RL, Visão, Comunicação Serial e Inteligência Gemini.
    """
    def __init__(self, simulated=True, gemini_api_key=None):
        self.simulated = simulated
        self.serial = SerialBridge(simulated=simulated)
        self.vision = VisionProcessor(simulated=simulated)
        self.gemini = GeminiBrain(api_key=gemini_api_key)
        self.agent = QLearningAgent()

        self.head_pan = 90
        self.head_tilt = 90
        self.is_running = False

    def calculate_reward(self, state, action, next_state, telemetry, vision_info):
        """
        Função de recompensa para o aprendizado por reforço:
        - Colisão em perigo: recompensa fortemente negativa (-100)
        - Pega objeto quando centralizado: recompensa positiva (+50)
        - Movimento seguro para frente: recompensa positiva (+10)
        - Virar em direção ao objeto detectado: recompensa positiva (+20)
        """
        dist = telemetry.get("distance_cm", 100.0)
        obj_pos = vision_info.get("position", "NENHUM")

        reward = 0.0

        if dist < 15 and action == "MOVE_FORWARD":
            reward -= 100.0
        elif dist >= 35 and action == "MOVE_FORWARD":
            reward += 10.0

        if obj_pos == "CENTRO" and action == "GRAB_OBJECT":
            reward += 50.0

        if obj_pos == "ESQUERDA" and action == "TURN_LEFT":
            reward += 20.0

        if obj_pos == "DIREITA" and action == "TURN_RIGHT":
            reward += 20.0

        return reward

    def execute_action(self, action):
        """Mapeia a ação selecionada em comandos para o Arduino."""
        if action == "MOVE_FORWARD":
            return self.serial.send_command("MOVE:FORWARD")
        elif action == "MOVE_BACKWARD":
            return self.serial.send_command("MOVE:BACKWARD")
        elif action == "TURN_LEFT":
            return self.serial.send_command("MOVE:LEFT")
        elif action == "TURN_RIGHT":
            return self.serial.send_command("MOVE:RIGHT")
        elif action == "GRAB_OBJECT":
            return self.serial.send_command("GRAB:CLOSE")
        elif action == "LOOK_AROUND":
            self.head_pan = (self.head_pan + 30) % 180
            return self.serial.send_command(f"HEAD:{self.head_pan},{self.head_tilt}")
        elif action == "STOP":
            return self.serial.send_command("MOVE:STOP")
        return {"status": "UNKNOWN_ACTION"}

    def step(self):
        """Executa um ciclo completo de percepção -> decisão -> ação -> aprendizado."""
        # 1. Percepção
        telemetry = self.serial.read_telemetry()
        dist = telemetry.get("distance_cm", 100.0)
        vision_info = self.vision.process_frame()
        obj_pos = vision_info.get("position", "NENHUM")

        # 2. Estado Atual
        state_key = self.agent.get_state_key(dist, obj_pos, self.head_pan)

        # 3. Decisão RL
        action = self.agent.choose_action(state_key)

        # 4. Ação no Arduino
        self.execute_action(action)

        # 5. Próxima Percepção & Aprendizado
        next_telemetry = self.serial.read_telemetry()
        next_dist = next_telemetry.get("distance_cm", 100.0)
        next_vision = self.vision.process_frame()
        next_obj_pos = next_vision.get("position", "NENHUM")

        next_state_key = self.agent.get_state_key(next_dist, next_obj_pos, self.head_pan)
        reward = self.calculate_reward(state_key, action, next_state_key, next_telemetry, next_vision)

        # 6. Atualizar Q-Table
        self.agent.learn(state_key, action, reward, next_state_key)

        return {
            "state": state_key,
            "action": action,
            "reward": reward,
            "next_state": next_state_key,
            "telemetry": telemetry,
            "vision": vision_info
        }

    def interact_with_voice(self, user_input):
        """Processa comando ou fala do usuário usando a API do Gemini."""
        telemetry = self.serial.read_telemetry()
        context = f"Distância Obstáculo: {telemetry.get('distance_cm')}cm, Olhar Pan: {self.head_pan}°"
        response = self.gemini.query(user_input, context=context)
        return response

    def run_autonomous_loop(self, iterations=5):
        """Roda o ciclo autônomo por um número definido de iterações."""
        results = []
        for _ in range(iterations):
            step_info = self.step()
            results.append(step_info)
            time.sleep(0.1)
        return results


if __name__ == "__main__":
    print("==================================================")
    print(" Iniciando Robô Humanoide Autônomo (Pydroid 3) ")
    print("==================================================")
    robot = HumanoidRobot(simulated=True)

    print("\nExecuting 3 ciclos de autotreinamento e percepção...")
    history = robot.run_autonomous_loop(iterations=3)
    for i, res in enumerate(history, 1):
        print(f"Ciclo {i}: Estado={res['state']} | Ação={res['action']} | Recompensa={res['reward']}")

    print("\nTestando interação com Gemini Brain...")
    resposta = robot.interact_with_voice("Olá robô, qual é o seu status atual?")
    print(f"Robô respondeu: {resposta}")
