"""
Controlador de Robô Humanoide Autônomo com Aprendizado por Reforço e Google Gemini.
Desenvolvido para execução em Pydroid 3 (Android Tablet) conectado via USB OTG ao Arduino Nano.

Funcionalidades:
- Comunicação Serial com Arduino Nano (Servomotores e Sensor Ultrassônico HC-SR04).
- Visão Computacional com suporte a duas câmeras (OpenCV).
- Aprendizado por Reforço (Q-Learning) com persistência em JSON (q_table.json).
- Assistente de Voz / Raciocínio com API Google Gemini.
- Controle autônomo e manual interativo.
"""

import os
import sys
import time
import json
import random
import threading
from typing import Dict, Tuple, Any, Optional, List

# Dependência do NumPy para cálculos numéricos do Q-Learning
import numpy as np

# Importações condicionais com fallbacks para execução flexível
try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
except ImportError:
    cv2 = None

try:
    import google.generativeai as genai
except ImportError:
    genai = None


class ArduinoBridge:
    """
    Ponte de Comunicação Serial entre o Pydroid 3 e o Arduino Nano via USB OTG.
    Suporta modo Simulação/Fallback caso o hardware não esteja conectado.
    """
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, simulation: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.simulation = simulation or (serial is None)
        self.connection = None
        self.last_distance = 400.0  # Distância padrão em cm
        self.lock = threading.Lock()

        if not self.simulation:
            try:
                self.connection = serial.Serial(self.port, self.baudrate, timeout=0.1)
                time.sleep(2)  # Aguarda reinicialização do Arduino Nano
            except Exception as e:
                print(f"[ArduinoBridge] Falha ao conectar na porta {self.port}: {e}. Modo simulação ativado.")
                self.simulation = True

    def send_command(self, command: str) -> bool:
        """Envia um comando serial formatado para o Arduino Nano."""
        with self.lock:
            if self.simulation:
                print(f"[Simulação Arduino] Enviando: {command}")
                return True
            try:
                msg = f"{command.strip()}\n"
                self.connection.write(msg.encode('utf-8'))
                return True
            except Exception as e:
                print(f"[ArduinoBridge] Erro ao enviar comando: {e}")
                return False

    def read_telemetry(self) -> float:
        """Lê os dados da porta serial e atualiza a última distância conhecida."""
        if self.simulation:
            # Em simulação, flutua levemente a distância
            self.last_distance = max(5.0, min(400.0, self.last_distance + random.uniform(-5.0, 5.0)))
            return self.last_distance

        with self.lock:
            try:
                while self.connection and self.connection.in_waiting > 0:
                    line = self.connection.readline().decode('utf-8', errors='ignore').strip()
                    if line.startswith("TELEMETRY DIST") or line.startswith("DIST"):
                        parts = line.split()
                        if len(parts) >= 2:
                            self.last_distance = float(parts[-1])
            except Exception as e:
                print(f"[ArduinoBridge] Erro ao ler telemetria: {e}")
        return self.last_distance

    def look(self, pan: int, tilt: int) -> bool:
        """Ajusta o olhar da cabeça do robô (Servo Pan D3 e Tilt D5)."""
        return self.send_command(f"LOOK {pan} {tilt}")

    def move(self, left: int, right: int) -> bool:
        """Controla a movimentação dos motores/rodas (Servo D10 e D11)."""
        return self.send_command(f"MOVE {left} {right}")

    def grip(self, arm_l: int, arm_r: int) -> bool:
        """Controla as garras/braços para pegar objetos (Servo D6 e D9)."""
        return self.send_command(f"GRIP {arm_l} {arm_r}")

    def close(self):
        """Encerra a conexão serial."""
        if self.connection and not self.simulation:
            try:
                self.connection.close()
            except Exception:
                pass


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço usando Q-Learning.
    Permite ao robô aprender ações otimizadas ao longo do tempo
    com persistência da tabela Q em arquivo JSON (q_table.json).
    """
    def __init__(self, actions: List[str] = None, alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2, storage_path: str = "q_table.json"):
        self.actions = actions or ["FORWARD", "BACKWARD", "TURN_LEFT", "TURN_RIGHT", "GRAB", "RELEASE", "LOOK_AROUND", "STOP"]
        self.alpha = alpha     # Taxa de aprendizado
        self.gamma = gamma     # Fator de desconto para recompensas futuras
        self.epsilon = epsilon # Taxa de exploração (epsilon-greedy)
        self.storage_path = storage_path
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def _state_to_key(self, state: Any) -> str:
        """Converte o estado atual em uma chave string legível para JSON."""
        return str(state)

    def get_q_value(self, state: str, action: str) -> float:
        """Retorna o valor Q para o par (estado, ação)."""
        return self.q_table.get(state, {}).get(action, 0.0)

    def choose_action(self, state: Any) -> str:
        """Escolhe uma ação usando a estratégia epsilon-greedy."""
        state_key = self._state_to_key(state)

        # Exploração
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        # Explotação (escolhe a ação com maior valor Q)
        if state_key not in self.q_table or not self.q_table[state_key]:
            return random.choice(self.actions)

        actions_dict = self.q_table[state_key]
        max_val = max(actions_dict.values())
        best_actions = [act for act, val in actions_dict.items() if val == max_val]
        return random.choice(best_actions) if best_actions else random.choice(self.actions)

    def update(self, state: Any, action: str, reward: float, next_state: Any):
        """Atualiza a tabela Q com base na equação de Bellman e persiste o aprendizado."""
        state_key = self._state_to_key(state)
        next_state_key = self._state_to_key(next_state)

        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}
        if next_state_key not in self.q_table:
            self.q_table[next_state_key] = {a: 0.0 for a in self.actions}

        current_q = self.q_table[state_key].get(action, 0.0)
        max_next_q = max(self.q_table[next_state_key].values()) if self.q_table[next_state_key] else 0.0

        # Fórmula de atualização do Q-Learning
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state_key][action] = round(new_q, 4)

        self.save_q_table()

    def save_q_table(self):
        """Salva a tabela Q no armazenamento persistente em disco."""
        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[QLearningAgent] Erro ao salvar tabela Q: {e}")

    def load_q_table(self):
        """Carrega a tabela Q persistente do disco, se existir."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[QLearningAgent] Memória de Q-table carregada com sucesso ({len(self.q_table)} estados).")
            except Exception as e:
                print(f"[QLearningAgent] Erro ao carregar q_table.json: {e}. Criando nova tabela.")
                self.q_table = {}
        else:
            self.q_table = {}


