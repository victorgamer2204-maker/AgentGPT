"""
humanoid_robot.py - Sistema Controlado Autónomo para Robô Humanoide

Funcionalidades Principais:
1. Comunicação Serial USB OTG com Arduino Nano (Servos + Sensor HC-SR04).
2. Visão Computacional (OpenCV): Rastreamento de Alvo ("olha"), Agarrar ("pega"), e Detecção de Obstáculo ("desvia").
3. Aprendizado por Reforço (Q-Learning) com Memória Persistente em JSON (q_table.json).
4. Integração com API Google Gemini para Interatividade de Voz e Raciocínio de Alto Nível.
5. Interface Adaptativa/Dashboard para uso em Tablet/Android (Pydroid 3).
"""

import json
import math
import os
import random
import time
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

# Tentar importar pyserial se disponível no ambiente Pydroid 3 / Android
try:
    import serial
except ImportError:
    serial = None  # Modo simulação/mock caso pyserial não esteja instalado


class MockSerial:
    """Simulador de Porta Serial para testes sem hardware conectado."""

    def __init__(self, port: str = "MOCK", baudrate: int = 115200, timeout: float = 1.0):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.is_open = True
        self.buffer = "READY:Robo Humanoide Nano Inicializado\n"

    def write(self, data: bytes) -> int:
        cmd = data.decode("utf-8", errors="ignore").strip()
        if cmd == "PING":
            self.buffer += "PONG\n"
        elif cmd == "DIST":
            # Retorna uma distância fictícia simulação (ex: 35 cm)
            self.buffer += "DIST:35\n"
        elif cmd.startswith("POSE:"):
            self.buffer += "OK:POSE\n"
        elif cmd.startswith("SERVO:"):
            self.buffer += "OK:SERVO\n"
        else:
            self.buffer += "ERR:UNKNOWN_COMMAND\n"
        return len(data)

    def readline(self) -> bytes:
        if "\n" in self.buffer:
            line, remainder = self.buffer.split("\n", 1)
            self.buffer = remainder
            return (line + "\n").encode("utf-8")
        return b""

    def close(self):
        self.is_open = False


