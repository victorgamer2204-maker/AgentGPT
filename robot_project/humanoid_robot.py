"""
Humanoid Robot Controller - Pydroid 3 & Arduino Nano Interface
==============================================================
Módulo principal para controle de robô humanoide autônomo com:
- Visão Computacional (OpenCV)
- Aprendizado por Reforço Q-Learning com memória persistente JSON
- Interface Serial para Arduino Nano via USB OTG
- Integração multimodal com a API Google Gemini
"""

import json
import math
import os
import random
import time
from typing import Dict, List, Optional, Tuple, Any

# Mock opcional ou cv2 e numpy reais
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    cv2 = None

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None

# Mock opcional ou serial real (pyserial)
try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False
    serial = None


class ArduinoBridge:
    """
    Ponte de Comunicação Serial com o Arduino Nano (via USB OTG).
    Gerencia posições dos servomotores e leitura de sensores.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock or not SERIAL_AVAILABLE
        self.connection = None
        self.last_distance: float = 100.0  # em cm

        if not self.mock:
            try:
                self.connection = serial.Serial(self.port, self.baudrate, timeout=0.1)
                time.sleep(1.5)  # Tempo para reset do Arduino Nano
            except Exception as e:
                print(f"[ArduinoBridge] Não foi possível conectar na porta {port}: {e}. Ativando modo simulado (mock).")
                self.mock = True

    def send_command(self, cmd: str) -> Optional[str]:
        """Envia um comando serial formatado para o Arduino Nano."""
        if self.mock:
            return f"MOCK_ACK:{cmd}"

        try:
            full_cmd = (cmd.strip() + "\n").encode("utf-8")
            self.connection.write(full_cmd)
            response = self.connection.readline().decode("utf-8").strip()
            return response
        except Exception as e:
            print(f"[ArduinoBridge] Erro ao enviar comando serial '{cmd}': {e}")
            return None

    def set_joint_angles(self, pan: int, tilt: int, arm_l: int, arm_r: int, grip_l: int, grip_r: int) -> bool:
        """Envia ângulos (0-180) para todos os servos do robô."""
        cmd = f"M:{pan}:{tilt}:{arm_l}:{arm_r}:{grip_l}:{grip_r}"
        res = self.send_command(cmd)
        return res is not None and ("ACK" in res or "MOCK" in res)

    def set_single_servo(self, servo_id: int, angle: int) -> bool:
        """Envia ângulo para um único servo (0 a 5)."""
        cmd = f"S:{servo_id}:{angle}"
        res = self.send_command(cmd)
        return res is not None and ("ACK" in res or "MOCK" in res)

    def read_distance(self) -> float:
        """Lê distância do sensor ultrassônico em cm."""
        if self.mock:
            return self.last_distance

        try:
            if self.connection and self.connection.in_waiting:
                line = self.connection.readline().decode("utf-8", errors="ignore").strip()
                if line.startswith("DIST:"):
                    dist_str = line.split(":")[1]
                    self.last_distance = float(dist_str)
        except Exception:
            pass

        return self.last_distance

    def close(self):
        """Fecha conexão serial."""
        if self.connection and not self.mock:
            try:
                self.connection.close()
            except Exception:
                pass


class VisionSystem:
    """
    Sistema de Visão Computacional para detecção de objetos,
    rastreamento visual (olhar) e alcance/pega (grasping).
    """

    def __init__(self, camera_index: int = 0, frame_width: int = 320, frame_height: int = 240):
        self.camera_index = camera_index
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.cap = None

        if CV2_AVAILABLE:
            try:
                self.cap = cv2.VideoCapture(self.camera_index)
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
            except Exception as e:
                print(f"[VisionSystem] Erro ao inicializar câmera {camera_index}: {e}")
                self.cap = None

    def capture_frame(self) -> Tuple[bool, Optional[Any]]:
        """Captura um frame da câmera."""
        if not CV2_AVAILABLE or self.cap is None or not self.cap.isOpened():
            # Gera frame sintético para modo simulado
            if NUMPY_AVAILABLE and np is not None:
                dummy_frame = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
                return True, dummy_frame
            return True, None

        ret, frame = self.cap.read()
        if not ret or frame is None:
            # Fallback para frame sintético caso dispositivo de vídeo não entregue frame
            if NUMPY_AVAILABLE and np is not None:
                dummy_frame = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
                return True, dummy_frame
            return True, None

        return ret, frame

    def detect_target_object(self, frame: Any) -> Optional[Dict[str, float]]:
        """
        Detecta um objeto colorido de interesse (ex: objeto vermelho/verde)
        e retorna coordenadas centralizadas no frame (-1.0 a 1.0) e a área do objeto.
        """
        if not CV2_AVAILABLE or frame is None:
            return None

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Faixa de cor vermelha padrão
        lower_red1 = np.array([0, 120, 70])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 120, 70])
        upper_red2 = np.array([180, 255, 255])

        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest)
            if area > 100:  # Limiar mínimo de tamanho
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    # Normaliza erro relativo ao centro do frame (-1.0 a 1.0)
                    offset_x = (cx - (self.frame_width / 2.0)) / (self.frame_width / 2.0)
                    offset_y = (cy - (self.frame_height / 2.0)) / (self.frame_height / 2.0)

                    return {
                        "cx": cx,
                        "cy": cy,
                        "offset_x": offset_x,
                        "offset_y": offset_y,
                        "area": area
                    }

        return None

    def release(self):
        """Libera a câmera."""
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço com Persistência em JSON.
    Permite ao robô aprender com o tempo rotinas de desvio de obstáculos,
    olhar e pegar objetos.
    """

    ACTIONS = ["LOOK_CENTER", "TURN_LEFT", "TURN_RIGHT", "MOVE_FORWARD", "GRAB_OBJECT", "AVOID_OBSTACLE"]

    def __init__(self, storage_filepath: str = "q_table.json", alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2):
        self.filepath = storage_filepath
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração
        self.q_table: Dict[str, Dict[str, float]] = {}

        self.load_q_table()

    def get_state_key(self, distance: float, target_offset_x: Optional[float], target_area: Optional[float]) -> str:
        """
        Discretiza sensores de distância e visão em uma chave de estado textual.
        """
        # Discretiza distância ultrassônica
        if distance < 15.0:
            dist_bin = "VERY_CLOSE"
        elif distance < 40.0:
            dist_bin = "CLOSE"
        elif distance < 100.0:
            dist_bin = "MEDIUM"
        else:
            dist_bin = "FAR"

        # Discretiza posição x do objeto no campo de visão
        if target_offset_x is None:
            vis_bin = "NO_TARGET"
        elif target_offset_x < -0.3:
            vis_bin = "TARGET_LEFT"
        elif target_offset_x > 0.3:
            vis_bin = "TARGET_RIGHT"
        else:
            vis_bin = "TARGET_CENTER"

        # Discretiza área (proximidade do objeto a pegar)
        if target_area is None:
            area_bin = "NO_AREA"
        elif target_area > 3000:
            area_bin = "REACHABLE"
        else:
            area_bin = "UNREACHABLE"

        return f"{dist_bin}|{vis_bin}|{area_bin}"

    def choose_action(self, state: str) -> str:
        """Escolhe uma ação usando política Epsilon-Greedy."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}

        if random.random() < self.epsilon:
            return random.choice(self.ACTIONS)

        # Retorna a ação com maior valor Q
        q_vals = self.q_table[state]
        max_val = max(q_vals.values())
        best_actions = [a for a, q in q_vals.items() if q == max_val]
        return random.choice(best_actions)

    def update(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a tabela Q com a equação de Bellman e persiste alterações."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.ACTIONS}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.ACTIONS}

        current_q = self.q_table[state][action]
        max_future_q = max(self.q_table[next_state].values())

        # Equação do Q-learning
        new_q = current_q + self.alpha * (reward + self.gamma * max_future_q - current_q)
        self.q_table[state][action] = new_q

        self.save_q_table()

    def save_q_table(self):
        """Salva a tabela Q em disco em formato JSON."""
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[QLearningAgent] Erro ao salvar tabela Q: {e}")

    def load_q_table(self):
        """Carrega a tabela Q persistida do arquivo JSON se existir."""
        if os.path.exists(self.filepath) and os.path.getsize(self.filepath) > 0:
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[QLearningAgent] Tabela Q carregada com sucesso ({len(self.q_table)} estados).")
            except Exception as e:
                print(f"[QLearningAgent] Erro ao carregar tabela Q: {e}. Criando nova tabela.")
                self.q_table = {}
        else:
            self.q_table = {}


class GeminiVoiceAgent:
    """
    Integração Multimodal com a API Google Gemini para conversação,
    interpretação de intenções e fala do robô humanoide.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.client_available = False

        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-pro')
                self.client_available = True
            except Exception as e:
                print(f"[GeminiVoiceAgent] Não foi possível inicializar a API do Gemini: {e}")

    def chat(self, user_text: str) -> str:
        """Envia mensagem ao Gemini e retorna a resposta do robô."""
        if not self.client_available:
            return f"[Robô Humanoide (Off-line)]: Recebi sua mensagem: '{user_text}'. Estou em modo autônomo local."

        try:
            prompt = f"Você é um robô humanoide autônomo interativo equipado com câmera e Arduino. Responda de forma concisa e simpática ao usuário: {user_text}"
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            return f"[Robô Humanoide]: Erro na consulta do Gemini ({e})."