class VisionModule:
    """
    Módulo de Visão Computacional com suporte às câmeras do Tablet Android.
    Identifica obstáculos, rostos ou objetos para o robô interagir.
    """
    def __init__(self, primary_cam_index: int = 0, secondary_cam_index: int = 1):
        self.primary_cam_index = primary_cam_index
        self.secondary_cam_index = secondary_cam_index
        self.simulation = cv2 is None

    def capture_frame(self, camera_id: int = 0):
        """Captura um quadro da câmera especificada."""
        if self.simulation:
            # Retorna matriz fictícia simulada no modo sem OpenCV
            return np.zeros((480, 640, 3), dtype=np.uint8)

        try:
            cap = cv2.VideoCapture(camera_id)
            if not cap.isOpened():
                return None
            ret, frame = cap.read()
            cap.release()
            return frame if ret else None
        except Exception as e:
            print(f"[VisionModule] Erro ao capturar da câmera {camera_id}: {e}")
            return None

    def detect_target(self, frame) -> Tuple[bool, str, Tuple[int, int]]:
        """
        Analisa o quadro capturado e detecta se há um alvo (ex: cor, objeto ou rosto).
        Retorna (alvo_encontrado, tipo_alvo, (pos_x, pos_y)).
        """
        if frame is None or self.simulation:
            # Simulação simples para testes sem câmera física
            found = random.choice([True, False])
            target_type = "objeto_verde" if found else "nenhum"
            pos = (random.randint(100, 540), random.randint(100, 380)) if found else (0, 0)
            return found, target_type, pos

        try:
            # Exemplo de detecção por filtro de cor em espaço HSV (Ex: verde para garrafa/objeto de treino)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            lower_green = np.array([35, 50, 50])
            upper_green = np.array([85, 255, 255])
            mask = cv2.inRange(hsv, lower_green, upper_green)

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                largest = max(contours, key=cv2.contourArea)
                if cv2.contourArea(largest) > 500:
                    M = cv2.moments(largest)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m01"] / M["m00"])
                        return True, "objeto_interativo", (cx, cy)
        except Exception as e:
            print(f"[VisionModule] Erro no processamento de visão: {e}")

        return False, "nenhum", (0, 0)


