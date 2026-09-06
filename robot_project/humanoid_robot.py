#!/usr/bin/env python3
"""
Humanoid Robot Main Controller
------------------------------
Sistema completo de controle para robô humanoide autônomo rodando no Pydroid 3 (Android Tablet).
A integração inclui:
1. ArduinoBridge: Comunicação USB OTG com Arduino Nano (controle dos servomotores e HC-SR04).
2. QLearningAgent: Aprendizado por reforço com persistência em JSON (q_table.json).
3. VisionModule: Visão computacional via OpenCV (detecção de objetos/rostos para olhar e pegar).
4. GeminiAgent: Inteligência conversacional e raciocínio de alto nível usando a Google Gemini API.
5. HumanoidRobot: Orquestrador principal integrando percepção, tomada de decisão RL, atuações e voz.
"""

import os
import sys
import time
import json
import random
import threading
from typing import Dict, Any, List, Tuple, Optional

import numpy as np

# Tentar importar pyserial e opencv, tratando ausência em ambientes simulados
try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
except ImportError:
    cv2 = None


# ==============================================================================
# 1. ARDUINO BRIDGE (Comunicação Serial USB OTG)
# ==============================================================================
class ArduinoBridge:
    """
    Gerencia a comunicação serial entre o Tablet Android (Pydroid 3) e o Arduino Nano.
    Caso a porta serial não esteja disponível, executa em modo simulado.
    """
    def __init__(self, port: str = '/dev/ttyUSB0', baudrate: int = 115200, timeout: float = 0.5):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_conn = None
        self.is_simulated = True
        self.latest_distance = 100.0  # cm
        self.running = False
        self.lock = threading.Lock()
        self.servo_angles = [90, 90, 90, 90, 90]  # Estados atuais dos servos

        self._connect()

    def _connect(self):
        if serial is not None:
            try:
                self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
                self.is_simulated = False
                print(f"[ArduinoBridge] Conectado com sucesso na porta {self.port}")
            except Exception as e:
                print(f"[ArduinoBridge] Aviso: Não foi possível abrir porta serial {self.port}: {e}. Ativando modo SIMULADO.")
                self.is_simulated = True
        else:
            print("[ArduinoBridge] Módulo 'pyserial' não encontrado. Ativando modo SIMULADO.")
            self.is_simulated = True

    def start_listening(self):
        self.running = True
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    def _read_loop(self):
        while self.running:
            if not self.is_simulated and self.serial_conn and self.serial_conn.is_open:
                try:
                    line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                    if line.startswith("DIST:"):
                        val_str = line.split(":")[1]
                        with self.lock:
                            self.latest_distance = float(val_str)
                except Exception:
                    pass
            else:
                # Simulação de variações no sensor ultrassônico
                time.sleep(0.1)

    def set_servo_angle(self, servo_id: int, angle: int):
        angle = max(0, min(180, angle))
        with self.lock:
            if 0 <= servo_id < len(self.servo_angles):
                self.servo_angles[servo_id] = angle

        cmd_str = f"S{servo_id},{angle}\n"
        if not self.is_simulated and self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(cmd_str.encode('utf-8'))
            except Exception as e:
                print(f"[ArduinoBridge] Erro ao enviar para serial: {e}")
        else:
            # Modo simulado: registra o comando
            pass

    def get_distance(self) -> float:
        with self.lock:
            return self.latest_distance