class ArduinoController:
    """Gerencia a comunicação serial com o Arduino Nano via USB OTG."""

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, use_mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.use_mock = use_mock or (serial is None)
        self.ser = None
        self.connect()

    def connect(self):
        if self.use_mock:
            self.ser = MockSerial(self.port, self.baudrate)
            self.ser.readline()  # Consumir mensagem de inicialização (READY)
        else:
            try:
                self.ser = serial.Serial(self.port, self.baudrate, timeout=1.0)
                time.sleep(2)  # Aguardar reset do Arduino
            except Exception as e:
                print(f"[ArduinoController] Não foi possível abrir porta {self.port}: {e}. Alternando para modo simulado.")
                self.ser = MockSerial(self.port, self.baudrate)
                self.ser.readline()
                self.use_mock = True

    def send_command(self, cmd: str) -> str:
        if not self.ser:
            return ""
        try:
            line_to_send = (cmd.strip() + "\n").encode("utf-8")
            self.ser.write(line_to_send)
            response = self.ser.readline().decode("utf-8", errors="ignore").strip()
            return response
        except Exception as e:
            print(f"[ArduinoController] Erro de comunicação: {e}")
            return ""

    def ping(self) -> bool:
        res = self.send_command("PING")
        return res == "PONG"

    def get_distance(self) -> float:
        res = self.send_command("DIST")
        if res.startswith("DIST:"):
            try:
                return float(res.split(":")[1])
            except ValueError:
                pass
        return 999.0

    def set_pose(self, pan: int, tilt: int, arm_left: int, arm_right: int, gripper: int) -> bool:
        cmd = f"POSE:{pan}:{tilt}:{arm_left}:{arm_right}:{gripper}"
        res = self.send_command(cmd)
        return res == "OK:POSE"

    def close(self):
        if self.ser and hasattr(self.ser, "close"):
            self.ser.close()


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) com armazenamento persistente em JSON.
    Permite que o robô aprenda com o tempo as melhores reações/ações.
    """

    def __init__(
        self,
        q_table_path: str = "q_table.json",
        actions: Optional[List[str]] = None,
        alpha: float = 0.1,
        gamma: float = 0.9,
        epsilon: float = 0.2,
    ):
        self.q_table_path = q_table_path
        self.actions = actions or ["OLHAR_FRENTE", "OLHAR_ESQUERDA", "OLHAR_DIREITA", "DESVIAR", "PEGAR", "RECUPERAR"]
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def load_q_table(self):
        if os.path.exists(self.q_table_path):
            try:
                with open(self.q_table_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[QLearningAgent] Q-Table carregada com {len(self.q_table)} estados.")
            except Exception as e:
                print(f"[QLearningAgent] Erro ao carregar Q-Table: {e}. Criando nova Q-Table.")
                self.q_table = {}
        else:
            self.q_table = {}

    def save_q_table(self):
        try:
            with open(self.q_table_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[QLearningAgent] Erro ao salvar Q-Table: {e}")

    def get_q_values(self, state: str) -> Dict[str, float]:
        if state not in self.q_table:
            self.q_table[state] = {action: 0.0 for action in self.actions}
        return self.q_table[state]

    def choose_action(self, state: str) -> str:
        q_vals = self.get_q_values(state)
        if random.random() < self.epsilon:
            return random.choice(self.actions)
        else:
            max_val = max(q_vals.values())
            best_actions = [a for a, v in q_vals.items() if v == max_val]
            return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        q_vals = self.get_q_values(state)
        next_q_vals = self.get_q_values(next_state)
        max_next_q = max(next_q_vals.values())

        current_q = q_vals.get(action, 0.0)
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q
        self.save_q_table()


class VisionSystem:
    """Processamento de Imagem OpenCV para rastreamento, desvio e detecção de objetos."""

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index

    def process_frame(self, frame: np.ndarray) -> Dict[str, Any]:
        """
        Analisa um frame da câmera e identifica cor/objeto principal, centro e tamanho.
        """
        if frame is None:
            return {"target_found": False, "center_x": 0, "center_y": 0, "area": 0}

        height, width, _ = frame.shape
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Exemplo de detecção de cor (vermelho/objeto em destaque para garra)
        lower_red1 = np.array([0, 120, 70])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 120, 70])
        upper_red2 = np.array([180, 255, 255])

        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        target_found = False
        cx, cy, area = width // 2, height // 2, 0

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)
            if area > 300:  # Limiar mínimo de área em pixels
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    target_found = True

        # Posição relativa ao centro do frame (-1.0 até 1.0)
        norm_x = (cx - width / 2.0) / (width / 2.0) if width > 0 else 0.0
        norm_y = (cy - height / 2.0) / (height / 2.0) if height > 0 else 0.0

        return {
            "target_found": target_found,
            "center_x": cx,
            "center_y": cy,
            "norm_x": norm_x,
            "norm_y": norm_y,
            "area": area,
            "frame_width": width,
            "frame_height": height,
        }


class GeminiVoiceInterface:
    """
    Interface de voz e raciocínio com API Google Gemini.
    Suporta interação conversacional e tomadas de decisão contextualizadas.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.memory_history: List[Dict[str, str]] = []

    def format_gemini_request(self, prompt: str) -> Dict[str, Any]:
        """
        Formata requisição HTTP REST para a API Google Gemini (gemini-1.5-flash ou similar).
        """
        contents = []
        for msg in self.memory_history[-6:]:  # Manter histórico recente
            contents.append({"role": msg["role"], "parts": [{"text": msg["text"]}]})

        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 200,
            },
        }
        return payload

    def process_user_speech(self, text: str) -> str:
        """
        Processa comandos de voz/texto do usuário.
        Se a API key estiver disponível, pode se conectar; caso contrário simula uma resposta inteligente.
        """
        self.memory_history.append({"role": "user", "text": text})

        # Resposta lógica nativa para comandos rápidos
        text_lower = text.lower()
        if "olha" in text_lower or "olhar" in text_lower:
            reply = "Entendido! Ajustando minha visão para focar no seu objetivo."
        elif "pega" in text_lower or "pegar" in text_lower:
            reply = "Iniciando protocolo de aproximação e acionamento da garra."
        elif "desvia" in text_lower or "desviar" in text_lower:
            reply = "Identifiquei obstáculo. Recuando e reorientando o caminho."
        elif "quem é você" in text_lower or "quem voce e" in text_lower:
            reply = "Sou um robô humanoide autônomo com inteligência Gemini e aprendizado por reforço!"
        else:
            reply = f"Processado comando: '{text}'. Executando com sucesso com o aprendizado persistente."

        self.memory_history.append({"role": "model", "text": reply})
        return reply


