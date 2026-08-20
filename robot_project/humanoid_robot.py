"""
Controlador do Robô Humanoide Autônomo com Aprendizado por Reforço,
Memória Persistente (Q-Learning), Visão Computacional, Gemini AI e comunicação USB Serial OTG.
"""

import os
import time
import json
import random
import logging
from typing import Dict, Tuple, Optional, Any, List

import numpy as np

# Configuração de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class ArduinoBridge:
    """
    Ponte de Comunicação Serial com o Arduino Nano via USB OTG.
    Suporta modo Simulação/Mock caso não haja porta serial conectada.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock
        self.ser = None
        self.mock_distance = 100  # cm em modo de simulação

        if not self.mock:
            try:
                import serial
                self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
                time.sleep(2)  # Aguardar reset do Arduino
                logging.info(f"Conectado à porta serial {self.port}")
            except Exception as e:
                logging.warning(f"Não foi possível abrir a porta serial {self.port}: {e}. Ativando modo MOCK.")
                self.mock = True

    def send_command(self, command: str) -> str:
        """Envia um comando para o Arduino e retorna a resposta."""
        if self.mock:
            logging.debug(f"[MOCK SERIAL] Comando enviado: {command}")
            if command == "DIST":
                return f"DIST:{self.mock_distance}"
            return f"OK:{command}"

        try:
            full_cmd = command.strip() + "\n"
            self.ser.write(full_cmd.encode('utf-8'))
            response = self.ser.readline().decode('utf-8').strip()
            return response
        except Exception as e:
            logging.error(f"Erro ao enviar comando serial: {e}")
            return "ERR"

    def get_distance(self) -> float:
        """Obtém a distância do sensor ultrassônico em cm."""
        resp = self.send_command("DIST")
        if resp.startswith("DIST:"):
            try:
                return float(resp.split(":")[1])
            except ValueError:
                pass
        return 999.0

    def set_head_angles(self, pan: int, tilt: int) -> bool:
        """Define os ângulos de Pan e Tilt da cabeça."""
        resp = self.send_command(f"HEAD:{pan},{tilt}")
        return "OK" in resp

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço com Q-Learning e Memória Persistente.
    """

    def __init__(self,
                 actions: List[str],
                 filepath: str = "q_table.json",
                 alpha: float = 0.1,
                 gamma: float = 0.9,
                 epsilon: float = 0.2):
        self.actions = actions
        self.filepath = filepath
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def _get_state_key(self, state: Any) -> str:
        """Converte estado em string para chave da Q-Table."""
        return str(state)

    def _ensure_state_exists(self, state_key: str):
        if state_key not in self.q_table:
            self.q_table[state_key] = {action: 0.0 for action in self.actions}

    def choose_action(self, state: Any) -> str:
        """Escolhe uma ação baseada na política epsilon-greedy."""
        state_key = self._get_state_key(state)
        self._ensure_state_exists(state_key)

        if random.random() < self.epsilon:
            action = random.choice(self.actions)
            logging.debug(f"[Q-LEARNING] Ação exploratória escolhida: {action}")
            return action
        else:
            q_values = self.q_table[state_key]
            max_q = max(q_values.values())
            # Seleciona aleatoriamente entre as melhores opções (desempate)
            best_actions = [act for act, q in q_values.items() if q == max_q]
            action = random.choice(best_actions)
            logging.debug(f"[Q-LEARNING] Ação de explotação escolhida: {action}")
            return action

    def learn(self, state: Any, action: str, reward: float, next_state: Any):
        """Atualiza a Q-Table usando a equação de Bellman."""
        state_key = self._get_state_key(state)
        next_state_key = self._get_state_key(next_state)

        self._ensure_state_exists(state_key)
        self._ensure_state_exists(next_state_key)

        predict = self.q_table[state_key][action]
        max_next_q = max(self.q_table[next_state_key].values())
        target = reward + self.gamma * max_next_q

        # Atualização Q-value
        self.q_table[state_key][action] += self.alpha * (target - predict)
        self.save_q_table()

    def save_q_table(self):
        """Salva a Q-Table em arquivo JSON para memória persistente."""
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
            logging.debug(f"Q-Table salva em {self.filepath}")
        except Exception as e:
            logging.error(f"Erro ao salvar Q-Table: {e}")

    def load_q_table(self):
        """Carrega a Q-Table salva."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                logging.info(f"Q-Table carregada de {self.filepath} com {len(self.q_table)} estados.")
            except Exception as e:
                logging.error(f"Erro ao carregar Q-Table: {e}. Inicializando nova tabela.")
                self.q_table = {}
        else:
            logging.info("Nenhuma Q-Table encontrada. Nova tabela criada.")
            self.q_table = {}


class VisionModule:
    """
    Módulo de Visão Computacional com suporte a detecção/rastreamento OpenCV.
    """

    def __init__(self, camera_index: int = 0, mock: bool = False):
        self.camera_index = camera_index
        self.mock = mock
        self.cap = None

        if not self.mock:
            try:
                import cv2
                self.cv2 = cv2
                self.cap = cv2.VideoCapture(self.camera_index)
                if not self.cap.isOpened():
                    logging.warning(f"Câmera {self.camera_index} não responde. Ativando modo MOCK de visão.")
                    self.mock = True
            except Exception as e:
                logging.warning(f"OpenCV não disponível ou erro de câmera: {e}. Ativando modo MOCK.")
                self.mock = True

    def process_frame(self) -> Dict[str, Any]:
        """
        Processa o frame atual da câmera para rastrear objetos e calcular offset do centro.
        Retorna dicionário com informações da visão.
        """
        return {"object_detected": False, "center_offset_x": 0, "center_offset_y": 0, "area": 0}

    def detect_target(self) -> Dict[str, Any]:
        """Processa frame e detecta alvo para olhar/pega."""
        if self.mock or self.cap is None:
            # Simulação
            return {
                "object_detected": True,
                "center_offset_x": random.randint(-20, 20),
                "center_offset_y": random.randint(-10, 10),
                "area": 1200
            }

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return {"object_detected": False, "center_offset_x": 0, "center_offset_y": 0, "area": 0}

        # Exemplo simples de rastreamento por formato / cor com OpenCV
        hsv = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2HSV)
        # Alcance de cor verde padrão de teste
        lower_bound = np.array([35, 50, 50])
        upper_bound = np.array([85, 255, 255])
        mask = self.cv2.inRange(hsv, lower_bound, upper_bound)

        contours, _ = self.cv2.findContours(mask, self.cv2.RETR_EXTERNAL, self.cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            c = max(contours, key=self.cv2.contourArea)
            area = self.cv2.contourArea(c)
            if area > 500:
                M = self.cv2.moments(c)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    h, w, _ = frame.shape
                    offset_x = cx - (w // 2)
                    offset_y = cy - (h // 2)
                    return {
                        "object_detected": True,
                        "center_offset_x": offset_x,
                        "center_offset_y": offset_y,
                        "area": area
                    }

        return {"object_detected": False, "center_offset_x": 0, "center_offset_y": 0, "area": 0}

    def close(self):
        if self.cap and not self.mock:
            self.cap.release()


class GeminiVoiceModule:
    """
    Integração com Google Gemini API para interação por voz e inteligência de diálogo.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.client = None

        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-pro')
                logging.info("Módulo Gemini AI inicializado com sucesso.")
            except Exception as e:
                logging.warning(f"Erro ao inicializar API do Gemini: {e}. Usando respostas locais.")
                self.model = None
        else:
            logging.info("Nenhuma chave GEMINI_API_KEY informada. Gemini executando em modo offline.")
            self.model = None

    def respond(self, user_input: str) -> str:
        """Gera resposta conversacional para o usuário."""
        if not user_input:
            return "Olá! Como posso ajudar você hoje?"

        if self.model:
            try:
                prompt = (
                    "Você é o robô humanoide autônomo interativo. "
                    "Responda de forma sucinta e amigável em português: " + user_input
                )
                response = self.model.generate_content(prompt)
                return response.text.strip()
            except Exception as e:
                logging.error(f"Erro na consulta à API do Gemini: {e}")

        # Resposta local offline
        return f"[Robô Humanoide Offline] Recebido: '{user_input}'. Estou pronto para operar!"


