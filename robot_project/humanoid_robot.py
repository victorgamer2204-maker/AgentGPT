#!/usr/bin/env python3
"""
=============================================================================
Robô Humanoide Autônomo - Controlador Principal Python (Pydroid 3 / Tablet)
=============================================================================
Este módulo é o cérebro central do robô humanoide autônomo. Ele integra:
 1. Comunicação Serial USB OTG com Arduino Nano (com modo mock/simulação se desconectado).
 2. Visão Computacional OpenCV (processamento das duas câmeras do tablet/USB):
    - Rastreamento de objetos por cor/contorno para capacidade de 'pega' (grab/interação).
    - Rastreamento facial (olhares e atenção).
    - Detecção visual de obstáculos para desvio.
 3. Aprendizado por Reforço (Q-Learning) com persistência em JSON (`q_table.json`).
 4. Memória Persistente de contexto e conversas (`memory.json`).
 5. Voz e Inteligência com Google Gemini API (com resposta simulada quando sem chave).
 6. Modos de Operação: Autônomo, Interativo (Voz/Rosto no Tablet) e Configuração Manual.
=============================================================================
"""

import os
import sys
import time
import json
import random
import threading
import math
from typing import Dict, List, Tuple, Optional, Any

# Bibliotecas de apoio
try:
    import numpy as np
except ImportError:
    np = None

try:
    import cv2
except ImportError:
    cv2 = None

try:
    import serial
except ImportError:
    serial = None


# =============================================================================
# 1. INTERFACE SERIAL ARDUINO NANO (com Suporte a Mock para Testes/Pydroid)
# =============================================================================

