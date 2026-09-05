"""
Controlador Principal para Robô Humanoide Autônomo
Suporta:
- Comunicação Serial com Arduino Nano via USB OTG
- Aprendizado por Reforço (Q-Learning) com memória persistente JSON
- Visão Computacional (OpenCV) para detecção e rastreamento
- Integração de Voz e Decisão com API Google Gemini
- Interface de Tela / Rosto Interativo para Tablet Android (Pydroid 3)
"""

import os
import json
import time
import random
import logging
from typing import Dict, Any, List, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class SerialController:
    """
    Gerencia a comunicação serial USB OTG com o Arduino Nano.
    Caso a porta serial não esteja disponível, opera em modo Simulação/Mock.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 9600, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock
        self.serial_conn = None
        self.last_distance = 100.0  # valor padrão em cm

        if not self.mock:
            try:
                import serial
                self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=0.1)
                logging.info(f"Conectado ao Arduino na porta {self.port}")
            except Exception as e:
                logging.warning(f"Não foi possível abrir porta serial {self.port}: {e}. Ativando modo simulação.")
                self.mock = True

    def send_command(self, cmd: str) -> bool:
        """Envia um comando formatado para o Arduino."""
        cmd_str = f"{cmd.strip()}\n"
        if self.mock or not self.serial_conn:
            logging.debug(f"[MOCK SERIAL SEND]: {cmd.strip()}")
            return True
        try:
            self.serial_conn.write(cmd_str.encode('utf-8'))
            return True
        except Exception as e:
            logging.error(f"Erro ao enviar comando serial: {e}")
            return False

    def read_telemetry(self) -> Optional[str]:
        """Lê mensagens da serial (ex: DIST:45)."""
        if self.mock or not self.serial_conn:
            # Em modo mock, simula flutuação de distância
            return f"DIST:{int(self.last_distance)}"

        try:
            if self.serial_conn.in_waiting > 0:
                line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                if line.startswith("DIST:"):
                    try:
                        self.last_distance = float(line.split(":")[1])
                    except ValueError:
                        pass
                return line
        except Exception as e:
            logging.error(f"Erro ao ler serial: {e}")
        return None

    def move(self, direction: str) -> bool:
        """FORWARD, BACKWARD, LEFT, RIGHT, STOP"""
        return self.send_command(f"MOVE:{direction}")

    def set_servo(self, servo_id: int, angle: int) -> bool:
        return self.send_command(f"SERVO:{servo_id}:{angle}")

    def set_head(self, pan: int, tilt: int) -> bool:
        return self.send_command(f"HEAD:{pan}:{tilt}")

    def grab(self, state: str) -> bool:
        """OPEN ou CLOSE"""
        return self.send_command(f"GRAB:{state}")

    def close(self):
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) para navegação e desvio.
    Salva e carrega estados na tabela Q persistente em formato JSON.
    """

    def __init__(self, actions: List[str], alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2, filepath: str = "q_table.json"):
        self.actions = actions
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.filepath = filepath
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def _get_q_vector(self, state: str) -> Dict[str, float]:
        if state not in self.q_table:
            self.q_table[state] = {action: 0.0 for action in self.actions}
        return self.q_table[state]

    def choose_action(self, state: str) -> str:
        """Ação epsilon-greedy com base no estado atual."""
        q_vec = self._get_q_vector(state)
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        # Escolhe a ação com maior Q-valor
        max_val = max(q_vec.values())
        best_actions = [a for a, q in q_vec.items() if q == max_val]
        return random.choice(best_actions)

    def learn(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a Q-table usando a regra de Bellman."""
        q_vec = self._get_q_vector(state)
        next_q_vec = self._get_q_vector(next_state)

        current_q = q_vec[action]
        max_next_q = max(next_q_vec.values()) if next_q_vec else 0.0

        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        q_vec[action] = new_q
        self.save_q_table()

    def save_q_table(self):
        """Persiste a tabela Q em JSON."""
        try:
            with open(self.filepath, "w") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            logging.error(f"Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        """Carrega a tabela Q do arquivo JSON se existir."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r") as f:
                    self.q_table = json.load(f)
                logging.info(f"Tabela Q carregada com sucesso ({len(self.q_table)} estados).")
            except Exception as e:
                logging.error(f"Erro ao carregar Q-table: {e}")
                self.q_table = {}