class HumanoidRobotController:
    """
    Controlador Principal que integra Visão, Aprendizado por Reforço, Voz (Gemini) e Hardware (Arduino Nano).
    """

    def __init__(self, mock_hardware: bool = False, q_table_path: str = "q_table.json"):
        self.actions = ["FORWARD", "BACKWARD", "LEFT", "RIGHT", "STOP", "GRAB", "LOOK_AROUND"]
        self.bridge = ArduinoBridge(mock=mock_hardware)
        self.rl_agent = QLearningAgent(actions=self.actions, filepath=q_table_path)
        self.vision = VisionModule(mock=mock_hardware)
        self.voice = GeminiVoiceModule()
        self.head_pan = 90
        self.head_tilt = 90

    def get_current_state(self) -> Tuple[str, bool]:
        """
        Mapeia a leitura dos sensores e visão para um estado discreto.
        Retorna (faixa_distancia, objeto_visivel).
        """
        dist = self.bridge.get_distance()
        vis_info = self.vision.detect_target()

        if dist < 15:
            dist_state = "VERY_CLOSE"
        elif dist < 40:
            dist_state = "CLOSE"
        else:
            dist_state = "CLEAR"

        return (dist_state, vis_info["object_detected"])

    def calculate_reward(self, prev_state: Tuple[str, bool], action: str, current_state: Tuple[str, bool]) -> float:
        """Calcula o reforço (recompensa ou punição) baseado na transição de estado."""
        dist_state, obj_detected = current_state
        prev_dist_state, _ = prev_state

        reward = 0.0

        # Penalidade por colisão/proximidade perigosa
        if dist_state == "VERY_CLOSE":
            if action in ["FORWARD", "GRAB"]:
                reward -= 10.0
            elif action in ["BACKWARD", "RIGHT", "LEFT"]:
                reward += 5.0  # Recompensa por se afastar / desviar
        elif dist_state == "CLOSE":
            if action == "FORWARD":
                reward -= 2.0
            elif action == "STOP":
                reward += 1.0

        # Recompensa por rastreamento de visão e pega segura
        if obj_detected:
            reward += 2.0
            if dist_state == "CLOSE" and action == "GRAB":
                reward += 10.0  # Pega bem-sucedida
        elif action == "LOOK_AROUND":
            reward += 1.0  # Exploração com a cabeça

        return reward

    def execute_action(self, action: str):
        """Envia o comando correspondente à ação para o Arduino / servos."""
        if action == "LOOK_AROUND":
            self.head_pan = (self.head_pan + 30) % 180
            self.bridge.set_head_angles(self.head_pan, self.head_tilt)
        elif action == "GRAB":
            self.bridge.send_command("GRAB")
        else:
            self.bridge.send_command(action)

    def update_look_direction(self):
        """Ajusta o olhar/cabeça baseado no offset do objeto na visão."""
        vis_info = self.vision.detect_target()
        if vis_info["object_detected"]:
            offset_x = vis_info["center_offset_x"]
            offset_y = vis_info["center_offset_y"]

            if abs(offset_x) > 15:
                self.head_pan = max(0, min(180, self.head_pan - int(np.sign(offset_x) * 5)))
            if abs(offset_y) > 15:
                self.head_tilt = max(0, min(180, self.head_tilt + int(np.sign(offset_y) * 5)))

            self.bridge.set_head_angles(self.head_pan, self.head_tilt)

    def step(self) -> Dict[str, Any]:
        """Executa um ciclo do loop principal de controle e aprendizado."""
        state = self.get_current_state()
        action = self.rl_agent.choose_action(state)

        # Atualizar ajuste de olhar se objeto for visto
        self.update_look_direction()

        # Executar ação
        self.execute_action(action)
        time.sleep(0.1)

        # Observar novo estado e calcular recompensa
        next_state = self.get_current_state()
        reward = self.calculate_reward(state, action, next_state)

        # Aprendizado RL
        self.rl_agent.learn(state, action, reward, next_state)

        return {
            "state": state,
            "action": action,
            "reward": reward,
            "next_state": next_state
        }

    def interact_voice(self, user_text: str) -> str:
        """Processa entrada de voz/texto do usuário via Gemini."""
        return self.voice.respond(user_text)

    def close(self):
        self.bridge.close()
        self.vision.close()


if __name__ == "__main__":
    logging.info("Inicializando Controlador do Robô Humanoide...")
    robot = HumanoidRobotController(mock_hardware=True)

    # Teste conversacional
    response = robot.interact_voice("Olá robô, qual é sua missão?")
    print(f"Robô: {response}")

    # Executar alguns ciclos autônomos
    for i in range(5):
        step_info = robot.step()
        print(f"Ciclo {i+1}: {step_info}")

    robot.close()