class ArduinoBridge:
    """
    Gerencia a comunicação Serial via USB OTG entre o Tablet Android e o Arduino Nano.
    Se a porta Serial não puder ser aberta, entra em modo de simulação (Mock).
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, timeout: float = 0.5):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_conn = None
        self.is_mock = False
        self.last_distance_cm = 100.0  # valor simulado inicial
        self.servos_state = [90, 90, 90, 90, 90, 90]  # [pan, tilt, arm_l, arm_r, wheel_l, wheel_r]
        self._connect()

    def _connect(self):
        if serial is not None:
            try:
                self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
                time.sleep(2.0)  # Aguarda reinicialização do Arduino
                self.is_mock = False
                print(f"[ArduinoBridge] Conectado com sucesso na porta {self.port}")
                return
            except Exception as e:
                print(f"[ArduinoBridge] Porta serial {self.port} indisponível ({e}). Iniciando modo SIMULAÇÃO (Mock).")
        else:
            print("[ArduinoBridge] Módulo 'pyserial' não instalado. Iniciando modo SIMULAÇÃO (Mock).")

        self.is_mock = True

    def send_command(self, cmd: str) -> str:
        """Envia uma linha de comando para o Arduino e retorna a resposta."""
        cmd_str = cmd.strip() + "\n"
        if self.is_mock or self.serial_conn is None:
            return self._handle_mock_command(cmd.strip())

        try:
            self.serial_conn.write(cmd_str.encode('utf-8'))
            self.serial_conn.flush()
            response = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
            self._parse_response(response)
            return response
        except Exception as e:
            print(f"[ArduinoBridge] Erro na comunicação serial: {e}")
            return "ERR:SERIAL_FAIL"

    def set_all_servos(self, pan: int, tilt: int, arm_l: int, arm_r: int, wheel_l: int, wheel_r: int) -> bool:
        """Envia o comando completo de movimento dos 6 motores."""
        cmd = f"MOVE:{pan},{tilt},{arm_l},{arm_r},{wheel_l},{wheel_r}"
        res = self.send_command(cmd)
        if "ACK:MOVE" in res or self.is_mock:
            self.servos_state = [pan, tilt, arm_l, arm_r, wheel_l, wheel_r]
            return True
        return False

    def set_single_servo(self, servo_id: int, angle: int) -> bool:
        """Ajusta o ângulo de um único servo pelo ID (0: Pan, 1: Tilt, 2: ArmL, 3: ArmR, 4: WheelL, 5: WheelR)."""
        cmd = f"SERVO:{servo_id},{angle}"
        res = self.send_command(cmd)
        if "ACK:SERVO" in res or self.is_mock:
            if 0 <= servo_id < 6:
                self.servos_state[servo_id] = max(0, min(180, angle))
            return True
        return False

    def read_distance(self) -> float:
        """Solicita a leitura atual do sensor ultrassônico em centímetros."""
        if self.is_mock or self.serial_conn is None:
            return float(self.last_distance_cm)

        res = self.send_command("READ_DIST")
        if res.startswith("DIST:"):
            try:
                self.last_distance_cm = float(res.split(":")[1])
            except ValueError:
                pass
        return self.last_distance_cm

    def update_telemetry(self):
        """Lê linhas pendentes no buffer serial sem bloquear."""
        if self.is_mock or self.serial_conn is None:
            return

        try:
            while self.serial_conn.in_waiting > 0:
                line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                self._parse_response(line)
        except Exception:
            pass

    def _parse_response(self, response: str):
        if response.startswith("DIST:"):
            try:
                self.last_distance_cm = float(response.split(":")[1])
            except ValueError:
                pass

    def _handle_mock_command(self, cmd: str) -> str:
        if cmd == "PING":
            return "PONG"
        if cmd.startswith("MOVE:"):
            parts = cmd[5:].split(",")
            if len(parts) == 6:
                self.servos_state = [int(p) for p in parts]
                return f"ACK:MOVE:{','.join(parts)}"
        if cmd.startswith("SERVO:"):
            parts = cmd[6:].split(",")
            if len(parts) == 2:
                idx, val = int(parts[0]), int(parts[1])
                if 0 <= idx < 6:
                    self.servos_state[idx] = val
                return f"ACK:SERVO:{idx},{val}"
        if cmd == "READ_DIST":
            return f"DIST:{self.last_distance_cm}"
        return "ERR:MOCK_UNKNOWN"

    def close(self):
        if self.serial_conn and not self.is_mock:
            try:
                self.serial_conn.close()
            except Exception:
                pass


# =============================================================================
# 2. VISÃO COMPUTACIONAL (OpenCV)
# =============================================================================

class VisionSystem:
    """
    Módulo de Visão Computacional para o robô usando OpenCV.
    Processa quadros da câmera para:
     1. Rastrear objetos por cor para ação de 'Pega' (Grab).
     2. Detectar e rastrear rostos humanos para olhar/atenção.
     3. Identificar obstáculos visuais no caminho.
    """

    def __init__(self, primary_cam_id: int = 0, secondary_cam_id: int = 1):
        self.primary_cam_id = primary_cam_id
        self.secondary_cam_id = secondary_cam_id
        self.cap = None
        self.cv_available = cv2 is not None

        # Faixas de cor HSV padrão para detecção de objeto de interação (Ex: Objeto Vermelho/Colorido)
        self.lower_target = np.array([0, 120, 70]) if np is not None else None
        self.upper_target = np.array([10, 255, 255]) if np is not None else None

        # Carrega classificador em cascata para rostos se disponível
        self.face_cascade = None
        if self.cv_available:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            if os.path.exists(cascade_path):
                self.face_cascade = cv2.CascadeClassifier(cascade_path)

    def open_camera(self, cam_id: Optional[int] = None) -> bool:
        """Abre a captura de vídeo para a câmera especificada."""
        if not self.cv_available:
            return False

        target_id = cam_id if cam_id is not None else self.primary_cam_id
        if self.cap is not None:
            self.cap.release()

        self.cap = cv2.VideoCapture(target_id)
        return self.cap.isOpened()

    def process_frame(self, frame) -> Dict[str, Any]:
        """
        Processa um quadro de imagem e extrai percepções:
         - 'target_found': bool
         - 'target_center': (x, y) normalizado em [-1.0, 1.0]
         - 'target_area': float
         - 'face_found': bool
         - 'face_center': (x, y) normalizado em [-1.0, 1.0]
         - 'obstacle_detected': bool
        """
        results = {
            'target_found': False,
            'target_center': (0.0, 0.0),
            'target_area': 0.0,
            'face_found': False,
            'face_center': (0.0, 0.0),
            'obstacle_detected': False
        }

        if not self.cv_available or frame is None:
            return results

        h, w = frame.shape[:2]
        if h == 0 or w == 0:
            return results

        # 1. Processamento HSV para Detecção de Objeto (Pega)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower_target, self.upper_target)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            c = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(c)
            if area > 500:
                M = cv2.moments(c)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    norm_x = (cx - (w / 2.0)) / (w / 2.0)
                    norm_y = (cy - (h / 2.0)) / (h / 2.0)
                    results['target_found'] = True
                    results['target_center'] = (norm_x, norm_y)
                    results['target_area'] = float(area)

        # 2. Detecção de Rosto
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.face_cascade is not None:
            faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(30, 30))
            if len(faces) > 0:
                (fx, fy, fw, fh) = faces[0]
                face_cx = fx + fw / 2.0
                face_cy = fy + fh / 2.0
                norm_fx = (face_cx - (w / 2.0)) / (w / 2.0)
                norm_fy = (face_cy - (h / 2.0)) / (h / 2.0)
                results['face_found'] = True
                results['face_center'] = (norm_fx, norm_fy)

        # 3. Detecção de Obstáculo por Análise da Região Inferior do Quadro
        lower_region = gray[int(h * 0.6):h, :]
        mean_val = np.mean(lower_region)
        if mean_val < 30:  # Região muito escura/próxima a bloqueio
            results['obstacle_detected'] = True

        return results

    def capture_and_process(self) -> Dict[str, Any]:
        """Captura um quadro da câmera ativa e faz o processamento."""
        if not self.cv_available or self.cap is None or not self.cap.isOpened():
            return {
                'target_found': False,
                'target_center': (0.0, 0.0),
                'target_area': 0.0,
                'face_found': False,
                'face_center': (0.0, 0.0),
                'obstacle_detected': False
            }

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return {
                'target_found': False,
                'target_center': (0.0, 0.0),
                'target_area': 0.0,
                'face_found': False,
                'face_center': (0.0, 0.0),
                'obstacle_detected': False
            }

        return self.process_frame(frame)

    def close(self):
        if self.cap is not None:
            self.cap.release()


# =============================================================================
# 3. APRENDIZADO POR REFORÇO (Q-LEARNING) E MEMÓRIA PERSISTENTE
# =============================================================================

class ReinforcementLearningAgent:
    """
    Agente de Q-Learning para tomada de decisões autônomas e aprendizado contínuo.
    Estados discretizados baseados em:
      - Distância (Longe, Médio, Perto/Obstáculo)
      - Visão (Objeto Visível, Rosto Visível, Nenhum)
    Ações possíveis:
      - 0: Mover para frente (FORWARD)
      - 1: Girar para esquerda (TURN_LEFT)
      - 2: Girar para direita (TURN_RIGHT)
      - 3: Recuar (BACKWARD)
      - 4: Tentar Pegar Objeto (GRAB)
      - 5: Olhar / Centralizar Rosto (LOOK)
    """

    ACTIONS = ["FORWARD", "TURN_LEFT", "TURN_RIGHT", "BACKWARD", "GRAB", "LOOK"]

    def __init__(self, q_table_file: str = "q_table.json", alpha: float = 0.2, gamma: float = 0.9, epsilon: float = 0.2):
        self.q_table_file = q_table_file
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração
        self.q_table: Dict[str, List[float]] = {}
        self.load_q_table()

    def _get_state_key(self, dist_cm: float, target_found: bool, face_found: bool) -> str:
        """Discretiza as percepções sensoriais em uma chave de estado."""
        if dist_cm < 20.0:
            dist_cat = "OBSTACLE_CLOSE"
        elif dist_cm < 50.0:
            dist_cat = "MEDIUM_DIST"
        else:
            dist_cat = "CLEAR"

        if target_found:
            vision_cat = "TARGET_VISIBLE"
        elif face_found:
            vision_cat = "FACE_VISIBLE"
        else:
            vision_cat = "NONE"

        return f"{dist_cat}_{vision_cat}"

    def get_q_values(self, state_key: str) -> List[float]:
        """Retorna os Q-values para o estado informado, inicializando se necessário."""
        if state_key not in self.q_table:
            self.q_table[state_key] = [0.0] * len(self.ACTIONS)
        return self.q_table[state_key]

    def choose_action(self, dist_cm: float, target_found: bool, face_found: bool) -> Tuple[int, str]:
        """Escolhe uma ação com base na política Epsilon-Greedy."""
        state_key = self._get_state_key(dist_cm, target_found, face_found)
        q_vals = self.get_q_values(state_key)

        if random.random() < self.epsilon:
            action_idx = random.randint(0, len(self.ACTIONS) - 1)
        else:
            action_idx = int(np.argmax(q_vals)) if np is not None else q_vals.index(max(q_vals))

        return action_idx, self.ACTIONS[action_idx]

    def update_q_value(self, state_key: str, action_idx: int, reward: float, next_state_key: str):
        """Atualiza a Q-table usando a fórmula da Equação de Bellman."""
        current_q = self.get_q_values(state_key)[action_idx]
        next_max_q = max(self.get_q_values(next_state_key))
        new_q = current_q + self.alpha * (reward + self.gamma * next_max_q - current_q)
        self.q_table[state_key][action_idx] = new_q
        self.save_q_table()

    def calculate_reward(self, dist_cm: float, action_str: str, prev_dist_cm: float, target_found: bool) -> float:
        """Calcula o reforço (recompensa ou punição) para a ação tomada."""
        reward = 0.0

        # Colisão ou perigo próximo
        if dist_cm < 15.0:
            if action_str == "FORWARD":
                reward -= 10.0  # Punição alta por avançar contra obstáculo
            elif action_str in ["TURN_LEFT", "TURN_RIGHT", "BACKWARD"]:
                reward += 5.0   # Recompensa por se afastar do obstáculo
        else:
            if action_str == "FORWARD":
                reward += 2.0   # Recompensa por explorar o ambiente livre

        # Interação com objeto
        if target_found:
            if action_str == "GRAB":
                reward += 15.0  # Recompensa alta por pegar objeto
            elif action_str == "LOOK":
                reward += 3.0

        return reward

    def save_q_table(self):
        """Salva a Q-table em um arquivo JSON persistente."""
        try:
            with open(self.q_table_file, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[RLAgent] Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        """Carrega a Q-table do arquivo JSON se existir."""
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[RLAgent] Q-table carregada com {len(self.q_table)} estados aprendidos.")
            except Exception as e:
                print(f"[RLAgent] Erro ao carregar Q-table, iniciando nova: {e}")
                self.q_table = {}


class PersistentMemory:
    """
    Sistema de Memória Persistente de Longo Prazo do robô.
    Armazena conversas, preferências do usuário, registro de tarefas e estados do robô em `memory.json`.
    """

    def __init__(self, filepath: str = "memory.json"):
        self.filepath = filepath
        self.data: Dict[str, Any] = {
            "robot_name": "Humanoide-I",
            "owner": "Usuário",
            "conversation_history": [],
            "learned_facts": {},
            "execution_log": []
        }
        self.load_memory()

    def load_memory(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception as e:
                print(f"[Memory] Erro ao carregar memória: {e}")

    def save_memory(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[Memory] Erro ao salvar memória: {e}")

    def add_conversation(self, user_msg: str, robot_response: str):
        self.data["conversation_history"].append({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "user": user_msg,
            "robot": robot_response
        })
        # Mantém histórico das últimas 50 interações
        if len(self.data["conversation_history"]) > 50:
            self.data["conversation_history"] = self.data["conversation_history"][-50:]
        self.save_memory()

    def set_fact(self, key: str, value: Any):
        self.data["learned_facts"][key] = value
        self.save_memory()

    def get_fact(self, key: str, default=None) -> Any:
        return self.data["learned_facts"].get(key, default)


# =============================================================================
# 4. VOZ E INTEGRAÇÃO COM API GOOGLE GEMINI
# =============================================================================

class GeminiVoiceBrain:
    """
    Módulo de Inteligência de Voz usando a API Google Gemini.
    Integra conversação natural, raciocínio de alto nível e geração de comandos de ação.
    """

    def __init__(self, api_key: Optional[str] = None, memory: Optional[PersistentMemory] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.memory = memory
        self.client = None
        self._init_client()

    def _init_client(self):
        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-pro')
                print("[GeminiBrain] API Google Gemini configurada e pronta.")
            except Exception as e:
                print(f"[GeminiBrain] Aviso: Não foi possível carregar 'google-generativeai': {e}")
                self.model = None
        else:
            print("[GeminiBrain] Chave GEMINI_API_KEY não definida. Operando em modo inteligente offline.")
            self.model = None

    def process_speech_input(self, text_input: str) -> str:
        """
        Recebe texto (oriundo do microfone/reconhecimento de voz do Tablet no Pydroid 3)
        e retorna a resposta falada do robô.
        """
        if not text_input.strip():
            return "Não entendi o que você disse."

        # Se houver conexão e chave do Gemini
        if self.model is not None:
            try:
                context = ""
                if self.memory:
                    facts = json.dumps(self.memory.data.get("learned_facts", {}), ensure_ascii=False)
                    context = f"Você é o robô humanoide autônomo '{self.memory.data.get('robot_name')}'. Fatos memorizados: {facts}. "

                prompt = f"{context}Responda de forma sucinta e amigável para ser dita em voz em português: {text_input}"
                response = self.model.generate_content(prompt)
                robot_text = response.text.strip()
            except Exception as e:
                print(f"[GeminiBrain] Erro na consulta ao Gemini: {e}")
                robot_text = self._fallback_rule_response(text_input)
        else:
            robot_text = self._fallback_rule_response(text_input)

        if self.memory:
            self.memory.add_conversation(text_input, robot_text)

        return robot_text

    def _fallback_rule_response(self, text: str) -> str:
        """Motor de respostas baseadas em regras offline quando Gemini não está ativo."""
        txt = text.lower()
        if "olá" in txt or "oi" in txt:
            return "Olá! Sou seu robô humanoide autônomo. Como posso ajudar?"
        if "seu nome" in txt:
            name = self.memory.data.get("robot_name", "Robô Humanoide") if self.memory else "Robô"
            return f"Meu nome é {name}."
        if "andar" in txt or "frente" in txt:
            return "Entendido! Iniciando navegação para a frente."
        if "pegar" in txt or "pega" in txt:
            return "Ativando sensores de visão para localizar e pegar o objeto."
        if "parar" in txt:
            return "Parando todos os motores imediatamente."
        return f"Entendi o comando '{text}'. Executando ações autônomas."


# =============================================================================
# 5. CONTROLADOR INTEGRADO DO ROBÔ HUMANOIDE
# =============================================================================

class HumanoidRobotController:
    """
    Controlador Mestre do Robô Humanoide.
    Une visão, voz/Gemini, aprendizado por reforço, memória e ponte do Arduino.
    """

    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None):
        print("==========================================================")
        print("  INICIALIZANDO ROBÔ HUMANOIDE AUTÔNOMO (Pydroid 3 / OTG)")
        print("==========================================================")
        self.arduino = ArduinoBridge(port=serial_port)
        self.vision = VisionSystem()
        self.rl_agent = ReinforcementLearningAgent()
        self.memory = PersistentMemory()
        self.brain = GeminiVoiceBrain(api_key=gemini_api_key, memory=self.memory)

        self.running = False
        self.mode = "AUTONOMOUS"  # Opções: "AUTONOMOUS", "MANUAL", "VOICE"
        self.last_action = "STOP"

    def execute_rl_action(self, action_str: str, vision_data: Dict[str, Any]):
        """Traduz a ação escolhida pelo aprendizado por reforço em posições de servomotores."""
        pan, tilt, arm_l, arm_r, wheel_l, wheel_r = self.arduino.servos_state

        if action_str == "FORWARD":
            wheel_l, wheel_r = 130, 50  # Rodas contínuas em rotação oposta para avançar
        elif action_str == "BACKWARD":
            wheel_l, wheel_r = 50, 130  # Recuar
        elif action_str == "TURN_LEFT":
            wheel_l, wheel_r = 50, 50   # Girar no próprio eixo para esquerda
        elif action_str == "TURN_RIGHT":
            wheel_l, wheel_r = 130, 130 # Girar no próprio eixo para direita
        elif action_str == "GRAB":
            wheel_l, wheel_r = 90, 90   # Parado
            # Movimento do braço para simular apreensão
            arm_l = 150
            arm_r = 30
        elif action_str == "LOOK":
            wheel_l, wheel_r = 90, 90
            # Se encontrou rosto/alvo, ajusta os pan/tilt para centralizar
            if vision_data.get('target_found') or vision_data.get('face_found'):
                cx, cy = vision_data.get('target_center') if vision_data.get('target_found') else vision_data.get('face_center')
                pan = int(pan - (cx * 20))
                tilt = int(tilt + (cy * 20))
                pan = max(10, min(170, pan))
                tilt = max(10, min(170, tilt))

        self.arduino.set_all_servos(pan, tilt, arm_l, arm_r, wheel_l, wheel_r)
        self.last_action = action_str

    def run_autonomous_step(self):
        """Executa um ciclo do loop autônomo com Q-Learning."""
        dist = self.arduino.read_distance()
        vision_data = self.vision.capture_and_process()

        target_found = vision_data.get('target_found', False)
        face_found = vision_data.get('face_found', False)

        state_key = self.rl_agent._get_state_key(dist, target_found, face_found)
        action_idx, action_str = self.rl_agent.choose_action(dist, target_found, face_found)

        # Executa ação nos motores
        self.execute_rl_action(action_str, vision_data)

        # Pequena pausa para observar o resultado
        time.sleep(0.1)

        # Mede novo estado e aplica recompensa
        new_dist = self.arduino.read_distance()
        new_vision_data = self.vision.capture_and_process()
        next_state_key = self.rl_agent._get_state_key(new_dist, new_vision_data.get('target_found', False), new_vision_data.get('face_found', False))

        reward = self.rl_agent.calculate_reward(new_dist, action_str, dist, target_found)
        self.rl_agent.update_q_value(state_key, action_idx, reward, next_state_key)

        return {
            "dist": new_dist,
            "action": action_str,
            "reward": reward,
            "state": state_key
        }

    def voice_interaction(self, user_speech: str) -> str:
        """Processa comando de voz do usuário via Gemini API."""
        response = self.brain.process_speech_input(user_speech)
        print(f"[Voz / Robô fala]: {response}")
        return response

    def manual_servo_control(self, servo_id: int, angle: int):
        """Permite controle manual direto na tela do tablet."""
        self.arduino.set_single_servo(servo_id, angle)

    def draw_tablet_face_ui(self) -> str:
        """Retorna uma representação em texto do rosto interativo no tablet."""
        dist = self.arduino.read_distance()
        pan, tilt, arm_l, arm_r, w_l, w_r = self.arduino.servos_state
        face_str = f"""
   +---------------------------------------+
   |             [ ROSTO DO ROBÔ ]         |
   |                                       |
   |         (  o  )       (  o  )          |  Pan: {pan}° | Tilt: {tilt}°
   |                  <                    |  Distância: {dist:.1f} cm
   |               \\_______/               |  Última Ação: {self.last_action}
   |                                       |  Modo: {self.mode}
   +---------------------------------------+
        """
        return face_str


# =============================================================================
# MENU PRINCIPAL PARA UTILIZAÇÃO NO PYDROID 3
# =============================================================================

def main():
    robot = HumanoidRobotController()

    print("\n--- MENU DE CONTROLE DO ROBÔ HUMANOIDE ---")
    print("1. Modo Autônomo com Aprendizado por Reforço")
    print("2. Modo Interativo por Voz (Gemini API)")
    print("3. Tela de Rosto Interativa / Status")
    print("4. Controle Manual dos Servomotores")
    print("5. Sair")

    try:
        while True:
            choice = input("\nEscolha uma opção (1-5): ").strip()
            if choice == "1":
                print("\n[Iniciando Modo Autônomo - Pressione Ctrl+C para parar]")
                try:
                    for i in range(10): # Roda 10 passos de demonstração
                        status = robot.run_autonomous_step()
                        print(f"Passo {i+1}: Estado={status['state']} -> Ação={status['action']} | Recompensa={status['reward']:.1f} | Dist={status['dist']:.1f}cm")
                        time.sleep(0.5)
                except KeyboardInterrupt:
                    print("\nModo autônomo pausado.")

            elif choice == "2":
                user_text = input("Fale com o robô: ").strip()
                if user_text:
                    robot.voice_interaction(user_text)

            elif choice == "3":
                print(robot.draw_tablet_face_ui())

            elif choice == "4":
                try:
                    s_id = int(input("ID do Servo (0:Pan, 1:Tilt, 2:BraçoE, 3:BraçoD, 4:RodaE, 5:RodaD): "))
                    ang = int(input("Ângulo (0-180): "))
                    robot.manual_servo_control(s_id, ang)
                    print(f"Servo {s_id} ajustado para {ang}°")
                except ValueError:
                    print("Entrada inválida!")

            elif choice == "5":
                print("Encerrando o robô...")
                robot.arduino.close()
                robot.vision.close()
                break
            else:
                print("Opção inválida.")
    except KeyboardInterrupt:
        print("\nSaindo...")
        robot.arduino.close()
        robot.vision.close()


if __name__ == "__main__":
    main()
