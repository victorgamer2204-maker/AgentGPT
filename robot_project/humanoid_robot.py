"""
Módulo do Robô Humanoide Autônomo para Pydroid 3 / Android / PC.
Contém:
 - SerialBridge: Comunicação USB OTG Serial com Arduino Nano
 - VisionSystem: Visão Computacional (OpenCV)
 - ReinforcementLearningAgent: Aprendizado por Reforço Q-Learning com Persistência em JSON
 - GeminiBrain: Inteligência Conversacional e Decisões Multimodais com Google Gemini API
 - HumanoidRobotController: Orquestrador Principal
"""

import json
import time
import os
import random
import numpy as np

# Tentar importar pyserial e opencv, tratando falhas para execução em ambientes simplificados
try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
except ImportError:
    cv2 = None

# Tentar importar google.generativeai para Gemini API
try:
    import google.generativeai as genai
except ImportError:
    genai = None


class SerialBridge:
    """
    Ponte de Comunicação Serial entre o Tablet Android (Pydroid 3) / PC e o Arduino Nano.
    Caso a porta serial não esteja disponível ou ocorra falha, entra em modo simulação.
    """
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, timeout=1.0, simulation_mode=False):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.simulation_mode = simulation_mode
        self.ser = None
        self.last_distance = 100.0  # valor simulado inicial em cm

        if not self.simulation_mode and serial is not None:
            try:
                self.ser = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
                time.sleep(2)  # Aguarda reinicialização do Arduino Nano
            except Exception as e:
                print(f"[SerialBridge] Não foi possível abrir a porta serial '{port}': {e}. Ativando MODO SIMULAÇÃO.")
                self.simulation_mode = True
        else:
            self.simulation_mode = True

    def send_command(self, command: str) -> str:
        """
        Envia uma string de comando para o Arduino Nano (ex: 'LOOK:90,90', 'GRAB:45')
        e retorna a resposta da Serial se disponível.
        """
        command = command.strip()
        if not command:
            return ""

        if self.simulation_mode:
            print(f"[SIMULADOR SERIAL -> Arduino]: {command}")
            if command.startswith("PING"):
                return json.dumps({"ack": "PING", "dist": self.last_distance})
            elif command.startswith("LOOK"):
                return json.dumps({"ack": "LOOK", "status": "OK"})
            elif command.startswith("GRAB"):
                return json.dumps({"ack": "GRAB", "status": "OK"})
            elif command.startswith("ARMS"):
                return json.dumps({"ack": "ARMS", "status": "OK"})
            elif command.startswith("MOVE"):
                return json.dumps({"ack": "MOVE", "status": "OK"})
            return json.dumps({"ack": "SIMULATED", "cmd": command})

        try:
            full_cmd = command + "\n"
            self.ser.write(full_cmd.encode('utf-8'))
            response = self.ser.readline().decode('utf-8', errors='ignore').strip()
            return response
        except Exception as e:
            print(f"[SerialBridge] Erro ao transmitir comando: {e}")
            return json.dumps({"error": str(e)})

    def read_telemetry(self) -> dict:
        """
        Lê dados de telemetria enviados pelo Arduino Nano.
        """
        if self.simulation_mode:
            # Flutuação simulada no sensor ultrassônico
            self.last_distance = max(5.0, min(300.0, self.last_distance + random.uniform(-5.0, 5.0)))
            return {"telemetry": "DISTANCE", "cm": round(self.last_distance, 1)}

        try:
            if self.ser and self.ser.in_waiting > 0:
                line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                if line.startswith("{") and line.endswith("}"):
                    return json.loads(line)
                return {"raw": line}
        except Exception as e:
            print(f"[SerialBridge] Erro ao ler telemetria: {e}")

        return {"telemetry": "DISTANCE", "cm": self.last_distance}

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()


