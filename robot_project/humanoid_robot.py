#!/usr/bin/env python3
"""
Robô Humanoide Autônomo - Sistema de Controle Principal
-------------------------------------------------------
Desenvolvido para execução no Pydroid 3 (Android tablet) / Python 3.
Integra comunicação Serial USB OTG com Arduino Nano, Visão Computacional (OpenCV),
IA Generativa / Voz (Gemini API), Aprendizado por Reforço (Q-learning) e Memória Persistente.
"""

import os
import sys
import time
import json
import random
import logging
from typing import Dict, Any, List, Tuple, Optional

# Configuração de Logs
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger("HumanoidRobot")

# Imports condicionais com fallback gracioso para ambiente sem portas seriais ou sem webcam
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
    import urllib.request
    import urllib.error
except ImportError:
    urllib = None


class ArduinoController:
    """
    Subsistema de Comunicação Serial com o Arduino Nano via USB OTG.
    Suporta modo simulado quando o hardware não estiver conectado fisicamente.
    """
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 9600, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock or (serial is None)
        self.connection = None
        self.last_distance = 999.0

        if not self.mock:
            self.connect()

    def connect(self) -> bool:
        if self.mock:
            logger.info("Modo simulado ativado para ArduinoController (sem porta serial real).")
            return True
        try:
            self.connection = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(2)  # Aguarda inicialização do Arduino
            logger.info(f"Conectado ao Arduino Nano na porta {self.port}.")
            return True
        except Exception as e:
            logger.warning(f"Falha ao conectar na porta {self.port}: {e}. Ativando modo simulado.")
            self.mock = True
            return False

    def send_command(self, command: str) -> str:
        """Envia um comando serial para o Arduino e lê a resposta."""
        cmd_str = command.strip()
        if self.mock or not self.connection:
            logger.debug(f"[MOCK SERIAL SEND]: {cmd_str}")
            if cmd_str.startswith("PING"):
                return f"DIST:{self.last_distance}"
            return "OK:MOCK"

        try:
            self.connection.write((cmd_str + "\n").encode('utf-8'))
            response = self.connection.readline().decode('utf-8').strip()
            if response.startswith("DIST:"):
                try:
                    self.last_distance = float(response.split(":")[1])
                except ValueError:
                    pass
            return response
        except Exception as e:
            logger.error(f"Erro na comunicação serial: {e}")
            return "ERR:COMMUNICATION_FAILED"

    def set_head(self, pan: int, tilt: int) -> str:
        """Ajusta os ângulos da cabeça (0 a 180)."""
        return self.send_command(f"LOOK:{pan},{tilt}")

    def set_arms(self, left_arm: int, right_arm: int) -> str:
        """Ajusta as posições dos braços/garras (0 a 180)."""
        return self.send_command(f"GRAB:{left_arm},{right_arm}")

    def set_movement(self, left_leg: int, right_leg: int) -> str:
        """Ajusta o movimento das pernas/base (0 a 180)."""
        return self.send_command(f"MOVE:{left_leg},{right_leg}")

    def get_distance(self) -> float:
        """Solicita a distância atual medida pelo sensor ultrassônico."""
        resp = self.send_command("PING")
        if resp.startswith("DIST:"):
            try:
                self.last_distance = float(resp.split(":")[1])
            except ValueError:
                pass
        return self.last_distance

    def home(self) -> str:
        """Retorna todos os servomotores para a posição neutra (90°)."""
        return self.send_command("HOME")

    def close(self):
        if self.connection and not self.mock:
            try:
                self.connection.close()
                logger.info("Conexão serial encerrada.")
            except Exception:
                pass


