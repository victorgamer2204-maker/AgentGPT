"""
Controlador Principal para Robô Humanoide Autônomo Geral (Pydroid 3 / Android Tablet + Arduino Nano)

Módulos integrados:
1. Q-Learning Reinforcement Learning com Persistência em JSON.
2. Comunicação Serial USB OTG com Arduino Nano (com mock embutido).
3. Visão Computacional (OpenCV) para suporte a câmeras frontal e traseira.
4. Voz e Inteligência com Gemini API (Google AI) com fallback para síntese offline.
5. Interface Interativa / Menu de Configuração Manual na tela do tablet.
"""

import os
import sys
import json
import random
import time
import urllib.request
import urllib.error
from typing import Dict, List, Tuple, Any, Optional

try:
    import numpy as np
except ImportError:
    np = None

# Tentar importar serial, cv2 para ambiente do tablet Pydroid 3
try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
except ImportError:
    cv2 = None


# =====================================================================
# 1. MÓDULO DE COMUNICAÇÃO SERIAL (ARDUINO NANO)
# =====================================================================

class ArduinoCommunicator:
    """Gerencia a comunicação USB Serial com o Arduino Nano."""

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200, timeout: float = 1.0, mock: bool = False):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.mock = mock or (serial is None)
        self.connection = None
        self.last_distance = 50.0  # cm

        if not self.mock:
            try:
                self.connection = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
                time.sleep(2.0)  # Aguarda reinicialização do Arduino Nano
            except Exception as e:
                print(f"[SERIAL] Falha ao conectar em {port}: {e}. Ativando modo MOCK.")
                self.mock = True

    def send_command(self, cmd: str) -> str:
        """Envia um comando para o Arduino e retorna a resposta."""
        cmd_clean = cmd.strip()
        if self.mock:
            return self._mock_response(cmd_clean)

        try:
            self.connection.write((cmd_clean + "\n").encode('utf-8'))
            response = self.connection.readline().decode('utf-8').strip()
            return response if response else "{\"status\":\"NO_RESPONSE\"}"
        except Exception as e:
            print(f"[SERIAL ERROR] Erro na comunicação: {e}")
            return json.dumps({"error": str(e)})

    def get_distance(self) -> float:
        """Obtém a distância do sensor ultrassônico em cm."""
        res_str = self.send_command("PING")
        try:
            data = json.loads(res_str)
            if "dist_cm" in data:
                self.last_distance = float(data["dist_cm"])
                return self.last_distance
        except json.JSONDecodeError:
            pass
        return self.last_distance

    def _mock_response(self, cmd: str) -> str:
        """Simulação das respostas do Arduino para testes locais sem hardware."""
        cmd_upper = cmd.upper()
        if cmd_upper in ("PING", "DIST"):
            # Variação simulada de distância entre 10cm e 100cm
            self.last_distance = max(5.0, (self.last_distance + random.uniform(-10, 10)) % 120)
            return json.dumps({"dist_cm": round(self.last_distance, 1)})
        elif cmd_upper == "STATUS":
            return json.dumps({"dist_cm": round(self.last_distance, 1), "pan": 90, "tilt": 90, "arm_l": 90, "arm_r": 90})
        elif cmd_upper == "PICK":
            return json.dumps({"action": "PICK", "status": "COMPLETED"})
        elif cmd_upper in ("WALK", "FORWARD"):
            return json.dumps({"action": "WALK", "status": "OK"})
        elif cmd_upper.startswith("AVOID") or cmd_upper in ("LEFT", "RIGHT"):
            return json.dumps({"action": cmd_upper, "status": "OK"})
        elif ":" in cmd_upper:
            parts = cmd_upper.split(":")
            return json.dumps({"servo": parts[0], "angle": int(parts[1]) if parts[1].isdigit() else 90})
        return json.dumps({"action": cmd_upper, "status": "OK_MOCK"})

    def close(self):
        if self.connection and not self.mock:
            self.connection.close()