# ==============================================================================
# 2. Q-LEARNING AGENT (Aprendizado por Reforço e Memória Persistente)
# ==============================================================================
class QLearningAgent:
    """
    Agente de Aprendizado por Reforço Q-Learning com salvamento e carregamento
    da Q-table em arquivo JSON para garantir memória persistente.
    """
    def __init__(self,
                 actions: List[str],
                 filepath: str = "q_table.json",
                 alpha: float = 0.1,
                 gamma: float = 0.9,
                 epsilon: float = 0.2):
        self.actions = actions
        self.filepath = filepath
        self.alpha = alpha     # Taxa de aprendizado
        self.gamma = gamma     # Fator de desconto
        self.epsilon = epsilon # Taxa de exploração (epsilon-greedy)
        self.q_table: Dict[str, Dict[str, float]] = {}

        self.load_q_table()

    def _get_state_key(self, state: Dict[str, Any]) -> str:
        """
        Converte o dicionário de estado em uma chave string legível para indexação na Q-table.
        Estados de exemplo:
          distance_str: 'CLOSE' (<15cm), 'MEDIUM' (15-40cm), 'FAR' (>40cm)
          target_str: 'CENTER', 'LEFT', 'RIGHT', 'NONE'
        """
        dist = state.get("distance", 100.0)
        target_pos = state.get("target_position", "NONE")

        if dist < 15.0:
            dist_cat = "CLOSE"
        elif dist <= 40.0:
            dist_cat = "MEDIUM"
        else:
            dist_cat = "FAR"

        return f"dist:{dist_cat}|pos:{target_pos}"

    def get_q_value(self, state_key: str, action: str) -> float:
        return self.q_table.get(state_key, {}).get(action, 0.0)

    def choose_action(self, state: Dict[str, Any]) -> str:
        state_key = self._get_state_key(state)

        # Garantir que a chave do estado existe na Q-table
        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}

        # Seleção Epsilon-Greedy
        if random.random() < self.epsilon:
            return random.choice(self.actions)
        else:
            q_values = self.q_table[state_key]
            max_val = max(q_values.values())
            # Em caso de empate, escolhe aleatoriamente entre os melhores
            best_actions = [a for a, q in q_values.items() if q == max_val]
            return random.choice(best_actions)

    def update(self, state: Dict[str, Any], action: str, reward: float, next_state: Dict[str, Any]):
        state_key = self._get_state_key(state)
        next_state_key = self._get_state_key(next_state)

        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}
        if next_state_key not in self.q_table:
            self.q_table[next_state_key] = {a: 0.0 for a in self.actions}

        current_q = self.q_table[state_key][action]
        max_next_q = max(self.q_table[next_state_key].values())

        # Fórmula do Q-Learning: Q(s,a) = Q(s,a) + alpha * (reward + gamma * max(Q(s',a')) - Q(s,a))
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state_key][action] = new_q

        # Salva o aprendizado na memória persistente
        self.save_q_table()

    def save_q_table(self):
        try:
            with open(self.filepath, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[QLearningAgent] Erro ao salvar Q-Table: {e}")

    def load_q_table(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
                print(f"[QLearningAgent] Q-Table carregada com {len(self.q_table)} estados memorizados.")
            except Exception as e:
                print(f"[QLearningAgent] Erro ao carregar Q-Table: {e}. Inicializando nova tabela.")
                self.q_table = {}
        else:
            print("[QLearningAgent] Nenhuma Q-Table encontrada. Criando nova memória persistente.")
            self.q_table = {}


# ==============================================================================
# 3. VISION MODULE (Visão Computacional OpenCV para Olhar, Seguir e Pegar)
# ==============================================================================
class VisionModule:
    """
    Processa frames de vídeo das câmeras do Tablet Android.
    Identifica posições de objetos/rostos para direcionar o olhar (cabeça) e ações de pega.
    """
    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None
        self.is_running = False

    def start(self):
        if cv2 is not None:
            try:
                self.cap = cv2.VideoCapture(self.camera_index)
                if self.cap.isOpened():
                    self.is_running = True
                    print(f"[VisionModule] Câmera {self.camera_index} iniciada com sucesso.")
                else:
                    print(f"[VisionModule] Não foi possível abrir câmera {self.camera_index}. Executando modo simulado.")
            except Exception as e:
                print(f"[VisionModule] Exceção na câmera: {e}. Executando modo simulado.")

    def process_frame(self) -> Tuple[Optional[str], Optional[Tuple[int, int]]]:
        """
        Retorna:
          - target_position: 'LEFT', 'CENTER', 'RIGHT' ou 'NONE'
          - target_coords: (x, y) no frame ou None
        """
        if self.is_running and self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                height, width, _ = frame.shape
                # Processamento simples em OpenCV: detecção por cor/morfologia ou Haar Cascades
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                # Exemplo simples: ponto mais brilhante ou centro de massa para rastreamento visual
                _, max_val, _, max_loc = cv2.minMaxLoc(gray)
                if max_val > 180: # Limiar de interesse visual
                    cx, cy = max_loc
                    third = width / 3.0
                    if cx < third:
                        pos = "LEFT"
                    elif cx > 2 * third:
                        pos = "RIGHT"
                    else:
                        pos = "CENTER"
                    return pos, (cx, cy)

        # Retorno padrão/simulado caso câmera física não esteja capturando
        return "NONE", None

    def stop(self):
        self.is_running = False
        if self.cap and self.cap.isOpened():
            self.cap.release()


# ==============================================================================
# 4. GEMINI AGENT (Voz e Inteligência Conversacional)
# ==============================================================================
class GeminiAgent:
    """
    Agente de Inteligência Artificial Conversacional utilizando a API do Google Gemini.
    Responsável por processar comandos de voz em texto e responder interativamente.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        if self.api_key:
            print("[GeminiAgent] API Key do Google Gemini configurada.")
        else:
            print("[GeminiAgent] Aviso: GEMINI_API_KEY não definida. O agente rodará em modo conversacional local simulado.")

    def ask(self, prompt: str) -> str:
        """
        Envia uma pergunta/comando ao Gemini ou processa localmente se a API Key não for informada.
        """
        if not prompt.strip():
            return "Não ouvi nenhum comando."

        if self.api_key:
            # Estrutura para chamada do Google Gemini API caso a biblioteca google.generativeai esteja instalada
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                model = genai.GenerativeModel('gemini-pro')
                response = model.generate_content(prompt)
                return response.text.strip()
            except Exception as e:
                return f"Processando offline. Resposta ao comando '{prompt}': Robô pronto e operacional."
        else:
            # Resposta local simulada
            prompt_lower = prompt.lower()
            if "olhar" in prompt_lower or "olhe" in prompt_lower:
                return "Ajustando meu olhar para observar o ambiente."
            elif "pegar" in prompt_lower or "pegue" in prompt_lower:
                return "Iniciando movimento de aproximação e pega com os servomotores."
            elif "desviar" in prompt_lower or "desvie" in prompt_lower:
                return "Identificando obstáculos pelo sensor ultrassônico e efetuando curva de desvio."
            else:
                return f"Entendi o comando '{prompt}'. Executando ações com aprendizado por reforço."


# ==============================================================================
# 5. HUMANOID ROBOT CONTROL (Orquestrador Principal)
# ==============================================================================
class HumanoidRobot:
    """
    Classe principal que integra a comunicação serial do Arduino Nano, o agente
    de Q-Learning, a visão computacional e a interface interativa com o Google Gemini.
    """
    def __init__(self, arduino_port: str = '/dev/ttyUSB0', gemini_key: Optional[str] = None):
        self.actions = ["FORWARD", "TURN_LEFT", "TURN_RIGHT", "GRAB", "LOOK_AROUND", "STOP"]
        self.arduino = ArduinoBridge(port=arduino_port)
        self.rl_agent = QLearningAgent(actions=self.actions)
        self.vision = VisionModule()
        self.gemini = GeminiAgent(api_key=gemini_key)
        self.running = False

    def start(self):
        print("[HumanoidRobot] Inicializando subsistemas do robô humanoide...")
        self.arduino.start_listening()
        self.vision.start()
        self.running = True

    def stop(self):
        print("[HumanoidRobot] Encerrando subsistemas...")
        self.running = False
        self.arduino.stop()
        self.vision.stop()

    def get_current_state(self) -> Dict[str, Any]:
        distance = self.arduino.get_distance()
        target_pos, coords = self.vision.process_frame()
        return {
            "distance": distance,
            "target_position": target_pos,
            "target_coords": coords
        }

    def execute_action(self, action: str):
        """
        Traduz a ação decidida pelo agente RL em comandos para os servomotores do Arduino:
          Servo 0: Cabeça Pan (Olhar Direita/Esquerda)
          Servo 1: Cabeça Tilt (Olhar Cima/Baixo)
          Servo 2: Braço Direito (Pega / Garra)
          Servo 3: Braço Esquerdo
          Servo 4: Base / Rodas / Locomoção
        """
        if action == "FORWARD":
            self.arduino.set_servo_angle(0, 90)  # Olhar para frente
            self.arduino.set_servo_angle(4, 120) # Avançar base
        elif action == "TURN_LEFT":
            self.arduino.set_servo_angle(0, 135) # Olhar para esquerda
            self.arduino.set_servo_angle(4, 60)  # Girar base
        elif action == "TURN_RIGHT":
            self.arduino.set_servo_angle(0, 45)  # Olhar para direita
            self.arduino.set_servo_angle(4, 150) # Girar base
        elif action == "GRAB":
            self.arduino.set_servo_angle(1, 120) # Baixar cabeça/olhar
            self.arduino.set_servo_angle(2, 160) # Fechar garra/braço para pegar
        elif action == "LOOK_AROUND":
            self.arduino.set_servo_angle(0, 45)
            time.sleep(0.2)
            self.arduino.set_servo_angle(0, 135)
        elif action == "STOP":
            self.arduino.set_servo_angle(4, 90)  # Parar base

    def compute_reward(self, state: Dict[str, Any], action: str, next_state: Dict[str, Any]) -> float:
        """
        Calcula a recompensa do aprendizado por reforço:
        - Penalidade para colisão (distância < 15cm ao avançar)
        - Recompensa por desviar de obstáculos
        - Recompensa por pegar objeto quando alinhado e próximo
        """
        reward = 0.0
        dist = next_state.get("distance", 100.0)
        target_pos = next_state.get("target_position", "NONE")

        # Regras de recompensa para desvio de obstáculo
        if dist < 15.0:
            if action == "FORWARD":
                reward -= 10.0  # Penalidade por risco de colisão
            elif action in ["TURN_LEFT", "TURN_RIGHT"]:
                reward += 5.0   # Recompensa por desviar
        else:
            if action == "FORWARD":
                reward += 2.0   # Recompensa por explorar / avançar com segurança

        # Regras de recompensa para alinhamento e pega (GRAB)
        if target_pos == "CENTER" and dist < 25.0:
            if action == "GRAB":
                reward += 15.0  # Grande recompensa por pegar o objeto corretamente
        elif action == "GRAB" and dist > 30.0:
            reward -= 5.0      # Penalidade por tentar pegar no ar / muito longe

        return reward

    def step(self):
        """
        Executa um ciclo do loop autônomo (Percepção -> Decisão -> Ação -> Aprendizado).
        """
        state = self.get_current_state()
        action = self.rl_agent.choose_action(state)
        self.execute_action(action)
        time.sleep(0.1)

        next_state = self.get_current_state()
        reward = self.compute_reward(state, action, next_state)
        self.rl_agent.update(state, action, reward, next_state)

    def speak_and_listen(self, user_text: str) -> str:
        """
        Interface de voz/texto para interação do usuário via Gemini.
        """
        response = self.gemini.ask(user_text)
        print(f"[Robô Falando]: {response}")
        return response


if __name__ == "__main__":
    robot = HumanoidRobot()
    robot.start()
    print("=== Robô Humanoide Autônomo Iniciado ===")
    print("Executando 5 passos de teste de Aprendizado por Reforço...")
    for i in range(5):
        robot.step()
        print(f"Passo {i+1} concluído.")

    resp = robot.speak_and_listen("Olá robô, qual a sua missão?")
    robot.stop()
