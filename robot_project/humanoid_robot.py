import os
import time
import json
import random
import logging
from typing import Dict, List, Tuple, Optional, Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class MockSerial:
    """
    Simulação da porta Serial USB OTG quando o hardware físico Arduino Nano não está presente.
    """
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, timeout: float = 1.0):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.is_open = True
        self._last_cmd = ""
        self._mock_distance = 50  # cm

    def write(self, data: bytes) -> int:
        cmd = data.decode("utf-8").strip()
        self._last_cmd = cmd
        logging.info(f"[MockSerial TX] {cmd}")
        return len(data)

    def readline(self) -> bytes:
        time.sleep(0.01)
        if self._last_cmd == "PING":
            resp = "PONG\n"
        elif self._last_cmd == "DIST?":
            # Flutuação simulada de distância
            d = max(5, self._mock_distance + random.randint(-5, 5))
            resp = f"DIST:{d}\n"
        elif self._last_cmd.startswith("MOVE:") or self._last_cmd.startswith("SERVO:"):
            resp = "OK\n"
        else:
            resp = "OK\n"
        self._last_cmd = ""
        logging.info(f"[MockSerial RX] {resp.strip()}")
        return resp.encode("utf-8")

    def close(self):
        self.is_open = False


class HardwareBridge:
    """
    Interface de comunicação com o Arduino Nano via Pydroid 3 (USB OTG).
    """
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, mock: bool = False):
        self.mock = mock
        self.port = port
        self.baudrate = baudrate
        self.conn = None
        self._init_connection()

    def _init_connection(self):
        if self.mock:
            logging.info("Iniciando HardwareBridge em modo SIMULAÇÃO (MockSerial)")
            self.conn = MockSerial(self.port, self.baudrate)
            return

        try:
            import serial
            self.conn = serial.Serial(self.port, self.baudrate, timeout=1.0)
            time.sleep(2.0)  # Tempo para reset do Arduino Nano
            logging.info(f"Conectado ao Arduino Nano em {self.port}")
        except Exception as e:
            logging.warning(f"Falha ao conectar na porta serial real ({e}). Alternando para modo SIMULAÇÃO.")
            self.mock = True
            self.conn = MockSerial(self.port, self.baudrate)

    def send_command(self, cmd: str) -> str:
        if not self.conn:
            return "ERR_NO_CONN"
        try:
            full_cmd = f"{cmd}\n"
            self.conn.write(full_cmd.encode("utf-8"))
            response = self.conn.readline().decode("utf-8", errors="ignore").strip()
            return response
        except Exception as e:
            logging.error(f"Erro na comunicação serial: {e}")
            return "ERR_SERIAL_EXCEPTION"

    def get_distance(self) -> float:
        resp = self.send_command("DIST?")
        if resp.startswith("DIST:"):
            try:
                return float(resp.split(":")[1])
            except ValueError:
                pass
        return 999.0

    def move(self, action: str) -> str:
        return self.send_command(f"MOVE:{action}")

    def set_servo(self, servo_id: int, angle: int) -> str:
        return self.send_command(f"SERVO:{servo_id}:{angle}")