class ComputerVisionSystem:
    """
    Módulo de Visão Computacional.
    Usa OpenCV se disponível para processar frames de câmera (ex: detectar objetos, distância visual, cores/faces).
    """

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cv2_available = False
        self.cap = None

        try:
            import cv2
            self.cv2 = cv2
            self.cv2_available = True
        except ImportError:
            logging.warning("OpenCV (cv2) não instalado. Modo de visão simulado ativo.")

    def start_camera(self) -> bool:
        if self.cv2_available:
            try:
                self.cap = self.cv2.VideoCapture(self.camera_index)
                return self.cap.isOpened()
            except Exception as e:
                logging.error(f"Erro ao abrir câmera: {e}")
        return False

    def process_frame(self) -> Dict[str, Any]:
        """
        Processa o frame atual da câmera para extrair características.
        Retorna dicionário com informações como 'object_detected', 'center_x', 'target_color'.
        """
        result = {
            "object_detected": False,
            "center_x": 0.5,
            "object_size": 0,
            "simulated": not (self.cv2_available and self.cap and self.cap.isOpened())
        }

        if not result["simulated"]:
            ret, frame = self.cap.read()
            if ret and frame is not None:
                # Exemplo simples de detecção baseada em limiar de contorno
                gray = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2GRAY)
                blur = self.cv2.GaussianBlur(gray, (5, 5), 0)
                _, thresh = self.cv2.threshold(blur, 60, 255, self.cv2.THRESH_BINARY_INV)
                contours, _ = self.cv2.findContours(thresh, self.cv2.RETR_EXTERNAL, self.cv2.CHAIN_APPROX_SIMPLE)

                if contours:
                    largest = max(contours, key=self.cv2.contourArea)
                    area = self.cv2.contourArea(largest)
                    if area > 500:
                        M = self.cv2.moments(largest)
                        if M["m00"] != 0:
                            cx = int(M["m10"] / M["m00"])
                            h, w, _ = frame.shape
                            result["object_detected"] = True
                            result["center_x"] = cx / float(w)
                            result["object_size"] = area
        return result

    def release(self):
        if self.cap:
            self.cap.release()