class VisionSystem:
    """
    Subsistema de Visão Computacional baseado em OpenCV.
    Processa quadros de câmeras (frontal/traseira do tablet ou USB webcam),
    realiza rastreamento de rostos, detecção de alvos coloridos para pega, e estimativa de posição.
    """
    def __init__(self, camera_index: int = 0, mock: bool = False):
        self.camera_index = camera_index
        self.mock = mock or (cv2 is None)
        self.cap = None
        self.face_cascade = None

        if not self.mock:
            self.init_camera()

    def init_camera(self) -> bool:
        if self.mock:
            logger.info("Modo simulado ativado para VisionSystem (sem OpenCV/câmera real).")
            return True
        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            if not self.cap.isOpened():
                logger.warning(f"Não foi possível abrir a câmera {self.camera_index}. Ativando modo simulado.")
                self.mock = True
                return False

            # Carrega o classificador de rostos Haar Cascade padrão
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            if os.path.exists(cascade_path):
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            logger.info(f"Câmera {self.camera_index} e modelo de visão inicializados com sucesso.")
            return True
        except Exception as e:
            logger.warning(f"Erro na inicialização da câmera: {e}. Usando modo simulado.")
            self.mock = True
            return False

    def capture_frame(self) -> Optional[Any]:
        """Captura um quadro da câmera ativa."""
        if self.mock or self.cap is None:
            # Retorna uma imagem sintética para testes
            if np is not None:
                img = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(img, "MOCK VISION", (200, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                return img
            return None

        ret, frame = self.cap.read()
        if not ret:
            logger.warning("Falha ao capturar quadro da câmera.")
            return None
        return frame

    def detect_face(self, frame: Optional[Any] = None) -> Dict[str, Any]:
        """
        Detecta a presença de rostos na imagem.
        Retorna dicionário com status, coordenadas do centro e deslocamento do centro da imagem (-1.0 a 1.0).
        """
        if frame is None:
            frame = self.capture_frame()

        if self.mock or frame is None or self.face_cascade is None:
            # Rastreamento simulado para testes sem hardware
            return {
                "detected": True,
                "count": 1,
                "center_x": 320,
                "center_y": 240,
                "offset_x": 0.0,
                "offset_y": 0.0,
                "bounding_box": (220, 140, 200, 200)
            }

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))

        if len(faces) == 0:
            return {"detected": False, "count": 0, "offset_x": 0.0, "offset_y": 0.0}

        # Seleciona o maior rosto detectado
        largest_face = max(faces, key=lambda rect: rect[2] * rect[3])
        x, y, w, h = largest_face
        center_x = x + w // 2
        center_y = y + h // 2

        frame_h, frame_w = frame.shape[:2]
        offset_x = round((center_x - (frame_w / 2.0)) / (frame_w / 2.0), 2)
        offset_y = round((center_y - (frame_h / 2.0)) / (frame_h / 2.0), 2)

        return {
            "detected": True,
            "count": len(faces),
            "center_x": center_x,
            "center_y": center_y,
            "offset_x": offset_x,
            "offset_y": offset_y,
            "bounding_box": (int(x), int(y), int(w), int(h))
        }

    def detect_target_object(self, frame: Optional[Any] = None) -> Dict[str, Any]:
        """
        Detecta objetos de interesse para a habilidade 'PEGA' usando contornos de cor.
        """
        if frame is None:
            frame = self.capture_frame()

        if self.mock or frame is None:
            return {
                "detected": True,
                "center_x": 320,
                "center_y": 240,
                "area": 5000,
                "ready_to_grab": True
            }

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Faixa de cor vermelha/alvo padrão
        lower_red1 = np.array([0, 120, 70])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 120, 70])
        upper_red2 = np.array([180, 255, 255])

        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return {"detected": False, "area": 0, "ready_to_grab": False}

        c = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(c)
        if area < 500:
            return {"detected": False, "area": area, "ready_to_grab": False}

        M = cv2.moments(c)
        if M["m00"] == 0:
            return {"detected": False, "area": area, "ready_to_grab": False}

        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"])
        ready = area > 4000  # Objeto suficientemente próximo para garra fechar

        return {
            "detected": True,
            "center_x": cx,
            "center_y": cy,
            "area": area,
            "ready_to_grab": ready
        }

    def release(self):
        if self.cap and not self.mock:
            self.cap.release()
            logger.info("Câmera liberada com sucesso.")


