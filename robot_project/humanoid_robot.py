#!/usr/bin/env python3
"""
Humanoid Robot Main Controller (Pydroid 3 / Android Tablet + Arduino Nano)

Este script integra:
 1. Comunicação Serial USB OTG com Arduino Nano (Envio de movimentos, controle de servos e leitura ultrassônica).
 2. Aprendizado por Reforço (Q-Learning) para tomada de decisão autônoma (Avançar, Desviar, Pegar objeto).
 3. Memória Persistente em formato JSON (Armazena tabela Q, histórico de interações e estados do robô).
 4. Visão Computacional Básica com OpenCV (Simulada/Real para detecção de objetos/cor e rastreamento).
 5. Interação Gemini / Voz (Assistente interativo inteligente para conversa e comandos avançados).
"""

import os
import time
import json
import random
import logging
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Tentar importar pyserial, opencv, e google.generativeai com fallbacks/mocks para permitir execuções flexíveis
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

try:
    import google.generativeai as genai
except ImportError:
    genai = None


class ArduinoBridge:
    """
    Gerencia a comunicação serial USB OTG entre o Pydroid 3 (Android) e o Arduino Nano.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock or (serial is None)
        self.ser = None
        self.last_distance = 100.0  # cm

        if not self.mock:
            try:
                self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
                time.sleep(2)  # Aguarda reinicialização do Arduino
                logging.info(f"Conectado ao Arduino na porta {self.port}")
            except Exception as e:
                logging.warning(f"Não foi possível abrir a porta serial {self.port}: {e}. Ativando modo MOCK.")
                self.mock = True

    def send_command(self, cmd: str) -> str:
        """Envia um comando formatado via serial e aguarda resposta se disponível."""
        if self.mock:
            logging.info(f"[MOCK SERIAL SEND]: {cmd}")
            if cmd == "PING":
                return "PONG"
            if cmd.startswith("MOVE:"):
                return f"ACK:{cmd.split(':')[1]}"
            if cmd.startswith("GRAB:"):
                return f"ACK:{cmd.split(':')[1]}"
            return "ACK:MOCK"

        try:
            full_cmd = f"{cmd.strip()}\n"
            self.ser.write(full_cmd.encode("utf-8"))
            self.ser.flush()
            time.sleep(0.05)
            if self.ser.in_waiting > 0:
                response = self.ser.readline().decode("utf-8", errors="ignore").strip()
                return response
            return "ACK:NO_RESPONSE"
        except Exception as e:
            logging.error(f"Erro ao enviar comando serial '{cmd}': {e}")
            return f"ERR:{e}"

    def update_sensors(self) -> float:
        """Lê mensagens seriais recebidas (ex: leituras automáticas DIST:<val>)."""
        if self.mock:
            # Em modo mock, simula distâncias aleatórias plausíveis
            return self.last_distance

        try:
            while self.ser and self.ser.in_waiting > 0:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if line.startswith("DIST:"):
                    try:
                        self.last_distance = float(line.split(":")[1])
                    except ValueError:
                        pass
        except Exception as e:
            logging.error(f"Erro ao atualizar sensores via serial: {e}")

        return self.last_distance

    def close(self):
        if self.ser and not self.mock:
            self.ser.close()


class PersistentMemory:
    """
    Gerencia a memória persistente do robô em formato JSON.
    Guarda histórico de episódios, conhecimentos gerais e diálogos.
    """

    def __init__(self, filepath: str = "robot_memory.json"):
        self.filepath = filepath
        self.data: Dict[str, Any] = {
            "name": "Robô Humanoide Autônomo",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "interaction_history": [],
            "learned_facts": {},
            "total_episodes": 0
        }
        self.load()

    def load(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
                logging.info(f"Memória carregada de {self.filepath}")
            except Exception as e:
                logging.error(f"Erro ao carregar memória: {e}")

    def save(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            logging.info(f"Memória salva em {self.filepath}")
        except Exception as e:
            logging.error(f"Erro ao salvar memória: {e}")

    def log_interaction(self, user_input: str, response: str):
        self.data["interaction_history"].append({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "user": user_input,
            "robot": response
        })
        self.save()

    def set_fact(self, key: str, value: Any):
        self.data["learned_facts"][key] = value
        self.save()

    def get_fact(self, key: str, default: Any = None) -> Any:
        return self.data["learned_facts"].get(key, default)


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) para ações autônomas do robô humanoide.
    Estados: (estado_distancia, objeto_visivel)
    Ações: ['WALK_FWD', 'WALK_BWD', 'TURN_LEFT', 'TURN_RIGHT', 'GRAB_OBJECT', 'STOP']
    """

    def __init__(self, actions: List[str], q_table_file: str = "q_table.json",
                 alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2):
        self.actions = actions
        self.q_table_file = q_table_file
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (Epsilon-greedy)
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def load_q_table(self):
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                logging.info(f"Q-Table carregada de {self.q_table_file}")
            except Exception as e:
                logging.error(f"Erro ao carregar Q-Table: {e}")

    def save_q_table(self):
        try:
            with open(self.q_table_file, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2, ensure_ascii=False)
            logging.info(f"Q-Table salva em {self.q_table_file}")
        except Exception as e:
            logging.error(f"Erro ao salvar Q-Table: {e}")

    def _get_q_values(self, state_str: str) -> Dict[str, float]:
        if state_str not in self.q_table:
            self.q_table[state_str] = {action: 0.0 for action in self.actions}
        return self.q_table[state_str]

    def choose_action(self, state_str: str) -> str:
        """Ação Epsilon-Greedy."""
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        q_vals = self._get_q_values(state_str)
        max_v = max(q_vals.values())
        best_actions = [a for a, v in q_vals.items() if v == max_v]
        return random.choice(best_actions)

    def learn(self, state_str: str, action: str, reward: float, next_state_str: str):
        """Atualização de Q-Value usando a equação de Bellman."""
        q_vals = self._get_q_values(state_str)
        next_q_vals = self._get_q_values(next_state_str)

        max_next_q = max(next_q_vals.values()) if next_q_vals else 0.0
        current_q = q_vals.get(action, 0.0)

        # Atualização Q-learning: Q(s,a) = Q(s,a) + alpha * [r + gamma * max_a' Q(s', a') - Q(s,a)]
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state_str][action] = round(new_q, 4)
        self.save_q_table()