class ComputerVisionSystem:
    """
    Sistema de visão computacional (OpenCV / Simulação) com suporte a câmeras do tablet.
    """
    def __init__(self, camera_index: int = 0, mock: bool = True):
        self.camera_index = camera_index
        self.mock = mock
        self.cap = None
        if not self.mock:
            self._init_camera()

    def _init_camera(self):
        try:
            import cv2
            self.cap = cv2.VideoCapture(self.camera_index)
            if not self.cap.isOpened():
                logging.warning(f"Não foi possível abrir a câmera {self.camera_index}. Usando modo mock de visão.")
                self.mock = True
        except Exception as e:
            logging.warning(f"OpenCV não disponível ou falha no dispositivo ({e}). Usando modo mock de visão.")
            self.mock = True

    def process_frame(self) -> Dict[str, Any]:
        """
        Lê um frame e detecta objetos, faces ou estimativa de profundidade/posição.
        """
        if self.mock or not self.cap:
            objects = ["pessoa", "objeto_interativo", "obstaculo"]
            detected = random.choice(objects)
            cx = random.randint(100, 500)
            cy = random.randint(100, 400)
            return {
                "detected_object": detected,
                "center_x": cx,
                "center_y": cy,
                "confidence": 0.95
            }

        try:
            import cv2
            ret, frame = self.cap.read()
            if not ret:
                return {"detected_object": "none", "center_x": 0, "center_y": 0, "confidence": 0.0}

            # Análise simplificada de contornos
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            _, thresh = cv2.threshold(blurred, 60, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                c = max(contours, key=cv2.contourArea)
                M = cv2.moments(c)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return {
                        "detected_object": "objeto_visivel",
                        "center_x": cx,
                        "center_y": cy,
                        "confidence": 0.88
                    }

            return {"detected_object": "none", "center_x": 0, "center_y": 0, "confidence": 0.0}
        except Exception as e:
            logging.error(f"Erro no processamento OpenCV: {e}")
            return {"detected_object": "error", "center_x": 0, "center_y": 0, "confidence": 0.0}


class VoiceAndAIModule:
    """
    Módulo de Voz Interativa e Raciocínio via API Google Gemini.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.has_gemini = bool(self.api_key)

    def speak(self, text: str):
        """
        Síntese de voz / Output textual na tela do tablet.
        """
        print(f"\n🤖 [ROBÔ FALA]: \"{text}\"\n")

    def listen(self, prompt_text: str = "") -> str:
        """
        Entrada interativa de áudio/texto.
        """
        if prompt_text:
            print(prompt_text)
        try:
            user_input = input("👤 [VOCÊ]: ")
            return user_input
        except EOFError:
            return ""

    def query_gemini(self, prompt: str, context: str = "") -> str:
        """
        Processa raciocínio complexo via API Gemini ou fallback local.
        """
        if not self.has_gemini:
            return f"Processado com IA local: 'Entendi a solicitação ({prompt[:20]}...) e estou atuando.'"

        try:
            # Padrão genérico REST/SDK Gemini
            import urllib.request
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.api_key}"
            data = {
                "contents": [{"parts": [{"text": f"Contexto do Robô: {context}\nUsuário: {prompt}"}]}]
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=5) as response:
                res_body = json.loads(response.read().decode("utf-8"))
                text = res_body['candidates'][0]['content']['parts'][0]['text']
                return text
        except Exception as e:
            logging.warning(f"Consulta Gemini falhou ({e}). Usando modo offline.")
            return "Estou operando em modo offline no momento. O que gostaria de fazer?"


class QLearningAgent:
    """
    Aprendizado por Reforço com Persistência em JSON.
    Permite ao robô aprender ações otimizadas ao longo do tempo (ex: desviar, olhar, pegar).
    """
    def __init__(self, actions: List[str], q_table_file: str = "q_table.json",
                 alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2):
        self.actions = actions
        self.q_table_file = q_table_file
        self.alpha = alpha     # Taxa de aprendizado
        self.gamma = gamma     # Fator de desconto
        self.epsilon = epsilon # Taxa de exploração
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def _get_state_key(self, distance_state: str, vision_state: str) -> str:
        return f"{distance_state}_{vision_state}"

    def get_q_value(self, state: str, action: str) -> float:
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}
        return self.q_table[state].get(action, 0.0)

    def choose_action(self, state: str) -> str:
        if state not in self.q_table:
            self.q_table[state] = {a: 0.0 for a in self.actions}

        if random.random() < self.epsilon:
            return random.choice(self.actions)
        else:
            q_vals = self.q_table[state]
            max_val = max(q_vals.values())
            best_actions = [a for a, q in q_vals.items() if q == max_val]
            return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0.0 for a in self.actions}

        current_q = self.get_q_value(state, action)
        max_next_q = max(self.q_table[next_state].values())
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q
        self.save_q_table()

    def save_q_table(self):
        try:
            with open(self.q_table_file, "w") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            logging.error(f"Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, "r") as f:
                    self.q_table = json.load(f)
                logging.info(f"Q-Table carregada de {self.q_table_file} ({len(self.q_table)} estados)")
            except Exception as e:
                logging.error(f"Erro ao carregar Q-table ({e}). Criando nova tabela.")
                self.q_table = {}
        else:
            self.q_table = {}


class HumanoidRobotController:
    """
    Controladora Geral do Robô Humanoide Autônomo.
    """
    ACTIONS = ["FORWARD", "BACKWARD", "LEFT", "RIGHT", "GRAB", "RELEASE", "LOOK_LEFT", "LOOK_RIGHT", "REST"]

    def __init__(self, serial_port: str = "/dev/ttyUSB0", mock_hardware: bool = True, mock_vision: Optional[bool] = None, gemini_key: Optional[str] = None):
        self.bridge = HardwareBridge(port=serial_port, mock=mock_hardware)
        use_mock_vision = mock_vision if mock_vision is not None else mock_hardware
        self.vision = ComputerVisionSystem(mock=use_mock_vision)
        self.ai_voice = VoiceAndAIModule(api_key=gemini_key)
        self.agent = QLearningAgent(actions=self.ACTIONS, q_table_file="q_table.json")
        self.running = False

    def get_discretized_state(self, distance: float, vision_data: Dict[str, Any]) -> str:
        if distance < 15:
            dist_str = "MUITO_PERTO"
        elif distance < 40:
            dist_str = "PERTO"
        else:
            dist_str = "LIVRE"

        obj_str = vision_data.get("detected_object", "none")
        return f"DIST_{dist_str}_OBJ_{obj_str}"

    def calculate_reward(self, action: str, distance: float, next_distance: float, vision_data: Dict[str, Any]) -> float:
        reward = 0.0
        # Penaliza colisão ou ficar extremamente perto
        if next_distance < 15:
            reward -= 10.0
        elif next_distance > distance and action in ["BACKWARD", "LEFT", "RIGHT"]:
            reward += 5.0 # Sucesso ao se afastar de perigo

        # Recompensa interagir se houver objeto perto
        if vision_data.get("detected_object") == "objeto_interativo" and action == "GRAB":
            reward += 15.0

        if action == "FORWARD" and next_distance >= 20:
            reward += 2.0

        return reward

    def autonomous_step(self) -> Tuple[str, float]:
        # 1. Leitura de sensores e visão
        dist = self.bridge.get_distance()
        vision_info = self.vision.process_frame()
        state = self.get_discretized_state(dist, vision_info)

        # 2. Decisão via Q-Learning
        action = self.agent.choose_action(state)

        # 3. Execução no Arduino
        self.bridge.move(action)
        time.sleep(0.1)

        # 4. Leitura pós-ação para recompensa e aprendizado
        next_dist = self.bridge.get_distance()
        next_vision_info = self.vision.process_frame()
        next_state = self.get_discretized_state(next_dist, next_vision_info)

        reward = self.calculate_reward(action, dist, next_dist, next_vision_info)
        self.agent.learn(state, action, reward, next_state)

        return action, reward

    def interactive_loop(self):
        self.ai_voice.speak("Olá! Sou seu robô humanoide autônomo. Sistema inicializado e pronto.")
        self.running = True

        while self.running:
            print("\n================ MENU PONTUAL ===============")
            print("1. Modo Autônomo com Aprendizado por Reforço")
            print("2. Conversar / Comando de Voz (Gemini AI)")
            print("3. Testar Sensores e Movimentos Manuais")
            print("4. Sair")
            print("=============================================")

            choice = self.ai_voice.listen("Escolha uma opção (1-4): ")

            if choice == "1":
                self.ai_voice.speak("Iniciando ciclo autônomo por 5 passos...")
                for i in range(5):
                    act, r = self.autonomous_step()
                    print(f"Passo {i+1}: Ação='{act}', Recompensa={r:.2f}")
                    time.sleep(0.5)
            elif choice == "2":
                prompt = self.ai_voice.listen("Diga algo para o robô: ")
                if prompt:
                    dist = self.bridge.get_distance()
                    ctx = f"Distância ultrassônica atual: {dist} cm."
                    resp = self.ai_voice.query_gemini(prompt, context=ctx)
                    self.ai_voice.speak(resp)
            elif choice == "3":
                dist = self.bridge.get_distance()
                vis = self.vision.process_frame()
                print(f"\n[SENSORES] Distância: {dist}cm | Visão: {vis}")
                cmd = input("Digite um comando (FORWARD, BACKWARD, LEFT, RIGHT, GRAB, RELEASE, LOOK_LEFT, LOOK_RIGHT, REST): ").strip().upper()
                if cmd in self.ACTIONS:
                    self.bridge.move(cmd)
                else:
                    print("Comando inválido!")
            elif choice == "4":
                self.ai_voice.speak("Encerrando operações do robô humanoide. Até logo!")
                self.running = False
            else:
                print("Opção inválida!")


if __name__ == "__main__":
    robot = HumanoidRobotController(mock_hardware=True)
    robot.interactive_loop()
