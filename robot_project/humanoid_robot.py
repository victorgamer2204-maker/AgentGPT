#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robô Humanoide Autônomo - Controlador Principal
------------------------------------------------
Este módulo é o cérebro do robô humanoide autônomo, executável em Pydroid 3 (Android) ou PC.
Possui integração com:
- Arduino Nano (via Serial / USB OTG) para controle de servomotores e sensores.
- Visão Computacional (OpenCV) para detecção e rastreamento de objetos.
- Aprendizado por Reforço (Q-Learning) com memória persistente em JSON (q_table.json).
- Inteligência Conversacional (Google Gemini API) para interatividade e comandos de voz/texto.
- Interface CLI/Manual para configuração direta na tela/teclado.
"""

import os
import sys
import json
import time
import random
import math
from typing import Dict, List, Tuple, Optional, Any

# Tentativa de importação do NumPy
try:
    import numpy as np
except ImportError:
    np = None

# Tentativa de importação do OpenCV
try:
    import cv2
except ImportError:
    cv2 = None

# Tentativa de importação do PySerial
try:
    import serial
except ImportError:
    serial = None

# Tentativa de importação da SDK do Google Gemini
try:
    import google.generativeai as genai
except ImportError:
    genai = None


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) com persistência em JSON.
    Permite que o robô aprenda autonomamente a desviar de obstáculos e pegar objetos com o tempo.
    """

    def __init__(
        self,
        actions: List[str],
        alpha: float = 0.1,
        gamma: float = 0.9,
        epsilon: float = 0.2,
        q_table_path: str = "q_table.json",
    ):
        self.actions = actions
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (epsilon-greedy)
        self.q_table_path = q_table_path
        self.q_table: Dict[str, Dict[str, float]] = {}

        self.load_q_table()

    def _get_state_key(self, state: Dict[str, Any]) -> str:
        """Converte o dicionário de estado em uma chave string legível e estruturada."""
        dist = state.get("distance_cat", "UNKNOWN")
        obj_pos = state.get("object_pos", "NONE")
        holding = state.get("holding_object", False)
        return f"dist:{dist}|obj:{obj_pos}|hold:{holding}"

    def get_q_value(self, state_key: str, action: str) -> float:
        """Obtém o valor Q para um determinado par (estado, ação)."""
        return self.q_table.get(state_key, {}).get(action, 0.0)

    def choose_action(self, state: Dict[str, Any]) -> str:
        """Seleciona a melhor ação com base na política Epsilon-Greedy."""
        state_key = self._get_state_key(state)

        # Exploração vs Explotação
        if random.random() < self.epsilon:
            return random.choice(self.actions)

        if state_key not in self.q_table or not self.q_table[state_key]:
            return random.choice(self.actions)

        # Seleciona a ação com maior valor Q
        q_values = self.q_table[state_key]
        max_val = max(q_values.values())
        best_actions = [a for a, q in q_values.items() if math.isclose(q, max_val)]
        return random.choice(best_actions)

    def update(
        self,
        state: Dict[str, Any],
        action: str,
        reward: float,
        next_state: Dict[str, Any],
    ) -> float:
        """Atualiza a tabela Q usando a equação do Q-Learning: Q(s,a) = Q(s,a) + alpha * (r + gamma * max Q(s',a') - Q(s,a))"""
        state_key = self._get_state_key(state)
        next_state_key = self._get_state_key(next_state)

        if state_key not in self.q_table:
            self.q_table[state_key] = {a: 0.0 for a in self.actions}
        if next_state_key not in self.q_table:
            self.q_table[next_state_key] = {a: 0.0 for a in self.actions}

        current_q = self.q_table[state_key].get(action, 0.0)
        max_next_q = max(self.q_table[next_state_key].values()) if self.q_table[next_state_key] else 0.0

        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state_key][action] = new_q

        return new_q

    def save_q_table(self, filepath: Optional[str] = None) -> bool:
        """Salva a Q-table em um arquivo JSON para persistência do aprendizado."""
        target_path = filepath or self.q_table_path
        try:
            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"[Q-Learning] Erro ao salvar memória Q-table em {target_path}: {e}")
            return False

    def load_q_table(self, filepath: Optional[str] = None) -> bool:
        """Carrega a Q-table a partir de um arquivo JSON."""
        target_path = filepath or self.q_table_path
        if os.path.exists(target_path):
            try:
                with open(target_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[Q-Learning] Memória carregada com sucesso. Estados mapeados: {len(self.q_table)}")
                return True
            except Exception as e:
                print(f"[Q-Learning] Erro ao carregar memória Q-table ({target_path}): {e}")
                self.q_table = {}
        return False


class VisionModule:
    """
    Módulo de Visão Computacional baseado em OpenCV.
    Processa imagens da câmera do tablet/PC para localizar objetos, rastreá-los e estimar posição.
    """

    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None
        self.simulation_mode = cv2 is None

    def start_camera(self) -> bool:
        """Inicializa a captura de vídeo da câmera configurada."""
        if self.simulation_mode:
            print("[Visao] OpenCV nao disponivel. Modo simulacao de visao ativo.")
            return False

        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            if not self.cap.isOpened():
                print(f"[Visao] Nao foi possivel abrir a camera no indice {self.camera_index}. Tentando indice 0...")
                self.cap = cv2.VideoCapture(0)
                if not self.cap.isOpened():
                    self.simulation_mode = True
                    return False
            return True
        except Exception as e:
            print(f"[Visao] Falha ao iniciar a camera: {e}")
            self.simulation_mode = True
            return False

    def process_frame(self) -> Dict[str, Any]:
        """
        Captura e analisa um frame da câmera.
        Retorna informações do objeto identificado:
        - detected: bool
        - position: 'LEFT', 'CENTER', 'RIGHT', ou 'NONE'
        - bbox: (x, y, w, h)
        """
        if self.simulation_mode or self.cap is None or not self.cap.isOpened():
            # Retorna dados simulados em caso de ausência de hardware de câmera
            return {"detected": False, "position": "NONE", "bbox": None, "center_x": 0.5}

        ret, frame = self.cap.read()
        if not ret or frame is None:
            return {"detected": False, "position": "NONE", "bbox": None, "center_x": 0.5}

        height, width, _ = frame.shape

        # Exemplo simples de detecção por cor/morfologia (objeto destacado)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Filtro de cor (ex: detecção de objeto vermelho/colorido)
        lower_red1 = np.array([0, 120, 70])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 120, 70])
        upper_red2 = np.array([180, 255, 255])

        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            if cv2.contourArea(largest_contour) > 500:
                x, y, w, h = cv2.boundingRect(largest_contour)
                cx = x + w / 2.0
                rel_cx = cx / width

                if rel_cx < 0.4:
                    pos = "LEFT"
                elif rel_cx > 0.6:
                    pos = "RIGHT"
                else:
                    pos = "CENTER"

                return {
                    "detected": True,
                    "position": pos,
                    "bbox": (x, y, w, h),
                    "center_x": rel_cx,
                }

        return {"detected": False, "position": "NONE", "bbox": None, "center_x": 0.5}

    def release(self):
        """Libera a câmera."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None


class GeminiVoiceModule:
    """
    Módulo de Voz e Inteligência Conversacional via API do Google Gemini.
    Suporta interação por voz/texto e raciocínio de alto nível.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.model = None
        self.is_active = False

        if self.api_key and genai is not None:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-1.5-flash")
                self.is_active = True
                print("[Gemini API] Modelo inicializado com sucesso!")
            except Exception as e:
                print(f"[Gemini API] Erro ao configurar modelo: {e}")
        else:
            print("[Gemini API] Chave API nao fornecida ou SDK nao instalada. Funcionando em modo Offline.")

    def ask(self, prompt: str, system_context: str = "") -> str:
        """Envia uma mensagem para a API do Gemini e retorna a resposta."""
        if not self.is_active or self.model is None:
            return f"[Modo Offline] Voce disse: '{prompt}'. Estou pronto para aprender e executar comandos!"

        try:
            full_prompt = f"{system_context}\nUsuário: {prompt}\nRobô:" if system_context else prompt
            response = self.model.generate_content(full_prompt)
            return response.text.strip()
        except Exception as e:
            print(f"[Gemini API] Erro de comunicação: {e}")
            return f"Desculpe, tive um problema ao conectar com minha inteligência em nuvem. (Erro: {e})"