class VisionSystem:
    """
    Sistema de Visão Computacional com OpenCV.
    Identifica cores/objetos da câmera do tablet.
    """

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None

    def capture_and_detect_target(self) -> Dict[str, Any]:
        """
        Captura frame da câmera e detecta presença de objeto de interesse (ex: cor viva/alvo).
        Retorna dicionário informando se encontrou o objeto e suas coordenadas aproximadas.
        """
        if cv2 is None:
            # Fallback simulado caso OpenCV não esteja instalado
            return {"detected": False, "center_x": 0, "center_y": 0, "area": 0}

        try:
            if self.cap is None:
                self.cap = cv2.VideoCapture(self.camera_index)

            ret, frame = self.cap.read()
            if not ret or frame is None:
                return {"detected": False, "center_x": 0, "center_y": 0, "area": 0}

            # Converte para HSV para detecção de cor (ex: Vermelho/Azul/Objeto)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            # Faixa de cor exemplo (Vermelho)
            lower_red = np.array([0, 120, 70])
            upper_red = np.array([10, 255, 255])
            mask = cv2.inRange(hsv, lower_red, upper_red)

            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                c = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(c)
                if area > 500:  # limiar de área
                    M = cv2.moments(c)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m01"] / M["m00"])
                        return {"detected": True, "center_x": cx, "center_y": cy, "area": area}

            return {"detected": False, "center_x": 0, "center_y": 0, "area": 0}
        except Exception as e:
            logging.error(f"Erro no sistema de visão: {e}")
            return {"detected": False, "center_x": 0, "center_y": 0, "area": 0}

    def release(self):
        if self.cap:
            self.cap.release()
            self.cap = None