class PersistentMemory:
    """
    Sistema de Memória Persistente do Robô.
    Armazena histórico de conversas, preferências do usuário e fatos aprendidos em arquivo JSON local.
    """
    def __init__(self, filepath: str = "robot_project/memory.json"):
        self.filepath = filepath
        self.memory_data = {
            "user_name": "Criador",
            "learned_facts": [],
            "conversation_history": [],
            "last_active": None
        }
        self.load()

    def load(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.memory_data = json.load(f)
                logger.info(f"Memória persistente carregada de {self.filepath}.")
            except Exception as e:
                logger.error(f"Erro ao carregar memória persistente: {e}")

    def save(self):
        try:
            self.memory_data["last_active"] = time.strftime("%Y-%m-%d %H:%M:%S")
            os.makedirs(os.path.dirname(self.filepath) or ".", exist_ok=True)
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.memory_data, f, ensure_ascii=False, indent=2)
            logger.info("Memória persistente salva com sucesso.")
        except Exception as e:
            logger.error(f"Erro ao salvar memória persistente: {e}")

    def add_fact(self, fact: str):
        if fact not in self.memory_data["learned_facts"]:
            self.memory_data["learned_facts"].append(fact)
            self.save()

    def add_conversation(self, role: str, text: str):
        self.memory_data["conversation_history"].append({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "role": role,
            "text": text
        })
        # Mantém histórico recente limitado
        if len(self.memory_data["conversation_history"]) > 50:
            self.memory_data["conversation_history"] = self.memory_data["conversation_history"][-50:]
        self.save()

    def get_context_summary(self) -> str:
        facts_str = "; ".join(self.memory_data["learned_facts"]) if self.memory_data["learned_facts"] else "Nenhum fato gravado ainda."
        return f"Nome do usuário: {self.memory_data.get('user_name', 'Amigo')}. Fatos aprendidos: {facts_str}."


class GeminiVoiceAssistant:
    """
    Assistente de Voz / IA Generativa integrando a API do Google Gemini.
    Usa HTTP nativo (urllib) para evitar dependências externas complexas no Pydroid 3.
    """
    def __init__(self, api_key: Optional[str] = None, memory: Optional[PersistentMemory] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.memory = memory or PersistentMemory()

    def set_api_key(self, api_key: str):
        self.api_key = api_key

    def generate_response(self, user_input: str) -> str:
        """
        Envia mensagem do usuário para a API Gemini e retorna resposta contextualizada.
        Se a chave da API não estiver disponível, executa fallback local inteligente.
        """
        if self.memory:
            self.memory.add_conversation("user", user_input)

        if not self.api_key:
            fallback_resp = self._offline_fallback(user_input)
            if self.memory:
                self.memory.add_conversation("robot", fallback_resp)
            return fallback_resp

        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.api_key}"

        context = self.memory.get_context_summary() if self.memory else ""
        prompt = (
            f"Você é o robô humanoide autônomo com inteligência geral. Responda de forma amigável, clara e concisa em português.\n"
            f"Contexto da Memória Persistente: {context}\n"
            f"Usuário diz: {user_input}"
        )

        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }]
        }

        try:
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode("utf-8"))
                text_response = result['candidates'][0]['content']['parts'][0]['text'].strip()
                if self.memory:
                    self.memory.add_conversation("robot", text_response)
                return text_response
        except Exception as e:
            logger.error(f"Erro ao chamar API Gemini: {e}")
            fallback = self._offline_fallback(user_input) + " (Modo offline)"
            if self.memory:
                self.memory.add_conversation("robot", fallback)
            return fallback

    def _offline_fallback(self, text: str) -> str:
        """Respostas pré-definidas em modo offline."""
        text_lower = text.lower()
        if "olá" in text_lower or "oi" in text_lower:
            return "Olá! Sou seu robô humanoide autônomo. Como posso ajudar?"
        elif "quem é você" in text_lower:
            return "Sou um robô humanoide autônomo equipado com Arduino, Pydroid 3, visão computacional e IA."
        elif "pegar" in text_lower or "pega" in text_lower:
            return "Iniciando modo de busca e garra para pegar o objeto."
        elif "olhar" in text_lower or "olha" in text_lower:
            return "Ajustando posição da cabeça para rastrear visualmente."
        elif "desviar" in text_lower or "andar" in text_lower:
            return "Ativando sistema de desvio de obstáculos e movimentação autônoma."
        else:
            return f"Entendi sua solicitação: '{text}'. Processando comando autônomo."


