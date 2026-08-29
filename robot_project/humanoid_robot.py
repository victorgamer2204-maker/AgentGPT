"""
Controlador Principal para Robô Humanoide Autônomo
Compatível com Pydroid 3 (Android Tablet + USB OTG) e PC.
Recursos:
- Visão Computacional (OpenCV) para rastreamento de alvos / objetos a pegar
- Aprendizado por Reforço (Q-Learning) com persistência em JSON
- Comunicação Serial com Arduino Nano (com Fallback Mock/Simulação)
- Interface de Voz e Raciocínio via API Google Gemini
"""

import os
import json
import random
import time
from typing import Dict, Tuple, List, Optional, Any

# Tenta importar serial (pyserial). Se não disponível ou sem dispositivo, usa simulação.
try:
    import serial  # type: ignore
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

# Tenta importar opencv. Se não disponível, simula imagem/visão.
try:
    import cv2  # type: ignore
    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False

# Tenta importar google.generativeai.
try:
    import google.generativeai as genai  # type: ignore
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


class QLearningAgent:
    """Agente de Aprendizado por Reforço com Persistência da Tabela Q."""

    def __init__(self,
                 actions: List[str],
                 learning_rate: float = 0.1,
                 discount_factor: float = 0.9,
                 epsilon: float = 0.2,
                 q_table_path: str = "q_table.json"):
        self.actions = actions
        self.alpha = learning_rate
        self.gamma = discount_factor
        self.epsilon = epsilon
        self.q_table_path = q_table_path
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def get_state_key(self, state_dict: Dict[str, Any]) -> str:
        """Converte um dicionário de estado em uma string legível para chave."""
        return json.dumps(state_dict, sort_keys=True)

    def choose_action(self, state_key: str) -> str:
        """Seleciona uma ação usando política Epsilon-Greedy."""
        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}

        if random.random() < self.epsilon:
            return random.choice(self.actions)

        state_actions = self.q_table[state_key]
        max_value = max(state_actions.values())
        best_actions = [a for a, val in state_actions.items() if val == max_value]
        return random.choice(best_actions)

    def update(self, state_key: str, action: str, reward: float, next_state_key: str):
        """Atualiza o valor Q segundo a equação do Q-Learning."""
        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}

        if next_state_key not in self.q_table:
            self.q_table[next_state_key] = {a: 0.0 for a in self.actions}

        old_value = self.q_table[state_key][action]
        next_max = max(self.q_table[next_state_key].values())
        new_value = old_value + self.alpha * (reward + self.gamma * next_max - old_value)
        self.q_table[state_key][action] = new_value

    def save_q_table(self):
        """Salva a tabela Q no arquivo JSON persistente."""
        try:
            with open(self.q_table_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[Q-Learning] Erro ao salvar tabela Q: {e}")

    def load_q_table(self):
        """Carrega a tabela Q de arquivo JSON, se existir."""
        if os.path.exists(self.q_table_path):
            try:
                with open(self.q_table_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[Q-Learning] Tabela Q carregada de {self.q_table_path}")
            except Exception as e:
                print(f"[Q-Learning] Falha ao ler tabela Q, iniciando nova: {e}")
                self.q_table = {}


class SerialHardwareBridge:
    """Ponte de Comunicação Serial com o Arduino Nano com fallback de simulação."""

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 9600):
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self.is_simulated = True
        self.last_simulated_distance = 30  # cm em simulação
        self.connect()

    def connect(self):
        if SERIAL_AVAILABLE:
            try:
                self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
                self.is_simulated = False
                time.sleep(2)  # Aguarda inicialização do Arduino
                print(f"[Hardware] Conectado ao Arduino em {self.port}")
            except Exception as e:
                print(f"[Hardware] Não foi possível conectar a {self.port} ({e}). Usando modo Simulado.")
                self.is_simulated = True
        else:
            print("[Hardware] Módulo 'pyserial' não instalado. Usando modo Simulado.")
            self.is_simulated = True

    def send_command(self, cmd: str) -> str:
        """Envia um comando serial e retorna a resposta."""
        if not self.is_simulated and self.ser and self.ser.is_open:
            try:
                self.ser.write((cmd + "\n").encode('utf-8'))
                response = self.ser.readline().decode('utf-8').strip()
                return response
            except Exception as e:
                print(f"[Hardware] Erro de comunicação serial: {e}")
                return "ERR:COMM"
        else:
            # Respostas em modo simulado
            if cmd == "PING":
                return "PONG"
            elif cmd == "READ_DIST":
                # Simula uma variação aleatória de distância
                self.last_simulated_distance = max(5, min(200, self.last_simulated_distance + random.randint(-5, 5)))
                return f"DIST:{self.last_simulated_distance}"
            elif cmd.startswith("SERVO:") or cmd.startswith("HEAD:") or cmd.startswith("GRAB:"):
                return f"ACK:SIMULATED:{cmd}"
            return f"ACK:{cmd}"

    def get_distance(self) -> int:
        """Obtém a distância lida do sensor ultrassônico em cm."""
        resp = self.send_command("READ_DIST")
        if resp.startswith("DIST:"):
            try:
                return int(resp.split(":")[1])
            except ValueError:
                return 999
        return 999

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()


class ComputerVisionSystem:
    """Sistema de Visão Computacional para detecção de objetos/olhares usando OpenCV."""

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None

    def capture_frame(self) -> Optional[Any]:
        """Captura um frame da câmera."""
        if not OPENCV_AVAILABLE:
            return None

        if self.cap is None:
            self.cap = cv2.VideoCapture(self.camera_index)

        if self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                return frame
        return None

    def detect_target(self) -> Tuple[bool, int, int]:
        """
        Detecta se há um objeto/alvo na imagem e retorna suas coordenadas relativas (X, Y).
        Retorna (encontrado, x, y) com valores entre -100 e 100 referentes ao centro da tela.
        """
        frame = self.capture_frame()
        if frame is None:
            # Em modo simulado sem câmera física, gera posição simulada
            found = random.choice([True, False])
            x = random.randint(-50, 50) if found else 0
            y = random.randint(-50, 50) if found else 0
            return found, x, y

        h, w, _ = frame.shape
        # Converte para HSV para detecção simples por cor (exemplo: cor brilhante)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Faixa de cor padrão para teste
        mask = cv2.inRange(hsv, (35, 50, 50), (85, 255, 255))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) > 300:
                M = cv2.moments(largest)
                if M["m00"] > 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    # Normaliza de -100 a 100 a partir do centro
                    norm_x = int(((cx - (w / 2)) / (w / 2)) * 100)
                    norm_y = int(((cy - (h / 2)) / (h / 2)) * 100)
                    return True, norm_x, norm_y

        return False, 0, 0

    def release(self):
        if self.cap is not None:
            self.cap.release()