class GeminiVoiceAssistant:
    """
    Interface de Linguagem e Voz com Google Gemini API.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = None

        if genai and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-pro")
                logging.info("Google Gemini API configurada com sucesso!")
            except Exception as e:
                logging.warning(f"Erro ao inicializar Gemini API: {e}")

    def generate_response(self, prompt: str, memory_context: str = "") -> str:
        if not self.model:
            return f"[Modo Offline]: Recebi sua mensagem '{prompt}'. Meu cérebro Gemini está desconectado."

        try:
            full_prompt = (
                "Você é o cérebro de um robô humanoide autônomo e interativo em português.\n"
                f"Contexto de Memória: {memory_context}\n"
                f"Usuário: {prompt}\n"
                "Robô:"
            )
            response = self.model.generate_content(full_prompt)
            return response.text.strip()
        except Exception as e:
            logging.error(f"Erro na consulta Gemini: {e}")
            return f"Desculpe, tive uma falha ao processar a resposta: {e}"


class HumanoidRobotController:
    """
    Controlador Principal que orquestra Robô, Memória, Reforço, Visão e Gemini API.
    """

    def __init__(self, mock_serial: bool = False):
        self.arduino = ArduinoBridge(mock=mock_serial)
        self.memory = PersistentMemory()
        self.vision = VisionSystem()
        self.gemini = GeminiVoiceAssistant()

        self.actions = ['WALK_FWD', 'WALK_BWD', 'TURN_LEFT', 'TURN_RIGHT', 'GRAB_OBJECT', 'STOP']
        self.agent = QLearningAgent(actions=self.actions)

    def get_state_string(self, distance: float, target_detected: bool) -> str:
        """Categoriza os dados de sensor em um estado discreto para a Q-Table."""
        if distance < 15.0:
            dist_cat = "OBSTACLE_VERY_CLOSE"
        elif distance < 40.0:
            dist_cat = "OBSTACLE_NEAR"
        else:
            dist_cat = "PATH_CLEAR"

        obj_cat = "TARGET_VISIBLE" if target_detected else "NO_TARGET"
        return f"{dist_cat}_{obj_cat}"

    def execute_action(self, action: str):
        """Envia comandos para o Arduino dependendo da ação escolhida."""
        if action == "WALK_FWD":
            self.arduino.send_command("MOVE:WALK_FWD")
        elif action == "WALK_BWD":
            self.arduino.send_command("MOVE:WALK_BWD")
        elif action == "TURN_LEFT":
            self.arduino.send_command("MOVE:TURN_LEFT")
        elif action == "TURN_RIGHT":
            self.arduino.send_command("MOVE:TURN_RIGHT")
        elif action == "GRAB_OBJECT":
            self.arduino.send_command("GRAB:CLOSE")
        elif action == "STOP":
            self.arduino.send_command("MOVE:STOP")

    def evaluate_reward(self, prev_state: str, action: str, new_distance: float, target_detected: bool) -> float:
        """Função de Recompensa para o Aprendizado por Reforço."""
        reward = 0.0

        # Penalidade pesada para colisão / obstáculo muito próximo se tentar caminhar para frente
        if new_distance < 15.0:
            if action == "WALK_FWD":
                reward -= 10.0
            elif action in ["TURN_LEFT", "TURN_RIGHT", "WALK_BWD"]:
                reward += 5.0  # Recompensa por desviar
        elif 15.0 <= new_distance < 40.0:
            if action == "WALK_FWD":
                reward -= 2.0
            elif action in ["TURN_LEFT", "TURN_RIGHT"]:
                reward += 2.0

        # Recompensa para alcance de objetivo / garra
        if target_detected:
            if action == "GRAB_OBJECT" and new_distance < 20.0:
                reward += 15.0  # Recompensa máxima por pegar objeto quando próximo
            elif action == "WALK_FWD":
                reward += 3.0   # Recompensa por se aproximar do alvo

        return reward

    def run_autonomous_step(self):
        """Executa um ciclo do loop de controle autônomo com Q-Learning."""
        distance = self.arduino.update_sensors()
        vision_data = self.vision.capture_and_detect_target()
        target_detected = vision_data["detected"]

        current_state = self.get_state_string(distance, target_detected)
        action = self.agent.choose_action(current_state)

        logging.info(f"Estado Atual: {current_state} -> Ação Escolhida: {action}")
        self.execute_action(action)

        time.sleep(0.3)

        # Atualização do próximo estado e feedback de recompensa
        new_distance = self.arduino.update_sensors()
        new_vision = self.vision.capture_and_detect_target()
        next_state = self.get_state_string(new_distance, new_vision["detected"])

        reward = self.evaluate_reward(current_state, action, new_distance, new_vision["detected"])
        self.agent.learn(current_state, action, reward, next_state)

        logging.info(f"Recompensa: {reward} | Próximo Estado: {next_state}")

    def process_voice_interaction(self, text_input: str) -> str:
        """Processa entrada de texto/voz do usuário usando Gemini e Memória."""
        context = f"Ações conhecidas: {self.actions}. Episódios: {len(self.memory.data['interaction_history'])}"
        response = self.gemini.generate_response(text_input, memory_context=context)
        self.memory.log_interaction(text_input, response)
        return response

    def cleanup(self):
        self.arduino.close()
        self.vision.release()


if __name__ == "__main__":
    print("=== Iniciando Robô Humanoide Autônomo (Pydroid 3) ===")
    robot = HumanoidRobotController(mock_serial=True)
    try:
        print("Executando 3 passos de demonstração autônoma...")
        for i in range(3):
            print(f"\n--- Passo Autônomo {i+1} ---")
            robot.run_autonomous_step()

        print("\n--- Teste de Voz/Interação com Gemini ---")
        resposta = robot.process_voice_interaction("Olá Robô! Como você aprende a desviar de obstáculos?")
        print(f"Resposta do Robô: {resposta}")

    finally:
        robot.cleanup()
        print("Finalizado com sucesso.")