class RLAgent:
    """
    Subsistema de Aprendizado por Reforço baseado em Q-Learning.
    Permite que o robô aprenda autoconstruindo políticas para navegação/desvio de obstáculos e agarrar objetos.
    Persiste a Q-table em arquivo JSON para retenção contínua de aprendizado.
    """
    def __init__(self,
                 actions: Optional[List[str]] = None,
                 alpha: float = 0.1,
                 gamma: float = 0.9,
                 epsilon: float = 0.2,
                 filepath: str = "robot_project/q_table.json"):
        self.actions = actions or ["FORWARD", "TURN_LEFT", "TURN_RIGHT", "GRAB", "LOOK_AROUND"]
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (epsilon-greedy)
        self.filepath = filepath
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def load_q_table(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                logger.info(f"Q-table carregada de {self.filepath} com {len(self.q_table)} estados.")
            except Exception as e:
                logger.error(f"Erro ao carregar Q-table: {e}")

    def save_q_table(self):
        try:
            os.makedirs(os.path.dirname(self.filepath) or ".", exist_ok=True)
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
            logger.info("Q-table salva com sucesso.")
        except Exception as e:
            logger.error(f"Erro ao salvar Q-table: {e}")

    def get_state_key(self, distance: float, target_detected: bool, face_detected: bool) -> str:
        """Discretiza os dados dos sensores e visão para formar a chave de estado do Q-Learning."""
        if distance < 15.0:
            dist_state = "CRITICAL_NEAR"
        elif distance < 40.0:
            dist_state = "NEAR"
        else:
            dist_state = "FAR"

        target_state = "TARGET_YES" if target_detected else "TARGET_NO"
        face_state = "FACE_YES" if face_detected else "FACE_NO"

        return f"{dist_state}_{target_state}_{face_state}"

    def choose_action(self, state: str) -> str:
        """Escolhe uma ação usando a política epsilon-greedy."""
        if state not in self.q_table:
            self.q_table[state] = {action: 0.0 for action in self.actions}

        # Exploração vs Explotação
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        # Seleciona a ação com maior valor Q
        q_values = self.q_table[state]
        max_q = max(q_values.values())
        best_actions = [a for a, q in q_values.items() if q == max_q]
        return random.choice(best_actions)

    def update_q_value(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza o valor Q usando a equação de Bellman e salva o estado."""
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.actions}

        current_q = self.q_table[state][action]
        max_next_q = max(self.q_table[next_state].values())

        # Equação do Q-Learning
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = round(new_q, 4)
        self.save_q_table()

    def compute_reward(self, distance: float, target_detected: bool, action_taken: str) -> float:
        """Calcula a recompensa baseada nos estados do sensor e na ação executada."""
        reward = 0.0

        # Recompensas de desvio de obstáculos
        if distance < 15.0:
            if action_taken in ["TURN_LEFT", "TURN_RIGHT"]:
                reward += 10.0  # Boa escolha ao desviar
            elif action_taken == "FORWARD":
                reward -= 20.0  # Colisão iminente
        else:
            if action_taken == "FORWARD":
                reward += 5.0   # Movimento seguro para frente

        # Recompensas para tarefa de agarrar objeto
        if target_detected:
            if action_taken == "GRAB":
                reward += 25.0
            elif action_taken == "LOOK_AROUND":
                reward += 2.0

        return reward


class HumanoidRobotController:
    """
    Controlador Central do Robô Humanoide Autônomo.
    Orquestra a visão, comunicação serial com o Arduino Nano, o agente de reforço,
    a memória persistente e a assistente de voz Gemini.
    """
    def __init__(self, serial_port: str = "/dev/ttyUSB0", camera_index: int = 0, mock: bool = False):
        self.mock = mock
        self.arduino = ArduinoController(port=serial_port, mock=mock)
        self.vision = VisionSystem(camera_index=camera_index, mock=mock)
        self.memory = PersistentMemory()
        self.voice = GeminiVoiceAssistant(memory=self.memory)
        self.rl_agent = RLAgent()
        self.running = False

    def execute_action(self, action: str):
        """Traduz a ação escolhida pela IA em comandos físicos para os servos do Arduino."""
        logger.info(f"Executando Ação Física: {action}")

        if action == "FORWARD":
            # Passos simulados ou marcha nas pernas
            self.arduino.set_movement(110, 70)
            time.sleep(0.3)
            self.arduino.set_movement(70, 110)
            time.sleep(0.3)
            self.arduino.set_movement(90, 90)

        elif action == "TURN_LEFT":
            self.arduino.set_movement(60, 120)
            self.arduino.set_head(135, 90)
            time.sleep(0.5)
            self.arduino.set_movement(90, 90)

        elif action == "TURN_RIGHT":
            self.arduino.set_movement(120, 60)
            self.arduino.set_head(45, 90)
            time.sleep(0.5)
            self.arduino.set_movement(90, 90)

        elif action == "GRAB":
            # Fecha garras para pegar objeto
            self.arduino.set_arms(150, 30)
            time.sleep(0.5)

        elif action == "LOOK_AROUND":
            # Varredura com a cabeça
            self.arduino.set_head(45, 90)
            time.sleep(0.3)
            self.arduino.set_head(135, 90)
            time.sleep(0.3)
            self.arduino.set_head(90, 90)

    def run_autonomous_step(self) -> Dict[str, Any]:
        """Executa um ciclo completo da malha autônoma de percepção -> decisão -> ação -> aprendizado."""
        # 1. Percepção
        dist = self.arduino.get_distance()
        face_info = self.vision.detect_face()
        target_info = self.vision.detect_target_object()

        # Ajuste dinâmico do olhar se houver rosto
        if face_info.get("detected"):
            offset_x = face_info.get("offset_x", 0.0)
            pan_angle = int(90 - (offset_x * 45))
            self.arduino.set_head(max(0, min(180, pan_angle)), 90)

        # 2. Estado do RL
        state = self.rl_agent.get_state_key(
            distance=dist,
            target_detected=target_info.get("detected", False),
            face_detected=face_info.get("detected", False)
        )

        # 3. Decisão
        action = self.rl_agent.choose_action(state)

        # 4. Ação
        self.execute_action(action)

        # 5. Nova percepção pós-ação
        next_dist = self.arduino.get_distance()
        next_target_info = self.vision.detect_target_object()
        next_face_info = self.vision.detect_face()

        next_state = self.rl_agent.get_state_key(
            distance=next_dist,
            target_detected=next_target_info.get("detected", False),
            face_detected=next_face_info.get("detected", False)
        )

        # 6. Recompensa & Atualização do Aprendizado
        reward = self.rl_agent.compute_reward(
            distance=dist,
            target_detected=target_info.get("detected", False),
            action_taken=action
        )
        self.rl_agent.update_q_value(state, action, reward, next_state)

        return {
            "state": state,
            "action": action,
            "reward": reward,
            "next_state": next_state,
            "distance_cm": dist
        }

    def start_autonomous_loop(self, max_steps: Optional[int] = None):
        """Inicia o loop contínuo de autonomia do robô."""
        self.running = True
        step_count = 0
        logger.info("+++ LOOP AUTÔNOMO INICIADO +++")

        try:
            while self.running:
                step_res = self.run_autonomous_step()
                logger.info(f"Passo {step_count + 1}: Estado={step_res['state']} | Ação={step_res['action']} | Recompensa={step_res['reward']}")

                step_count += 1
                if max_steps and step_count >= max_steps:
                    logger.info("Limite de passos alcançado.")
                    break
                time.sleep(0.5)
        except KeyboardInterrupt:
            logger.info("Loop autônomo interrompido pelo usuário.")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        self.arduino.home()
        self.vision.release()
        logger.info("Controlador do Robô finalizado com segurança.")


def display_manual_config_menu(controller: HumanoidRobotController):
    """Interface de configuração manual e testes no tablet (Pydroid 3)."""
    while True:
        print("\n==============================================")
        print("  PAINEL DE CONFIGURAÇÃO MANUAL DO ROBÔ (Pydroid)")
        print("==============================================")
        print("1. Configurar Chave da API do Gemini")
        print("2. Testar Conversa de Voz / Texto")
        print("3. Testar Visão (Rosto / Objeto Alvo)")
        print("4. Testar Servos (Cabeça, Braços, Pernas)")
        print("5. Adicionar Fato na Memória Persistente")
        print("6. Iniciar Loop Autônomo (Reforço + Visão)")
        print("7. Sair")

        choice = input("\nEscolha uma opção (1-7): ").strip()

        if choice == "1":
            key = input("Digite a sua API KEY do Gemini: ").strip()
            controller.voice.set_api_key(key)
            print("Chave da API do Gemini atualizada com sucesso!")

        elif choice == "2":
            user_msg = input("Digite uma mensagem para o robô: ").strip()
            if user_msg:
                resp = controller.voice.generate_response(user_msg)
                print(f"\nRobô responde: {resp}")

        elif choice == "3":
            print("\nCapturando dados das câmeras...")
            face = controller.vision.detect_face()
            target = controller.vision.detect_target_object()
            print(f"Rosto Detectado: {face}")
            print(f"Objeto Alvo Detectado: {target}")

        elif choice == "4":
            print("\n1. Mover Cabeça")
            print("2. Mover Braços/Garras")
            print("3. Mover Pernas/Base")
            print("4. Retornar ao Neutro (Home)")
            sub_c = input("Opção: ").strip()
            if sub_c == "1":
                controller.arduino.set_head(45, 90)
                time.sleep(0.5)
                controller.arduino.set_head(135, 90)
            elif sub_c == "2":
                controller.arduino.set_arms(150, 30)
                time.sleep(0.5)
                controller.arduino.set_arms(30, 150)
            elif sub_c == "3":
                controller.arduino.set_movement(110, 70)
                time.sleep(0.5)
                controller.arduino.set_movement(70, 110)
            elif sub_c == "4":
                controller.arduino.home()

        elif choice == "5":
            fact = input("Digite um fato para o robô aprender: ").strip()
            if fact:
                controller.memory.add_fact(fact)
                print("Fato adicionado à memória persistente!")

        elif choice == "6":
            steps_str = input("Quantos passos autônomos deseja rodar? (Pressione Enter para ilimitado): ").strip()
            max_steps = int(steps_str) if steps_str.isdigit() else None
            controller.start_autonomous_loop(max_steps=max_steps)

        elif choice == "7":
            controller.stop()
            print("Saindo do painel...")
            break
        else:
            print("Opção inválida!")


if __name__ == "__main__":
    # Inicializa o controlador do robô
    robot = HumanoidRobotController(mock=True)
    display_manual_config_menu(robot)