class VisionSystem:
    """
    Sistema de Visão Computacional com OpenCV para câmeras do Tablet Android / Webcams.
    Fornece detecção de objetos/cores, rastreamento de posição para ajuste do olhar e pega.
    """
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None
        self.is_connected = False

        if cv2 is not None:
            try:
                self.cap = cv2.VideoCapture(self.camera_index)
                if self.cap.isOpened():
                    self.is_connected = True
            except Exception as e:
                print(f"[VisionSystem] Erro ao abrir câmera {camera_index}: {e}")
                self.is_connected = False

    def capture_frame(self):
        """
        Captura um quadro da câmera ativa. Retorna imagem NumPy ou None.
        """
        if self.is_connected and self.cap is not None:
            ret, frame = self.cap.read()
            if ret:
                return frame
        # Se a câmera física não estiver disponível, gera um quadro sintético para testes/simulação
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Adiciona um círculo verde simulando um objeto a ser reconhecido
        cv2.circle(frame, (320 + random.randint(-10, 10), 240 + random.randint(-10, 10)), 40, (0, 255, 0), -1)
        return frame

    def detect_target_object(self, frame=None, target_color_hsv_lower=(35, 50, 50), target_color_hsv_upper=(85, 255, 255)):
        """
        Detecta objetos pela faixa de cor HSV (padrão: objeto verde).
        Retorna dicionário contendo 'found' (bool), 'center_x', 'center_y', 'area', 'error_x', 'error_y'.
        """
        if frame is None:
            frame = self.capture_frame()

        if frame is None or cv2 is None:
            return {"found": False, "center_x": 0, "center_y": 0, "area": 0, "error_x": 0, "error_y": 0}

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array(target_color_hsv_lower), np.array(target_color_hsv_upper))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        frame_h, frame_w = frame.shape[:2]
        frame_center_x = frame_w // 2
        frame_center_y = frame_h // 2

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)

            if area > 300:  # Limiar mínimo de área para evitar ruídos
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    # Erro em relação ao centro da imagem (normalizado entre -1.0 e 1.0)
                    error_x = (cx - frame_center_x) / float(frame_center_x)
                    error_y = (cy - frame_center_y) / float(frame_center_y)

                    return {
                        "found": True,
                        "center_x": cx,
                        "center_y": cy,
                        "area": float(area),
                        "error_x": float(error_x),
                        "error_y": float(error_y)
                    }

        return {"found": False, "center_x": 0, "center_y": 0, "area": 0.0, "error_x": 0.0, "error_y": 0.0}

    def release(self):
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()


class ReinforcementLearningAgent:
    """
    Agente de Aprendizado por Reforço Q-Learning com Memória Persistente.
    Aprende a desviar de obstáculos, focar o olhar e pegar objetos com base em recompensas/punições.
    A Q-table é salva em JSON para reter a experiência do robô ao longo das execuções.
    """
    ACTIONS = [
        "MOVE_FORWARD",
        "MOVE_BACKWARD",
        "TURN_LEFT",
        "TURN_RIGHT",
        "GRAB_OBJECT",
        "LOOK_CENTER"
    ]

    def __init__(self, storage_path="q_table.json", alpha=0.1, gamma=0.9, epsilon=0.2):
        self.storage_path = storage_path
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto para recompensas futuras
        self.epsilon = epsilon  # Taxa de exploração epsilon-greedy
        self.q_table = {}
        self.load_q_table()

    def _discretize_state(self, distance_cm: float, object_found: bool, object_error_x: float) -> str:
        """
        Discretiza o estado contínuo em chave de texto de alta relevância:
        - dist: 'CRITICAL' (<15cm), 'CLOSE' (15-40cm), 'MEDIUM' (40-100cm), 'FAR' (>100cm)
        - obj: 'NO_OBJ', 'OBJ_LEFT', 'OBJ_CENTER', 'OBJ_RIGHT'
        """
        if distance_cm < 15.0:
            dist_cat = "CRITICAL"
        elif distance_cm < 40.0:
            dist_cat = "CLOSE"
        elif distance_cm < 100.0:
            dist_cat = "MEDIUM"
        else:
            dist_cat = "FAR"

        if not object_found:
            obj_cat = "NO_OBJ"
        elif object_error_x < -0.25:
            obj_cat = "OBJ_LEFT"
        elif object_error_x > 0.25:
            obj_cat = "OBJ_RIGHT"
        else:
            obj_cat = "OBJ_CENTER"

        return f"STATE:{dist_cat}_{obj_cat}"

    def get_q_values(self, state_key: str) -> dict:
        """
        Retorna os valores Q para todas as ações dado o estado atual.
        """
        if state_key not in self.q_table:
            self.q_table[state_key] = {act: 0.0 for act in self.ACTIONS}
        return self.q_table[state_key]

    def select_action(self, distance_cm: float, object_found: bool, object_error_x: float) -> str:
        """
        Aplica política Epsilon-Greedy para escolha da melhor ação ou exploração.
        """
        state_key = self._discretize_state(distance_cm, object_found, object_error_x)
        q_vals = self.get_q_values(state_key)

        if random.random() < self.epsilon:
            return random.choice(self.ACTIONS)
        else:
            # Seleciona a ação com maior valor Q
            max_val = max(q_vals.values())
            best_actions = [act for act, val in q_vals.items() if val == max_val]
            return random.choice(best_actions)

    def learn(self, state: tuple, action: str, reward: float, next_state: tuple):
        """
        Atualização clássica da Equação de Bellman para Q-Learning:
        Q(s,a) <- Q(s,a) + alpha * [ reward + gamma * max_a' Q(s',a') - Q(s,a) ]
        """
        s_key = self._discretize_state(*state)
        next_s_key = self._discretize_state(*next_state)

        q_s = self.get_q_values(s_key)
        q_next_s = self.get_q_values(next_s_key)

        max_next_q = max(q_next_s.values())
        current_q = q_s.get(action, 0.0)

        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[s_key][action] = round(new_q, 4)
        self.save_q_table()

    def save_q_table(self):
        """
        Salva a Q-table aprendida em arquivo JSON para persistência de longa duração.
        """
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[ReinforcementLearningAgent] Falha ao salvar memória persistente: {e}")

    def load_q_table(self):
        """
        Carrega a memória de aprendizados prévios do arquivo JSON.
        """
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[ReinforcementLearningAgent] Q-Table carregada com sucesso de '{self.storage_path}'.")
            except Exception as e:
                print(f"[ReinforcementLearningAgent] Erro ao carregar '{self.storage_path}': {e}")
                self.q_table = {}
        else:
            self.q_table = {}