class HumanoidRobot:
    """
    Classe principal que integra Hardware (Arduino), Visão, Aprendizado por Reforço
    e Assistente Interativo do Robô Humanoide.
    """

    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None, mock_serial: bool = False):
        self.arduino = ArduinoBridge(port=serial_port, mock=mock_serial)
        self.vision = VisionSystem()
        self.rl_agent = QLearningAgent()
        self.voice_agent = GeminiVoiceAgent(api_key=gemini_api_key)

        # Estado dos servomotores
        self.head_pan = 90
        self.head_tilt = 90
        self.arm_l = 90
        self.arm_r = 90
        self.grip_l = 90
        self.grip_r = 90

    def sync_motors(self):
        """Envia estado atual dos motores ao Arduino Nano."""
        self.arduino.set_joint_angles(
            self.head_pan, self.head_tilt,
            self.arm_l, self.arm_r,
            self.grip_l, self.grip_r
        )

    def execute_rl_action(self, action: str, target_info: Optional[Dict[str, float]]):
        """Mapeia ação do RL para movimento físico dos servos."""
        if action == "LOOK_CENTER":
            self.head_pan = 90
            self.head_tilt = 90
        elif action == "TURN_LEFT":
            self.head_pan = min(180, self.head_pan + 20)
        elif action == "TURN_RIGHT":
            self.head_pan = max(0, self.head_pan - 20)
        elif action == "MOVE_FORWARD":
            # Movimento de simulação de avanço dos braços
            self.arm_l = 110
            self.arm_r = 70
        elif action == "GRAB_OBJECT":
            # Fecha as garras para pegar o objeto
            self.grip_l = 180
            self.grip_r = 180
            self.arm_l = 130
            self.arm_r = 50
        elif action == "AVOID_OBSTACLE":
            # Virar cabeça e reclinar braços ao detectar obstáculo
            self.head_pan = 150
            self.arm_l = 45
            self.arm_r = 135
            self.grip_l = 0
            self.grip_r = 0

        self.sync_motors()

    def compute_reward(self, distance: float, target_info: Optional[Dict[str, float]], action: str) -> float:
        """
        Função de Recompensa para Aprendizado por Reforço:
        - Penaliza colisões (distância muito curta sem ação de desvio).
        - Recompensa centralização do objeto visual e ato de pegar quando próximo.
        """
        reward = 0.0

        # Punição severa para colisão/obstáculo próximo sem evitar
        if distance < 15.0:
            if action == "AVOID_OBSTACLE":
                reward += 10.0
            else:
                reward -= 15.0

        # Recompensa por rastreamento/visão
        if target_info:
            offset_x = abs(target_info["offset_x"])
            if offset_x < 0.2:
                reward += 5.0  # Alinhado com o objeto
            if target_info["area"] > 3000 and action == "GRAB_OBJECT":
                reward += 20.0  # Sucesso no ato de pegar

        return reward

    def step_autonomous_cycle(self):
        """Executa um ciclo completo de percepção, decisão RL e atuação."""
        # 1. Percepção
        distance = self.arduino.read_distance()
        ret, frame = self.vision.capture_frame()
        target_info = self.vision.detect_target_object(frame) if ret else None

        # 2. Estado
        state = self.rl_agent.get_state_key(
            distance,
            target_info["offset_x"] if target_info else None,
            target_info["area"] if target_info else None
        )

        # 3. Decisão
        action = self.rl_agent.choose_action(state)

        # 4. Atuação
        self.execute_rl_action(action, target_info)

        # 5. Avaliação & Aprendizado por Reforço
        time.sleep(0.1)  # Aguarda estabilização física
        new_distance = self.arduino.read_distance()
        new_ret, new_frame = self.vision.capture_frame()
        new_target_info = self.vision.detect_target_object(new_frame) if new_ret else None

        next_state = self.rl_agent.get_state_key(
            new_distance,
            new_target_info["offset_x"] if new_target_info else None,
            new_target_info["area"] if new_target_info else None
        )

        reward = self.compute_reward(distance, target_info, action)
        self.rl_agent.update(state, action, reward, next_state)

        return {
            "state": state,
            "action": action,
            "reward": reward,
            "distance": distance,
            "has_target": target_info is not None
        }

    def shutdown(self):
        """Encerra graciosamente recursos do robô."""
        self.arduino.close()
        self.vision.release()


if __name__ == "__main__":
    print("=== Iniciando Robô Humanoide Autônomo ===")
    robot = HumanoidRobot(mock_serial=True)
    try:
        for i in range(5):
            res = robot.step_autonomous_cycle()
            print(f"Ciclo {i+1}: Estado={res['state']}, Ação={res['action']}, Recompensa={res['reward']}")
    finally:
        robot.shutdown()
