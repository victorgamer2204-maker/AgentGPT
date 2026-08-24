"""
Módulo principal do Robô Humanoide Autônomo.
Suporta comunicação Serial OTG, Aprendizado por Reforço (Q-Learning),
Visão Computacional e Inteligência Conversacional via API Google Gemini.
"""

import json
import math
import os
import random
import time
from typing import Any, Dict, List, Optional, Tuple


class HumanoidRobot:
    """
    Controlador principal do Robô Humanoide Autônomo para Pydroid 3 / Android.
    """

    ACTIONS = ["FORWARD", "BACKWARD", "LEFT", "RIGHT", "STOP", "LOOK_LEFT", "LOOK_RIGHT", "GRAB", "RELEASE"]

    def __init__(
        self,
        port: str = "/dev/ttyUSB0",
        baudrate: int = 115200,
        q_table_path: str = "q_table.json",
        gemini_api_key: Optional[str] = None,
        mock_hardware: bool = False
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.q_table_path = q_table_path
        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY", "")
        self.mock_hardware = mock_hardware

        # Estado da conexão serial
        self.serial_connected = False
        self.serial_conn = None

        # Estado dos sensores e atuadores
        self.last_distance = 100.0 # em cm
        self.head_pan_angle = 90
        self.head_tilt_angle = 90

        # Reinforcement Learning (Q-Learning)
        self.alpha = 0.1  # Taxa de aprendizado
        self.gamma = 0.9  # Fator de desconto
        self.epsilon = 0.2  # Taxa de exploração
        self.q_table: Dict[str, Dict[str, float]] = {}

        self.load_q_table()
        self._init_serial()

    def _init_serial(self) -> None:
        """Inicializa a comunicação serial USB OTG com o Arduino Nano."""
        if self.mock_hardware:
            self.serial_connected = True
            return

        try:
            import serial  # type: ignore
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1)
            self.serial_connected = True
            time.sleep(2)  # Aguarda reinicialização do Arduino Nano
        except Exception:
            self.serial_connected = False

    def send_command(self, cmd: str) -> bool:
        """Envia um comando formatado para o Arduino via Serial."""
        if not cmd.endswith("\n"):
            cmd += "\n"

        if self.mock_hardware or not self.serial_connected:
            return True

        try:
            if self.serial_conn:
                self.serial_conn.write(cmd.encode("utf-8"))
                return True
        except Exception:
            self.serial_connected = False
        return False

    def move(self, direction: str) -> bool:
        """Envia um comando de movimento para o robô."""
        direction = direction.upper()
        if direction not in self.ACTIONS:
            return False

        if direction == "LOOK_LEFT":
            self.head_pan_angle = min(180, self.head_pan_angle + 30)
            return self.send_command(f"SERVO:HEAD_PAN:{self.head_pan_angle}")
        elif direction == "LOOK_RIGHT":
            self.head_pan_angle = max(0, self.head_pan_angle - 30)
            return self.send_command(f"SERVO:HEAD_PAN:{self.head_pan_angle}")

        return self.send_command(f"MOVE:{direction}")

    def read_telemetry(self) -> Optional[str]:
        """Lê linhas enviadas pelo Arduino Nano."""
        if self.mock_hardware or not self.serial_connected or not self.serial_conn:
            return None

        try:
            if self.serial_conn.in_waiting > 0:
                line = self.serial_conn.readline().decode("utf-8", errors="ignore").strip()
                if line.startswith("DIST:"):
                    try:
                        self.last_distance = float(line.split(":")[1])
                    except ValueError:
                        pass
                return line
        except Exception:
            pass
        return None

    # ==================== Q-LEARNING & REINFORCEMENT LEARNING ====================

    def load_q_table(self) -> None:
        """Carrega a tabela Q persistente do arquivo JSON."""
        if os.path.exists(self.q_table_path):
            try:
                with open(self.q_table_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
            except Exception:
                self.q_table = {}
        else:
            self.q_table = {}

    def save_q_table(self) -> None:
        """Salva a tabela Q atual em arquivo JSON para memória persistente."""
        try:
            with open(self.q_table_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception:
            pass

    def get_state(self, distance: float, target_detected: bool = False) -> str:
        """
        Discretiza os sensores do robô em um estado simbólico.
        """
        if distance < 15.0:
            dist_state = "VERY_CLOSE"
        elif distance < 35.0:
            dist_state = "CLOSE"
        else:
            dist_state = "CLEAR"

        target_state = "TARGET_VISIBLE" if target_detected else "NO_TARGET"
        return f"{dist_state}_{target_state}"

    def get_q_value(self, state: str, action: str) -> float:
        """Retorna o valor Q para o par (estado, ação)."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}
        return self.q_table[state].get(action, 0.0)

    def choose_action(self, state: str) -> str:
        """
        Seleciona a próxima ação utilizando uma política Epsilon-Greedy.
        """
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}

        # Exploração vs Explotação
        if random.random() < self.epsilon:
            return random.choice(self.ACTIONS)
        else:
            max_val = max(self.q_table[state].values())
            best_actions = [a for a, q in self.q_table[state].items() if q == max_val]
            return random.choice(best_actions)

    def update_q(self, state: str, action: str, reward: float, next_state: str) -> None:
        """
        Atualiza a Q-table usando a fórmula Bellman de Q-Learning.
        """
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.ACTIONS}

        current_q = self.q_table[state][action]
        max_next_q = max(self.q_table[next_state].values())

        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = round(new_q, 4)

        self.save_q_table()

    def calculate_reward(self, state: str, action: str, distance: float, target_detected: bool = False) -> float:
        """
        Calcula a recompensa com base no resultado da ação e leitura de sensores.
        """
        reward = 0.0

        if "VERY_CLOSE" in state:
            if action in ["LEFT", "RIGHT", "BACKWARD"]:
                reward += 10.0  # Boa ação: desviar de obstáculo próximo
            elif action == "FORWARD":
                reward -= 20.0  # Colisão iminente
        elif "CLOSE" in state:
            if action in ["LEFT", "RIGHT"]:
                reward += 5.0
            elif action == "FORWARD":
                reward -= 5.0
        elif "CLEAR" in state:
            if action == "FORWARD":
                reward += 2.0   # Mover-se livremente
            elif action == "STOP":
                reward -= 1.0

        if target_detected:
            if action == "GRAB":
                reward += 15.0  # Pegar objeto quando detectado
            elif action in ["LOOK_LEFT", "LOOK_RIGHT"]:
                reward += 3.0   # Manter foco visual

        return reward

    # ==================== VISÃO COMPUTAÇÃO (OPENCV) ====================

    def process_camera_frame(self, frame_data: Any = None) -> Dict[str, Any]:
        """
        Processa quadros da câmera do tablet (duas câmeras/frontal ou traseira).
        Se a biblioteca cv2 estiver disponível, executa detecção simples de cor/objeto.
        """
        result = {"target_detected": False, "target_center_x": None, "target_area": 0}

        if frame_data is None:
            return result

        try:
            import cv2  # type: ignore
            import numpy as np  # type: ignore

            # Converter para HSV e detectar objetos de cor visível (ex: objeto vermelho/colorido)
            hsv = cv2.cvtColor(frame_data, cv2.COLOR_BGR2HSV)
            lower_red1 = np.array([0, 120, 70])
            upper_red1 = np.array([10, 255, 255])
            lower_red2 = np.array([170, 120, 70])
            upper_red2 = np.array([180, 255, 255])

            mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
            mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
            mask = mask1 | mask2

            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                largest_contour = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(largest_contour)
                if area > 500:  # Limiar mínimo de tamanho de objeto
                    M = cv2.moments(largest_contour)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        result["target_detected"] = True
                        result["target_center_x"] = cx
                        result["target_area"] = area
        except Exception:
            pass

        return result

    # ==================== VOZ & GOOGLE GEMINI API ====================

    def interact_with_gemini(self, user_prompt: str) -> str:
        """
        Processa solicitações de voz/texto do usuário utilizando a API Google Gemini.
        """
        if not self.gemini_api_key:
            return "Chave da API Gemini não configurada. Por favor defina GEMINI_API_KEY."

        try:
            import google.generativeai as genai  # type: ignore
            genai.configure(api_key=self.gemini_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            system_context = (
                "Você é a mente de um robô humanoide autônomo montado com Arduino Nano e tablet Android com Pydroid 3. "
                "Responda de forma sucinta, amigável e entusiasmada ao usuário em Português."
            )
            response = model.generate_content(f"{system_context}\n\nUsuário: {user_prompt}")
            return response.text.strip()
        except Exception as e:
            return f"Erro na interação com Gemini: {str(e)}"

    def autonomous_step(self, frame_data: Any = None) -> Dict[str, Any]:
        """
        Executa um passo do ciclo autônomo do robô:
        1. Leitura de sensores (ultrassom / câmeras)
        2. Determinação de estado simbólico
        3. Escolha e execução de ação via Q-Learning
        4. Cálculo de recompensa e atualização da tabela Q
        """
        vision_info = self.process_camera_frame(frame_data)
        target_detected = vision_info.get("target_detected", False)

        current_state = self.get_state(self.last_distance, target_detected)
        action = self.choose_action(current_state)

        # Executa a ação fisicamente
        self.move(action)

        # Simula tempo de transição ou lê telemetria
        self.read_telemetry()

        # Determina o novo estado
        next_state = self.get_state(self.last_distance, target_detected)

        # Calcula recompensa e atualiza aprendizado por reforço
        reward = self.calculate_reward(current_state, action, self.last_distance, target_detected)
        self.update_q(current_state, action, reward, next_state)

        return {
            "state": current_state,
            "action": action,
            "reward": reward,
            "next_state": next_state,
            "distance": self.last_distance,
            "target_detected": target_detected
        }