class ArduinoBridge:
    """
    Ponte de Comunicação Serial com o Arduino Nano (USB OTG ou Porta Serial).
    Caso a porta física não esteja disponível, opera em modo simulado para testes.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200):
        self.port = port
        self.baudrate = baudrate
        self.ser = None
        self.simulated = True

        self.last_telemetry = {
            "distance_cm": 100.0,
            "servos": [90, 90, 90, 90, 0, 90],
        }

        self._connect()

    def _connect(self):
        """Tenta estabelecer conexão serial com o Arduino Nano."""
        if serial is None:
            print("[ArduinoBridge] PySerial nao encontrado. Ativando modo simulado.")
            self.simulated = True
            return

        ports_to_try = [self.port, "/dev/ttyACM0", "/dev/ttyUSB0", "COM3", "COM4"]
        for p in ports_to_try:
            try:
                self.ser = serial.Serial(p, self.baudrate, timeout=1)
                self.simulated = False
                print(f"[ArduinoBridge] Conectado com sucesso na porta {p}!")
                return
            except Exception:
                continue

        print("[ArduinoBridge] Nenhuma porta serial detectada. Ativando modo simulado.")
        self.simulated = True

    def send_command(self, pan: int, tilt: int, l_arm: int, r_arm: int, gripper: int, walk: int) -> bool:
        """
        Envia o comando de movimento para os servomotores no Arduino.
        Formato: CMD:pan,tilt,l_arm,r_arm,gripper,walk
        """
        cmd_str = f"CMD:{pan},{tilt},{l_arm},{r_arm},{gripper},{walk}\n"

        if self.simulated or self.ser is None:
            self.last_telemetry["servos"] = [pan, tilt, l_arm, r_arm, gripper, walk]
            return True

        try:
            self.ser.write(cmd_str.encode("utf-8"))
            return True
        except Exception as e:
            print(f"[ArduinoBridge] Erro ao enviar comando serial: {e}")
            return False

    def read_telemetry(self) -> Dict[str, Any]:
        """Lê a telemetria atual transmitida pelo Arduino Nano."""
        if self.simulated or self.ser is None:
            return self.last_telemetry

        try:
            if self.ser.in_waiting > 0:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if line.startswith("{") and line.endswith("}"):
                    data = json.loads(line)
                    if "distance_cm" in data:
                        self.last_telemetry = data
        except Exception as e:
            print(f"[ArduinoBridge] Erro ao ler telemetria: {e}")

        return self.last_telemetry

    def close(self):
        """Fecha a conexão serial se aberta."""
        if self.ser is not None and self.ser.is_open:
            self.ser.close()


class HumanoidRobotController:
    """
    Controlador Integrado do Robô Humanoide.
    Une Visão Computacional, Q-Learning, Comunicação com Arduino e Gemini API.
    """

    ACTIONS = [
        "WALK_FORWARD",
        "TURN_LEFT",
        "TURN_RIGHT",
        "LOOK_AROUND",
        "GRAB_OBJECT",
        "RELEASE_OBJECT",
        "STOP",
    ]

    def __init__(self, gemini_api_key: Optional[str] = None):
        self.q_agent = QLearningAgent(actions=self.ACTIONS)
        self.vision = VisionModule()
        self.voice = GeminiVoiceModule(api_key=gemini_api_key)
        self.arduino = ArduinoBridge()

        # Estado atual do Robô
        self.holding_object = False
        self.servo_positions = {
            "pan": 90,
            "tilt": 90,
            "l_arm": 90,
            "r_arm": 90,
            "gripper": 0,
            "walk": 90,
        }

    def get_current_state(self) -> Dict[str, Any]:
        return self.get_robot_state()

    def get_robot_state(self) -> Dict[str, Any]:
        """Obtém o estado consolidado dos sensores e visão."""
        telemetry = self.arduino.read_telemetry()
        dist_cm = telemetry.get("distance_cm", 100.0)

        # Categorização da distância ultrassônica
        if dist_cm < 15.0:
            dist_cat = "VERY_CLOSE"
        elif dist_cm < 40.0:
            dist_cat = "CLOSE"
        elif dist_cm < 100.0:
            dist_cat = "MEDIUM"
        else:
            dist_cat = "FAR"

        # Leitura da visão
        vision_data = self.vision.process_frame()

        return {
            "distance_cm": dist_cm,
            "distance_cat": dist_cat,
            "object_pos": vision_data.get("position", "NONE"),
            "holding_object": self.holding_object,
            "vision_detected": vision_data.get("detected", False),
        }

    def execute_action(self, action: str) -> float:
        """
        Executa a ação escolhida nos servomotores do Arduino e calcula a recompensa (reward) para o Q-Learning.
        """
        reward = -0.1  # Custo padrão por cada passo

        if action == "WALK_FORWARD":
            self.servo_positions["walk"] = 120
            time.sleep(0.1)
            self.servo_positions["walk"] = 60
            reward += 0.2

        elif action == "TURN_LEFT":
            self.servo_positions["pan"] = min(180, self.servo_positions["pan"] + 20)
            self.servo_positions["walk"] = 130

        elif action == "TURN_RIGHT":
            self.servo_positions["pan"] = max(0, self.servo_positions["pan"] - 20)
            self.servo_positions["walk"] = 50

        elif action == "LOOK_AROUND":
            self.servo_positions["pan"] = (self.servo_positions["pan"] + 45) % 180
            self.servo_positions["tilt"] = 90

        elif action == "GRAB_OBJECT":
            # Baixa os braços e fecha a garra
            self.servo_positions["l_arm"] = 150
            self.servo_positions["r_arm"] = 150
            self.servo_positions["gripper"] = 90  # Fechado
            self.holding_object = True
            reward += 1.0

        elif action == "RELEASE_OBJECT":
            self.servo_positions["l_arm"] = 90
            self.servo_positions["r_arm"] = 90
            self.servo_positions["gripper"] = 0  # Aberto
            self.holding_object = False

        elif action == "STOP":
            self.servo_positions["walk"] = 90

        # Envia comandos atualizados ao Arduino
        self.arduino.send_command(
            self.servo_positions["pan"],
            self.servo_positions["tilt"],
            self.servo_positions["l_arm"],
            self.servo_positions["r_arm"],
            self.servo_positions["gripper"],
            self.servo_positions["walk"],
        )

        # Atualiza o novo estado para calcular recompensa de colisões/objetivos
        next_state = self.get_robot_state()

        # Penalidade por colisão imediata
        if next_state["distance_cat"] == "VERY_CLOSE" and action == "WALK_FORWARD":
            reward -= 5.0
        # Recompensa por desviar de obstáculo próximo
        elif next_state["distance_cat"] == "VERY_CLOSE" and action in ["TURN_LEFT", "TURN_RIGHT"]:
            reward += 2.0
        # Recompensa por se aproximar/pegar objeto detectado
        elif next_state["vision_detected"] and next_state["distance_cat"] == "CLOSE" and action == "GRAB_OBJECT":
            reward += 10.0

        return reward

    def run_autonomous_step(self) -> Tuple[str, float]:
        """Executa um ciclo completo do loop autônomo (Percepção -> Ação -> Aprendizado)."""
        state = self.get_robot_state()
        action = self.q_agent.choose_action(state)
        reward = self.execute_action(action)
        next_state = self.get_robot_state()

        # Atualiza a Q-table com o resultado
        self.q_agent.update(state, action, reward, next_state)
        self.q_agent.save_q_table()

        return action, reward

    def interactive_cli(self):
        """Interface de Linha de Comando (CLI) para configuração manual e interação no Tablet / PC."""
        print("==================================================")
        print("  SISTEMA HUMANOIDE AUTÔNOMO - PAINEL DE CONTROLE ")
        print("==================================================")
        print("Comandos disponíveis:")
        print("  1 - Iniciar Ciclo Autônomo (Q-Learning + Visão)")
        print("  2 - Conversar com o Robô (Google Gemini API)")
        print("  3 - Testar Movimentos dos Servos Manualmente")
        print("  4 - Ver Telemetria e Estado dos Sensores")
        print("  5 - Salvar e Exibir Tabela Q-Learning")
        print("  0 - Sair")
        print("==================================================")

        while True:
            try:
                choice = input("\nEscolha uma opção [0-5]: ").strip()
                if choice == "1":
                    print("\n[Modo Autônomo Iniciado] Pressione Ctrl+C para interromper.")
                    steps = 0
                    while steps < 10:  # Executa 10 passos por padrão na CLI interativa
                        action, reward = self.run_autonomous_step()
                        print(f"Passo {steps+1}: Ação='{action}', Recompensa={reward:.2f}")
                        time.sleep(0.5)
                        steps += 1

                elif choice == "2":
                    prompt = input("\nDigite sua mensagem ou comando para o Gemini: ")
                    ctx = "Você é o robô humanoide autônomo e amigável. Responda em português de forma clara e direta."
                    resposta = self.voice.ask(prompt, system_context=ctx)
                    print(f"\nRobô Gemini: {resposta}")

                elif choice == "3":
                    pan = int(input("Angulo Cabeça Pan (0-180): ") or "90")
                    tilt = int(input("Angulo Cabeça Tilt (0-180): ") or "90")
                    l_arm = int(input("Angulo Braço Esquerdo (0-180): ") or "90")
                    r_arm = int(input("Angulo Braço Direito (0-180): ") or "90")
                    gripper = int(input("Garra (0-Aberto, 90-Fechado): ") or "0")
                    walk = int(input("Locomoção (90-Neutro): ") or "90")

                    self.servo_positions = {
                        "pan": pan, "tilt": tilt, "l_arm": l_arm,
                        "r_arm": r_arm, "gripper": gripper, "walk": walk
                    }
                    self.arduino.send_command(pan, tilt, l_arm, r_arm, gripper, walk)
                    print("[Servo] Comandos enviados ao Arduino com sucesso.")

                elif choice == "4":
                    st = self.get_robot_state()
                    print("\n--- Estado Atual dos Sensores ---")
                    print(f"Distância Ultrassônica: {st['distance_cm']} cm ({st['distance_cat']})")
                    print(f"Visão (Objeto): {st['object_pos']} (Detectado: {st['vision_detected']})")
                    print(f"Segurando Objeto: {st['holding_object']}")

                elif choice == "5":
                    self.q_agent.save_q_table()
                    print(f"\n--- Memória Q-Learning ({len(self.q_agent.q_table)} estados) ---")
                    print(json.dumps(self.q_agent.q_table, indent=2, ensure_ascii=False))

                elif choice == "0":
                    print("Encerrando Controlador do Robô Humanoide...")
                    self.arduino.close()
                    self.vision.release()
                    break
                else:
                    print("Opção inválida. Tente novamente.")

            except KeyboardInterrupt:
                print("\nOperação interrompida pelo usuário.")
                break
            except Exception as e:
                print(f"Erro na execução: {e}")


if __name__ == "__main__":
    controller = HumanoidRobotController()
    controller.interactive_cli()