class GeminiBrain:
    """
    Cérebro de Inteligência Artificial usando a API Google Gemini para conversação,
    interpretação de comandos de voz do usuário e tomadas de decisão de alto nível.
    """
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = None
        if genai is not None and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                print("[GeminiBrain] API Gemini configurada com sucesso!")
            except Exception as e:
                print(f"[GeminiBrain] Erro ao inicializar Gemini API: {e}")

    def process_user_input(self, text_prompt: str, context_info: dict = None) -> str:
        """
        Processa a fala/entrada do usuário e gera uma resposta amigável e ação pretendida.
        """
        if self.model:
            try:
                system_prompt = (
                    "Você é a mente de um robô humanoide autônomo. "
                    "Responda de forma concisa em português. "
                    f"Contexto do robô: {json.dumps(context_info or {})}. "
                    f"Usuário disse: '{text_prompt}'"
                )
                response = self.model.generate_content(system_prompt)
                return response.text
            except Exception as e:
                return f"Entendi sua instrução! (Modo Off-line Gemini: {e})"

        # Resposta simulada para quando a chave da API Gemini não estiver configurada
        return f"Olá! Recebi seu comando: '{text_prompt}'. Meus motores e visão estão prontos!"


class HumanoidRobotController:
    """
    Controlador Principal do Robô Humanoide Autônomo.
    Integra Comunicação Serial com Arduino, Visão Computacional, Aprendizado por Reforço e Gemini AI.
    """
    def __init__(self, serial_port="/dev/ttyUSB0", camera_index=0, gemini_api_key=None, q_table_file="q_table.json"):
        print("[HumanoidRobotController] Inicializando subsistemas do robô...")
        self.serial = SerialBridge(port=serial_port)
        self.vision = VisionSystem(camera_index=camera_index)
        self.rl_agent = ReinforcementLearningAgent(storage_path=q_table_file)
        self.brain = GeminiBrain(api_key=gemini_api_key)

        self.head_pan = 90
        self.head_tilt = 90
        self.gripper_pos = 0

    def step(self):
        """
        Executa um ciclo principal do robô:
        1. Lê telemetria do ultrassom no Arduino Nano
        2. Processa visão da câmera
        3. Escolhe ação via Agente de Aprendizado por Reforço (Q-Learning)
        4. Calcula recompensa e atualiza a memória persistente
        5. Envia comandos para os servomotores do Arduino
        """
        # 1. Telemetria
        telemetry = self.serial.read_telemetry()
        dist_cm = telemetry.get("cm", 100.0)

        # 2. Visão
        frame = self.vision.capture_frame()
        vision_info = self.vision.detect_target_object(frame)

        # 3. RL - Seleciona ação com base no estado atual
        state = (dist_cm, vision_info["found"], vision_info["error_x"])
        action = self.rl_agent.select_action(*state)

        # 4. Executa ação e calcula recompensa
        reward = 0.0
        if action == "MOVE_FORWARD":
            if dist_cm < 20.0:
                reward = -10.0  # Punição severa por colisão/obstáculo próximo!
                self.serial.send_command("MOVE:STOP")
            else:
                reward = 2.0
                self.serial.send_command("MOVE:FORWARD")

        elif action == "TURN_LEFT":
            self.head_pan = min(180, self.head_pan + 15)
            self.serial.send_command(f"LOOK:{self.head_pan},{self.head_tilt}")
            reward = 0.5

        elif action == "TURN_RIGHT":
            self.head_pan = max(0, self.head_pan - 15)
            self.serial.send_command(f"LOOK:{self.head_pan},{self.head_tilt}")
            reward = 0.5

        elif action == "MOVE_BACKWARD":
            if dist_cm < 20.0:
                reward = 5.0  # Recompensa por desviar de obstáculo próximo
            else:
                reward = -0.5
            self.serial.send_command("MOVE:BACKWARD")

        elif action == "GRAB_OBJECT":
            if vision_info["found"] and dist_cm < 30.0:
                reward = 20.0  # Alta recompensa por pegar o objeto corretamente!
                self.gripper_pos = 90
                self.serial.send_command(f"GRAB:{self.gripper_pos}")
            else:
                reward = -3.0  # Punição por tentar pegar no ar
                self.serial.send_command("GRAB:0")

        elif action == "LOOK_CENTER":
            self.head_pan = 90
            self.head_tilt = 90
            self.serial.send_command("LOOK:90,90")
            reward = 0.1

        # 5. Obtém novo estado após ação
        new_telemetry = self.serial.read_telemetry()
        new_dist_cm = new_telemetry.get("cm", dist_cm)
        new_frame = self.vision.capture_frame()
        new_vision_info = self.vision.detect_target_object(new_frame)
        next_state = (new_dist_cm, new_vision_info["found"], new_vision_info["error_x"])

        # 6. Atualiza Q-table e persiste na memória
        self.rl_agent.learn(state, action, reward, next_state)

        return {
            "distance_cm": dist_cm,
            "vision": vision_info,
            "action_taken": action,
            "reward": reward
        }

    def interact_speech(self, user_text: str) -> str:
        """
        Processa voz do usuário via Gemini API e executa ações de alto nível.
        """
        telemetry = self.serial.read_telemetry()
        ctx = {"distance_cm": telemetry.get("cm", 100.0), "head_pan": self.head_pan}
        response = self.brain.process_user_input(user_text, context_info=ctx)

        # Reage a comandos de voz básicos
        user_text_lower = user_text.lower()
        if "olhe" in user_text_lower or "olha" in user_text_lower:
            if "esquerda" in user_text_lower:
                self.serial.send_command("LOOK:135,90")
            elif "direita" in user_text_lower:
                self.serial.send_command("LOOK:45,90")
            else:
                self.serial.send_command("LOOK:90,90")
        elif "pega" in user_text_lower or "pegue" in user_text_lower:
            self.serial.send_command("GRAB:90")
        elif "solta" in user_text_lower or "abra" in user_text_lower:
            self.serial.send_command("GRAB:0")

        return response

    def shutdown(self):
        """
        Encerra graciosamente o controlador e fecha conexões.
        """
        self.serial.close()
        self.vision.release()
        print("[HumanoidRobotController] Robô desligado com segurança.")


if __name__ == "__main__":
    robot = HumanoidRobotController()
    print("Iniciando Robô Humanoide. Pressione Ctrl+C para encerrar.")
    try:
        for i in range(5):
            res = robot.step()
            print(f"Passo {i+1}: {res}")
            time.sleep(0.5)

        voice_res = robot.interact_speech("Olá robô, olhe para a esquerda e pegue o objeto!")
        print(f"Resposta Gemini/Voz: {voice_res}")
    finally:
        robot.shutdown()