class GeminiVoiceBrain:
    """Módulo de Razão e Fala interativa usando a API do Google Gemini."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.model = None
        if GEMINI_AVAILABLE and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                print("[Gemini] API Gemini inicializada com sucesso.")
            except Exception as e:
                print(f"[Gemini] Falha ao carregar Gemini API: {e}")
        else:
            print("[Gemini] Chave API não encontrada ou biblioteca ausente. Módulo operando offline.")

    def talk_and_think(self, user_prompt: str, robot_context: str = "") -> str:
        """Gera resposta conversacional e decisão em texto para o robô."""
        if self.model:
            prompt_full = (
                f"Você é um robô humanoide autônomo e amigável controlado via Pydroid/Arduino.\n"
                f"Contexto do robô: {robot_context}\n"
                f"Entrada do usuário/ambiente: {user_prompt}\n"
                f"Responda de forma sucinta e direta em Português."
            )
            try:
                response = self.model.generate_content(prompt_full)
                return response.text.strip()
            except Exception as e:
                return f"[Gemini offline] Entendido: {user_prompt}"
        return f"[Modo Local] Resposta simulada para: {user_prompt}"


class HumanoidRobotController:
    """Controlador Integrado do Robô Humanoide Autônomo."""

    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None):
        self.hardware = SerialHardwareBridge(port=serial_port)
        self.vision = ComputerVisionSystem()
        self.brain = GeminiVoiceBrain(api_key=gemini_api_key)

        # Ações do aprendizado por reforço:
        # MOVE_FORWARD, TURN_LEFT, TURN_RIGHT, LOOK_AROUND, GRAB_OBJECT, RELEASE_OBJECT
        actions = ["MOVE_FORWARD", "TURN_LEFT", "TURN_RIGHT", "LOOK_AROUND", "GRAB_OBJECT", "RELEASE_OBJECT"]
        self.rl_agent = QLearningAgent(actions=actions)

        # Estado dos servos
        self.head_pan = 90
        self.head_tilt = 90

    def perceive_environment(self) -> Dict[str, Any]:
        """Obtém estado atual a partir de sensores de distância e visão."""
        distance = self.hardware.get_distance()

        # Categorizar distância: NEAR (<20cm), MEDIUM (20-60cm), FAR (>60cm)
        if distance < 20:
            dist_cat = "NEAR"
        elif distance <= 60:
            dist_cat = "MEDIUM"
        else:
            dist_cat = "FAR"

        target_found, tx, ty = self.vision.detect_target()

        return {
            "distance": dist_cat,
            "target_visible": target_found
        }

    def execute_action(self, action: str) -> float:
        """Executa a ação escolhida e retorna a recompensa (reward) gerada pelo ambiente."""
        reward = 0.0

        if action == "MOVE_FORWARD":
            dist = self.hardware.get_distance()
            if dist < 20:
                # Penalidade alta por tentar mover para frente com obstáculo perto
                reward = -10.0
                print("[Ação] Obstáculo próximo! Movimento impedido.")
            else:
                reward = 5.0
                print("[Ação] Avançando com segurança.")

        elif action in ["TURN_LEFT", "TURN_RIGHT"]:
            # Virar/Desviar
            angle = 60 if action == "TURN_LEFT" else 120
            self.hardware.send_command(f"SERVO:3,{angle}")  # Aponta pan da cabeça
            reward = 2.0
            print(f"[Ação] Girando/Desviando ({action}).")

        elif action == "LOOK_AROUND":
            self.head_pan = (self.head_pan + 30) % 180
            self.hardware.send_command(f"HEAD:{self.head_pan},{self.head_tilt}")
            reward = 1.0
            print(f"[Ação] Olhando em volta. Pan: {self.head_pan}")

        elif action == "GRAB_OBJECT":
            found, _, _ = self.vision.detect_target()
            dist = self.hardware.get_distance()
            if found and dist < 25:
                self.hardware.send_command("GRAB:CLOSE")
                reward = 15.0  # Recompensa alta por pegar objeto visível e perto
                print("[Ação] Objeto capturado com sucesso!")
            else:
                self.hardware.send_command("GRAB:OPEN")
                reward = -5.0  # Penalidade por tentar pegar sem objeto adequado
                print("[Ação] Falha ao tentar pegar objeto.")

        elif action == "RELEASE_OBJECT":
            self.hardware.send_command("GRAB:OPEN")
            reward = 0.0
            print("[Ação] Garra aberta / Objeto solto.")

        return reward

    def step(self):
        """Executa um ciclo do loop autônomo (Percepção -> Seleção Q -> Ação -> Aprendizado)."""
        state_dict = self.perceive_environment()
        state_key = self.rl_agent.get_state_key(state_dict)

        action = self.rl_agent.choose_action(state_key)
        reward = self.execute_action(action)

        next_state_dict = self.perceive_environment()
        next_state_key = self.rl_agent.get_state_key(next_state_dict)

        self.rl_agent.update(state_key, action, reward, next_state_key)
        self.rl_agent.save_q_table()

    def interact_with_user(self, text_input: str) -> str:
        """Processa comando de voz/texto do usuário usando Gemini API e contexto do robô."""
        state = self.perceive_environment()
        context = f"Distância do obstáculo: {state['distance']}, Alvo visível: {state['target_visible']}"
        response = self.brain.talk_and_think(text_input, robot_context=context)
        return response

    def shutdown(self):
        self.rl_agent.save_q_table()
        self.vision.release()
        self.hardware.close()
        print("[Robô] Desligamento concluído.")


if __name__ == "__main__":
    print("=== Iniciando Robô Humanoide Autônomo ===")
    robot = HumanoidRobotController()
    try:
        for i in range(5):
            print(f"\n--- Ciclo Autônomo {i+1} ---")
            robot.step()
            time.sleep(0.5)

        voice_reply = robot.interact_with_user("Olá robô, o que você está vendo?")
        print(f"\n[Resposta de Voz/Interativa]: {voice_reply}")
    finally:
        robot.shutdown()