# =====================================================================
# 2. MÓDULO DE REINFORCEMENT LEARNING (Q-LEARNING + MEMÓRIA PERSISTENTE)
# =====================================================================

class QLearningAgent:
    """Agente de Aprendizado por Reforço com Q-Learning e salvamento persistente em JSON."""

    def __init__(self, actions: List[str], q_table_file: str = "q_table.json", alpha: float = 0.1, gamma: float = 0.9, epsilon: float = 0.2):
        self.actions = actions
        self.q_table_file = q_table_file
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

    def get_state_key(self, dist_cm: float, target_detected: bool = False) -> str:
        """Discretiza o estado com base na distância e na visão do alvo."""
        if dist_cm < 15.0:
            dist_category = "VERY_CLOSE"
        elif dist_cm < 40.0:
            dist_category = "CLOSE"
        elif dist_cm < 80.0:
            dist_category = "MEDIUM"
        else:
            dist_category = "FAR"

        target_category = "TARGET_VISIBLE" if target_detected else "NO_TARGET"
        return f"{dist_category}_{target_category}"

    def choose_action(self, state: str) -> str:
        """Estratégia Epsilon-Greedy para escolha de ação."""
        if state not in self.q_table:
            self.q_table[state] = {action: 0.0 for action in self.actions}

        if random.random() < self.epsilon:
            return random.choice(self.actions)  # Exploração
        else:
            # Explotação: escolhe a ação com maior Q-value
            state_actions = self.q_table[state]
            max_value = max(state_actions.values())
            best_actions = [act for act, val in state_actions.items() if val == max_value]
            return random.choice(best_actions)

    def update(self, state: str, action: str, reward: float, next_state: str):
        """Atualiza a Q-Table usando a equação de Bellman."""
        if state not in self.q_table:
            self.q_table[state] = {act: 0.0 for act in self.actions}
        if next_state not in self.q_table:
            self.q_table[next_state] = {act: 0.0 for act in self.actions}

        current_q = self.q_table[state][action]
        max_next_q = max(self.q_table[next_state].values())

        # Q(s, a) = Q(s, a) + alpha * [reward + gamma * max(Q(s', a')) - Q(s, a)]
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = round(new_q, 4)
        self.save_q_table()

    def save_q_table(self):
        """Persiste a tabela Q em um arquivo JSON."""
        try:
            with open(self.q_table_file, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2)
        except Exception as e:
            print(f"[RL ERROR] Erro ao salvar Q-table: {e}")

    def load_q_table(self):
        """Carrega a tabela Q persistida."""
        if os.path.exists(self.q_table_file):
            try:
                with open(self.q_table_file, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[RL] Q-table carregada de {self.q_table_file} ({len(self.q_table)} estados registrados).")
            except Exception as e:
                print(f"[RL ERROR] Erro ao carregar Q-table: {e}")
                self.q_table = {}


# =====================================================================
# 3. MÓDULO DE VISÃO COMPUTACIONAL (OPENCV)
# =====================================================================

class VisionSystem:
    """Gerencia a captura e processamento das câmeras do tablet/PC."""

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None
        if cv2 is not None:
            try:
                self.cap = cv2.VideoCapture(camera_index)
            except Exception as e:
                print(f"[VISION ERROR] Não foi possível abrir câmera {camera_index}: {e}")

    def capture_frame(self):
        """Captura um frame da câmera ativa."""
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                return frame
        return None

    def detect_target_object(self) -> Tuple[bool, Optional[Tuple[int, int]]]:
        """
        Analisa o frame para detectar objetos (ex: simulação por cor ou contorno).
        Retorna (target_encontrado, (centro_x, centro_y)).
        """
        frame = self.capture_frame()
        if frame is None:
            # Sem câmera real -> retorna simulação com 30% de chance de achar algo
            found = random.random() < 0.3
            coords = (160, 120) if found else None
            return found, coords

        # Processamento basico com OpenCV (exemplo: detecção por máscara / contornos)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # Faixa de cor padrão (ex: objeto colorido)
        lower_bound = np.array([30, 50, 50])
        upper_bound = np.array([90, 255, 255])
        mask = cv2.inRange(hsv, lower_bound, upper_bound)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest) > 500:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return True, (cx, cy)

        return False, None

    def release(self):
        if self.cap:
            self.cap.release()