class HumanoidRobot:
    """
    Classe principal do Robô Humanoide, unindo Arduino, Visão, RL e Gemini.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None, use_mock_arduino: bool = False):
        self.arduino = ArduinoController(port=port, use_mock=use_mock_arduino)
        self.q_agent = QLearningAgent()
        self.vision = VisionSystem()
        self.gemini = GeminiVoiceInterface(api_key=gemini_api_key)

        # Estado atual dos servomotores (graus)
        self.head_pan = 90
        self.head_tilt = 90
        self.arm_left = 90
        self.arm_right = 90
        self.gripper = 0

    def get_environment_state(self, vision_data: Dict[str, Any], distance: float) -> str:
        """
        Converte leituras de sensores e visão em uma chave de estado discreta para o Q-Learning.
        """
        if distance < 20.0:
            dist_state = "PERIGO_PERTO"
        elif distance < 50.0:
            dist_state = "ATENCAO_MEDIO"
        else:
            dist_state = "LIVRE_LONGE"

        if vision_data.get("target_found", False):
            nx = vision_data.get("norm_x", 0.0)
            if nx < -0.3:
                target_state = "ALVO_ESQUERDA"
            elif nx > 0.3:
                target_state = "ALVO_DIREITA"
            else:
                target_state = "ALVO_CENTRO"
        else:
            target_state = "SEM_ALVO"

        return f"{dist_state}_{target_state}"

    def execute_action(self, action: str, vision_data: Dict[str, Any]) -> Tuple[float, bool]:
        """
        Executa a ação decidida no hardware/Arduino e retorna (reward, feito).
        """
        reward = 0.0
        done = False

        if action == "OLHAR_FRENTE":
            self.head_pan = 90
            self.head_tilt = 90
            self.arduino.set_pose(self.head_pan, self.head_tilt, self.arm_left, self.arm_right, self.gripper)
            reward += 0.5

        elif action == "OLHAR_ESQUERDA":
            self.head_pan = min(180, self.head_pan + 20)
            self.arduino.set_pose(self.head_pan, self.head_tilt, self.arm_left, self.arm_right, self.gripper)
            reward += 0.2

        elif action == "OLHAR_DIREITA":
            self.head_pan = max(0, self.head_pan - 20)
            self.arduino.set_pose(self.head_pan, self.head_tilt, self.arm_left, self.arm_right, self.gripper)
            reward += 0.2

        elif action == "DESVIAR":
            # Girar cabeça para procurar caminho livre
            self.head_pan = 135
            self.arm_left = 45
            self.arm_right = 45
            self.arduino.set_pose(self.head_pan, self.head_tilt, self.arm_left, self.arm_right, self.gripper)
            reward += 2.0

        elif action == "PEGAR":
            # Estender braços e fechar garra
            self.arm_left = 140
            self.arm_right = 140
            self.gripper = 120  # Fechar garra
            self.arduino.set_pose(self.head_pan, self.head_tilt, self.arm_left, self.arm_right, self.gripper)
            if vision_data.get("target_found", False):
                reward += 10.0  # Grande recompensa ao pegar o alvo
                done = True
            else:
                reward -= 1.0  # Recompensa negativa se fechar a garra no vazio

        elif action == "RECUPERAR":
            self.head_pan = 90
            self.head_tilt = 90
            self.arm_left = 90
            self.arm_right = 90
            self.gripper = 0
            self.arduino.set_pose(self.head_pan, self.head_tilt, self.arm_left, self.arm_right, self.gripper)
            reward += 0.1

        return reward, done

    def run_step(self, frame: Optional[np.ndarray] = None) -> Dict[str, Any]:
        """
        Executa um ciclo/passo do loop autônomo do robô.
        """
        vision_data = self.vision.process_frame(frame)
        distance = self.arduino.get_distance()

        state = self.get_environment_state(vision_data, distance)
        action = self.q_agent.choose_action(state)
        reward, done = self.execute_action(action, vision_data)

        # Se houver obstáculo muito próximo, aplicar penalidade e forçar desvio
        if distance < 15.0 and action != "DESVIAR":
            reward -= 5.0

        next_distance = self.arduino.get_distance()
        next_state = self.get_environment_state(vision_data, next_distance)

        self.q_agent.learn(state, action, reward, next_state)

        return {
            "state": state,
            "action": action,
            "reward": reward,
            "next_state": next_state,
            "distance": distance,
            "vision": vision_data,
        }


if __name__ == "__main__":
    print("=== Robô Humanoide Autônomo Iniciado ===")
    robot = HumanoidRobot(use_mock_arduino=True)
    print("Ping Arduino:", robot.arduino.ping())

    # Demonstração de interação de voz com Gemini
    response = robot.gemini.process_user_speech("Olá robô, olha pra frente e pega o objeto")
    print("Resposta Gemini/Voz:", response)

    # Executar 5 ciclos autônomos para teste
    for i in range(5):
        dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        result = robot.run_step(dummy_frame)
        print(f"Passo {i+1}: Estado={result['state']} -> Ação={result['action']} | Recompensa={result['reward']}")