class GeminiVoiceAssistant:
    """
    Módulo de Inteligência e Voz integrado à API Google Gemini.
    Suporta raciocínio de alto nível, conversação interativa e tomadas de decisão complexas.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.gemini_available = False

        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-pro")
                self.gemini_available = True
                logging.info("API Gemini configurada com sucesso.")
            except Exception as e:
                logging.warning(f"Erro ao inicializar Google Gemini API: {e}")

    def generate_response(self, prompt: str) -> str:
        """Gera resposta conversacional ou comando de decisão usando Gemini."""
        if not self.gemini_available:
            # Resposta simulada fallback
            return f"[Robô Simulado]: Recebi sua instrução: '{prompt}'. Estou pronto para agir!"

        try:
            system_prompt = (
                "Você é a mente de um robô humanoide autônomo. "
                "Responda em português de forma concisa, amigável e direta para voz.\n"
                f"Usuário: {prompt}"
            )
            response = self.model.generate_content(system_prompt)
            return response.text.strip()
        except Exception as e:
            logging.error(f"Erro na consulta à API Gemini: {e}")
            return "Desculpe, tive uma falha ao conectar ao meu cérebro nas nuvens."


class TabletInterface:
    """
    Interface Rosto/Display do Tablet Android para exibição de expressões e painel manual.
    """

    def __init__(self):
        self.expression = "NEUTRAL"
        self.status_message = "Robô Iniciado"

    def set_expression(self, expression: str, status: str = ""):
        self.expression = expression
        if status:
            self.status_message = status
        logging.info(f"[TABLET DISPLAY] Rosto: {self.expression} | Msg: {self.status_message}")

    def render_ascii_face(self) -> str:
        """Retorna uma representação gráfica simplificada em ASCII do rosto no tablet."""
        faces = {
            "HAPPY": " (^ - ^) ",
            "NEUTRAL": " (o _ o) ",
            "SAD": " (T _ T) ",
            "ALERT": " (! _ !) ",
            "TALKING": " (o o )~ ",
        }
        face_art = faces.get(self.expression, faces["NEUTRAL"])
        return f"====================\n  {face_art}\n  Status: {self.status_message}\n===================="


class HumanoidRobotController:
    """
    Classe principal unificada que orquestra Visão, Serial, Aprendizado por Reforço (RL),
    Voz/Gemini e Interface de Tablet.
    """

    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_key: str = "", mock_hardware: bool = False):
        self.serial = SerialController(port=serial_port, mock=mock_hardware)

        # Ações de navegação do agente RL
        actions = ["FORWARD", "LEFT", "RIGHT", "BACKWARD", "STOP"]
        self.rl_agent = QLearningAgent(actions=actions, filepath="q_table.json")

        self.vision = ComputerVisionSystem()
        self.voice = GeminiVoiceAssistant(api_key=gemini_key)
        self.display = TabletInterface()

        self.running = False

    def discretize_state(self, distance_cm: float, vision_data: Dict[str, Any]) -> str:
        """
        Mapeia métricas contínuas em um estado discreto simples para a Q-Table.
        Ex: 'DIST_CLOSE_OBJ_LEFT', 'DIST_SAFE_NO_OBJ'
        """
        if distance_cm < 20:
            dist_str = "CLOSE"
        elif distance_cm < 50:
            dist_str = "MEDIUM"
        else:
            dist_str = "SAFE"

        obj_str = "NO_OBJ"
        if vision_data.get("object_detected"):
            cx = vision_data.get("center_x", 0.5)
            if cx < 0.4:
                obj_str = "OBJ_LEFT"
            elif cx > 0.6:
                obj_str = "OBJ_RIGHT"
            else:
                obj_str = "OBJ_CENTER"

        return f"{dist_str}_{obj_str}"

    def calculate_reward(self, state: str, action: str, distance_cm: float) -> float:
        """
        Métrica de recompensa para o aprendizado por reforço:
        - Colisão (distância muito pequena): grande penalidade
        - Avançar com segurança: recompensa positiva
        - Mover em direção de objeto para pega: recompensa positiva
        """
        if distance_cm < 15:
            return -100.0  # Penalidade de colisão/obstáculo muito próximo

        reward = 0.0
        if action == "FORWARD" and "SAFE" in state:
            reward += 10.0
        elif action in ["LEFT", "RIGHT"] and "CLOSE" in state:
            reward += 15.0  # Recompensa por se afastar de obstáculos
        elif action == "STOP" and "CLOSE" in state:
            reward += 5.0

        return reward

    def step(self) -> Dict[str, Any]:
        """
        Executa um ciclo completo de percepção -> raciocínio/RL -> ação -> aprendizado.
        """
        # 1. Percepção
        self.serial.read_telemetry()
        current_dist = self.serial.last_distance
        vision_data = self.vision.process_frame()

        state = self.discretize_state(current_dist, vision_data)

        # 2. Tomada de decisão RL
        action = self.rl_agent.choose_action(state)

        # 3. Execução no Hardware
        self.serial.move(action)

        # Atualização do display de acordo com o estado
        if current_dist < 20:
            self.display.set_expression("ALERT", f"Obstáculo a {current_dist:.1f}cm!")
        else:
            self.display.set_expression("HAPPY", f"Navegando: {action}")

        # 4. Feedback e Aprendizado
        # Simula/Lê novo estado
        new_dist = self.serial.last_distance
        next_state = self.discretize_state(new_dist, vision_data)
        reward = self.calculate_reward(state, action, new_dist)

        self.rl_agent.learn(state, action, reward, next_state)

        return {
            "state": state,
            "action": action,
            "reward": reward,
            "distance": current_dist,
            "vision": vision_data
        }

    def interact_with_user(self, user_text: str) -> str:
        """
        Processa voz/texto do usuário com Gemini e executa ações de alto nível (ex: pegar objeto, olhar).
        """
        self.display.set_expression("TALKING", "Pensando...")
        response = self.voice.generate_response(user_text)

        # Interpretação de intenções básicas no texto
        lower_input = user_text.lower()
        if "pega" in lower_input or "pegue" in lower_input or "grab" in lower_input:
            self.serial.grab("CLOSE")
            self.display.set_expression("HAPPY", "Ação: Pegar Objeto")
        elif "solta" in lower_input or "abra" in lower_input:
            self.serial.grab("OPEN")
            self.display.set_expression("NEUTRAL", "Ação: Soltar Objeto")
        elif "olhe" in lower_input or "olha" in lower_input:
            self.serial.set_head(90, 120)
            self.display.set_expression("HAPPY", "Ação: Olhando em volta")

        return response


if __name__ == "__main__":
    print("Iniciando Robô Humanoide Autônomo...")
    robot = HumanoidRobotController(mock_hardware=True)
    robot.display.set_expression("NEUTRAL", "Pronto para operação")
    print(robot.display.render_ascii_face())

    # Teste curto de simulação do loop
    for i in range(3):
        res = robot.step()
        print(f"Passo {i+1}: Estado={res['state']} | Ação={res['action']} | Recompensa={res['reward']}")
        time.sleep(0.5)

    ans = robot.interact_with_user("Olá robô, olhe para mim e pegue o objeto")
    print(f"Resposta Gemini/Voz: {ans}")