# =====================================================================
# 4. MÓDULO DE INTELIGÊNCIA ARTIFICIAL E VOZ (GEMINI API)
# =====================================================================

class GeminiVoiceAssistant:
    """Integração com a API do Gemini da Google para fala e raciocínio de alto nível."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    def speak(self, text: str):
        """Imprime e fala a mensagem do robô."""
        print(f"\n🤖 [ROBÔ FALA]: \"{text}\"")
        # No Pydroid 3 / Android, Android TTS pode ser chamado via sl4a/jnius se disponível
        # Aqui fornecemos feedback em texto limpo.

    def ask_gemini(self, prompt: str) -> str:
        """Envia uma pergunta para a API do Gemini REST caso a chave esteja presente."""
        if not self.api_key:
            return f"[Modo Offline]: Recebi sua mensagem '{prompt}'. API Key do Gemini não configurada."

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.api_key}"
        payload = {
            "contents": [{
                "parts": [{"text": f"Você é o robô humanoide autônomo. Responda sucintamente ao usuário: {prompt}"}]
            }]
        }

        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=5) as response:
                result = json.loads(response.read().decode('utf-8'))
                text = result['candidates'][0]['content']['parts'][0]['text']
                return text.strip()
        except Exception as e:
            return f"[Erro Gemini API]: {e}. Resposta offline do Robô ativada."


# =====================================================================
# 5. CONTROLADOR DO ROBÔ HUMANOIDE (INTEGRAÇÃO COMPLETA)
# =====================================================================

class HumanoidRobotController:
    """Controlador principal integrando Motores/Sensores, Visão, RL e Voz/Gemini."""

    def __init__(self, gemini_key: Optional[str] = None, serial_port: str = "/dev/ttyUSB0"):
        self.actions = ["WALK", "AVOID_LEFT", "AVOID_RIGHT", "LOOK_AROUND", "PICK", "IDLE"]
        self.arduino = ArduinoCommunicator(port=serial_port)
        self.rl_agent = QLearningAgent(actions=self.actions)
        self.vision = VisionSystem()
        self.voice = GeminiVoiceAssistant(api_key=gemini_key)
        self.running = False

    def execute_action(self, action: str) -> float:
        """
        Executa a ação escolhida pelo robô ou pelo usuário e calcula a recompensa (Reward).
        """
        dist_before = self.arduino.get_distance()
        target_found, _ = self.vision.detect_target_object()

        print(f"[AÇÃO EXECUTA] {action} | Distância atual: {dist_before:.1f}cm | Alvo visível: {target_found}")

        if action == "WALK":
            self.arduino.send_command("WALK")
            dist_after = self.arduino.get_distance()
            if dist_after < 20.0:
                reward = -10.0  # Penalidade por chegar muito perto de obstáculo
            else:
                reward = 5.0   # Recompensa por avançar com segurança
        elif action in ("AVOID_LEFT", "AVOID_RIGHT"):
            cmd = "AVOID_LEFT" if action == "AVOID_LEFT" else "AVOID_RIGHT"
            self.arduino.send_command(cmd)
            reward = 2.0   # Recompensa por manobra evasiva
        elif action == "LOOK_AROUND":
            self.arduino.send_command("PAN:45")
            time.sleep(0.2)
            self.arduino.send_command("PAN:135")
            time.sleep(0.2)
            self.arduino.send_command("PAN:90")
            reward = 1.0 if target_found else -1.0
        elif action == "PICK":
            if dist_before < 25.0 and target_found:
                self.arduino.send_command("PICK")
                reward = 20.0  # Grande recompensa por pegar objeto com sucesso
            else:
                reward = -5.0  # Penalidade por tentar pegar sem objeto/distância adequada
        else:  # IDLE
            reward = 0.0

        return reward

    def autonomous_step(self):
        """Executa um ciclo do loop de aprendizado por reforço autônomo."""
        dist = self.arduino.get_distance()
        target_found, _ = self.vision.detect_target_object()
        state = self.rl_agent.get_state_key(dist, target_found)

        # 1. Agente escolhe ação
        action = self.rl_agent.choose_action(state)

        # 2. Executa ação e recebe recompensa
        reward = self.execute_action(action)

        # 3. Observa novo estado
        new_dist = self.arduino.get_distance()
        new_target, _ = self.vision.detect_target_object()
        next_state = self.rl_agent.get_state_key(new_dist, new_target)

        # 4. Atualiza Q-table (Aprendizado)
        self.rl_agent.update(state, action, reward, next_state)

        print(f"[RL STEP] Estado: {state} -> Ação: {action} -> Recompensa: {reward} -> Novo Estado: {next_state}")

    def interactive_menu(self):
        """Tela/Menu de configuração manual no Tablet Pydroid 3."""
        while True:
            print("\n==========================================")
            print("  PAINEL DE CONTROLE DO ROBÔ HUMANOIDE   ")
            print("==========================================")
            print("1. Modo Autônomo (Aprendizado por Reforço)")
            print("2. Testar Comandos de Movimento / Pega")
            print("3. Ajustar Olhar (Servos Pan / Tilt)")
            print("4. Testar Visão Computacional")
            print("5. Conversar com o Robô (Gemini AI)")
            print("6. Ver Q-Table Persistida (Aprendizado)")
            print("0. Sair")
            print("==========================================")

            choice = input("Escolha uma opção: ").strip()

            if choice == "1":
                steps = input("Quantos ciclos autônomos deseja rodar? [padrão: 5]: ").strip()
                n_steps = int(steps) if steps.isdigit() else 5
                print(f"\n--- Iniciando {n_steps} ciclos autônomos ---")
                for i in range(n_steps):
                    print(f"\n--- Ciclo {i+1}/{n_steps} ---")
                    self.autonomous_step()
                    time.sleep(0.5)
            elif choice == "2":
                print("\nOpções de Ação: WALK, PICK, AVOID_LEFT, AVOID_RIGHT, RESET")
                cmd = input("Digite o comando manual: ").strip()
                res = self.arduino.send_command(cmd)
                print(f"Resposta Arduino: {res}")
            elif choice == "3":
                pan = input("Ângulo PAN (0-180) [90]: ").strip()
                tilt = input("Ângulo TILT (0-180) [90]: ").strip()
                if pan.isdigit():
                    self.arduino.send_command(f"PAN:{pan}")
                if tilt.isdigit():
                    self.arduino.send_command(f"TILT:{tilt}")
            elif choice == "4":
                found, coords = self.vision.detect_target_object()
                print(f"Alvo detectado: {found} | Coordenadas: {coords}")
            elif choice == "5":
                prompt = input("\nFale/Digite para o Robô: ").strip()
                if prompt:
                    resposta = self.voice.ask_gemini(prompt)
                    self.voice.speak(resposta)
            elif choice == "6":
                print("\n--- Q-TABLE DE APRENDIZADO POR REFORÇO ---")
                print(json.dumps(self.rl_agent.q_table, indent=2))
            elif choice == "0":
                print("Encerrando o programa...")
                self.arduino.close()
                self.vision.release()
                break
            else:
                print("Opção inválida!")


if __name__ == "__main__":
    controller = HumanoidRobotController()
    controller.interactive_menu()