class GeminiVoiceAssistant:
    """
    Integração com a API Google Gemini para conversação, raciocínio avançado
    e interpretação de intenções de voz/texto.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.model = None

        if genai and self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-1.5-flash")
                print("[GeminiVoiceAssistant] API do Google Gemini inicializada com sucesso.")
            except Exception as e:
                print(f"[GeminiVoiceAssistant] Falha ao configurar Gemini API: {e}")
        else:
            print("[GeminiVoiceAssistant] API Key não informada ou pacote google-generativeai ausente. Modo de resposta local ativado.")

    def process_command(self, user_input: str, current_state: Dict[str, Any]) -> str:
        """Envia o comando do usuário e o estado atual do robô para o Gemini gerar uma resposta e ação."""
        if not self.model:
            return f"Entendi o comando '{user_input}'. Processando via raciocínio local."

        system_prompt = (
            f"Você é a mente de um robô humanoide autônomo com hardware Arduino Nano. "
            f"Estado atual dos sensores: {current_state}. "
            f"Responda ao usuário de forma amigável e concisa em Português."
        )

        try:
            response = self.model.generate_content(f"{system_prompt}\nUsuário: {user_input}")
            return response.text if response and hasattr(response, 'text') else "Desculpe, não consegui processar a resposta."
        except Exception as e:
            print(f"[GeminiVoiceAssistant] Erro ao chamar a API Gemini: {e}")
            return "Erro temporário na comunicação com o Gemini."


class HumanoidRobotController:
    """
    Controlador Principal do Robô Humanoide Autônomo.
    Orquestra Sensores, Atuadores (Arduino), Visão, Q-Learning e Inteligência Gemini.
    """
    def __init__(self, serial_port: str = "/dev/ttyUSB0", gemini_api_key: Optional[str] = None, simulation: bool = False):
        self.arduino = ArduinoBridge(port=serial_port, simulation=simulation)
        self.agent = QLearningAgent()
        self.vision = VisionModule()
        self.voice = GeminiVoiceAssistant(api_key=gemini_api_key)
        self.running = False

    def get_discretized_state(self, distance: float, target_found: bool, target_pos: Tuple[int, int]) -> str:
        """Converte variáveis contínuas em buckets discretos de estado para o Q-Learning."""
        if distance < 15.0:
            dist_bucket = "MUITO_PERTO"
        elif distance < 40.0:
            dist_bucket = "PERTO"
        elif distance < 100.0:
            dist_bucket = "MEDIO"
        else:
            dist_bucket = "LONGE"

        target_str = "COM_ALVO" if target_found else "SEM_ALVO"
        return f"{dist_bucket}_{target_str}"

    def execute_action(self, action: str):
        """Mapeia ações aprendidas pelo agente para comandos do Arduino Nano."""
        if action == "FORWARD":
            self.arduino.move(120, 120)  # Avança
        elif action == "BACKWARD":
            self.arduino.move(60, 60)    # Recua
        elif action == "TURN_LEFT":
            self.arduino.move(60, 120)   # Gira para esquerda
        elif action == "TURN_RIGHT":
            self.arduino.move(120, 60)   # Gira para direita
        elif action == "GRAB":
            self.arduino.grip(90, 90)    # Fecha a garra / Pega
        elif action == "RELEASE":
            self.arduino.grip(0, 0)      # Abre a garra / Solta
        elif action == "LOOK_AROUND":
            pan = random.choice([45, 90, 135])
            tilt = random.choice([60, 90, 120])
            self.arduino.look(pan, tilt)
        elif action == "STOP":
            self.arduino.move(90, 90)    # Parado

    def compute_reward(self, distance: float, action: str, target_found: bool) -> float:
        """Calcula a recompensa para o algoritmo de Aprendizado por Reforço."""
        reward = 0.0

        # Penalidade severa para colisão
        if distance < 15.0:
            if action in ["FORWARD"]:
                reward -= 50.0  # Erro grave: tentar avançar contra obstáculo
            elif action in ["BACKWARD", "TURN_LEFT", "TURN_RIGHT"]:
                reward += 20.0  # Recompensa por desviar de obstáculo

        # Recompensa por interagir com objetos visíveis
        if target_found:
            if action == "GRAB" and distance < 30.0:
                reward += 30.0  # Pegou o objeto com sucesso
            elif action == "FORWARD":
                reward += 10.0  # Aproximou-se do objeto

        # Recompensa por exploração segura
        if distance >= 40.0 and action == "FORWARD":
            reward += 5.0

        return reward

    def run_autonomous_step(self):
        """Executa um ciclo completo de percepção, aprendizado, decisão e ação."""
        # 1. Percepção (Telemetria Ultrassônica + Visão)
        distance = self.arduino.read_telemetry()
        frame = self.vision.capture_frame(camera_id=0)
        target_found, target_type, target_pos = self.vision.detect_target(frame)

        # 2. Estado
        current_state = self.get_discretized_state(distance, target_found, target_pos)

        # 3. Decisão (Q-Learning)
        action = self.agent.choose_action(current_state)

        # 4. Ação no Hardware Arduino Nano
        self.execute_action(action)

        # Aguarda pequeno intervalo para transição do ambiente
        time.sleep(0.1)

        # 5. Nova Percepção pós-ação
        next_distance = self.arduino.read_telemetry()
        next_frame = self.vision.capture_frame(camera_id=0)
        next_target_found, next_target_type, next_target_pos = self.vision.detect_target(next_frame)
        next_state = self.get_discretized_state(next_distance, next_target_found, next_target_pos)

        # 6. Cálculo da Recompensa e Atualização do Aprendizado
        reward = self.compute_reward(distance, action, target_found)
        self.agent.update(current_state, action, reward, next_state)

        return {
            "state": current_state,
            "action": action,
            "reward": reward,
            "distance_cm": distance,
            "target_found": target_found
        }

    def start_interactive_console(self):
        """Inicia console de controle e configuração manual para Pydroid 3."""
        print("\n=======================================================")
        print("   ROBÔ HUMANOIDE AUTÔNOMO - CONTROLADOR GENERALISTA")
        print("   Executando via Pydroid 3 + Arduino Nano")
        print("=======================================================\n")
        print("Comandos disponíveis:")
        print("  auto       - Iniciar ciclo de autonomia com Aprendizado por Reforço")
        print("  stop       - Parar ciclo autônomo")
        print("  look P T   - Olhar (Pan, Tilt) ex: look 90 90")
        print("  move L R   - Mover (Esq, Dir) ex: move 120 120")
        print("  grip A B   - Garra ex: grip 90 90 ou grip 1")
        print("  ask TEXTO  - Conversar / Pergunar ao Google Gemini")
        print("  stats      - Exibir estatísticas da Tabela Q aprendida")
        print("  exit       - Sair do programa\n")

        while True:
            try:
                cmd = input("Robo> ").strip()
                if not cmd:
                    continue

                if cmd == "exit":
                    self.arduino.close()
                    print("Encerrando robô...")
                    break
                elif cmd == "auto":
                    print("Iniciando modo autônomo por 10 ciclos (digite 'stop' para parar depois)...")
                    for i in range(10):
                        res = self.run_autonomous_step()
                        print(f"[Ciclo {i+1}] Estado: {res['state']} | Ação: {res['action']} | Recompensa: {res['reward']} | Dist: {res['distance_cm']}cm")
                elif cmd.startswith("look"):
                    parts = cmd.split()
                    if len(parts) >= 3:
                        self.arduino.look(int(parts[1]), int(parts[2]))
                elif cmd.startswith("move"):
                    parts = cmd.split()
                    if len(parts) >= 3:
                        self.arduino.move(int(parts[1]), int(parts[2]))
                elif cmd.startswith("grip"):
                    parts = cmd.split()
                    if len(parts) == 2:
                        self.arduino.send_command(f"GRIP {parts[1]}")
                    elif len(parts) >= 3:
                        self.arduino.grip(int(parts[1]), int(parts[2]))
                elif cmd.startswith("ask"):
                    prompt = cmd[4:].strip()
                    dist = self.arduino.read_telemetry()
                    resp = self.voice.process_command(prompt, {"distancia_cm": dist, "q_table_tam": len(self.agent.q_table)})
                    print(f"Gemini> {resp}")
                elif cmd == "stats":
                    print(f"Estados aprendidos na memória persistente (q_table.json): {len(self.agent.q_table)}")
                    for st, acts in list(self.agent.q_table.items())[:5]:
                        print(f"  {st}: {acts}")
                else:
                    print("Comando não reconhecido.")
            except (KeyboardInterrupt, EOFError):
                break


if __name__ == "__main__":
    # Inicializa o robô no modo simulação por padrão se for executado diretamente
    robot = HumanoidRobotController(simulation=True)
    robot.start_interactive_console()
