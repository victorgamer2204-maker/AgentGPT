#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
humanoid_robot.py - Controlador Python para Robô Humanoide Autônomo Geral.
Desenvolvido para execução em tablets Android (via Pydroid 3) e computadores.

Este controlador implementa:
1. Inteligência por Aprendizado por Reforço (Q-learning) com persistência em arquivo JSON.
2. Integração com a API do Google Gemini para raciocínio cognitivo de alto nível e voz.
3. Visão Computacional (OpenCV) para processamento de duas câmeras (frente/olhar e chão).
4. Interface Gráfica Interativa (simulando a face interativa do robô e painel de controle manual).
5. Comunicação Serial robusta com o Arduino Nano (para ações de pegar, desviar e olhar).
"""

import os
import sys
import json
import time
import random
import threading
import math

# Dependências externas opcionais para tolerar ambientes sem interface gráfica ou sem hardware
try:
    import cv2
except ImportError:
    cv2 = None

try:
    import serial
except ImportError:
    serial = None

# Configuração da API do Google Gemini (usando a biblioteca oficial do Google se disponível)
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


# =====================================================================
# 1. CLASSE DE APRENDIZADO POR REFORÇO (Q-LEARNING)
# =====================================================================
class RobotQLearning:
    """
    Controla a tomada de decisão autônoma do robô usando Q-learning.
    O robô aprende quais ações tomar com base no estado dos sensores e feedback.
    """
    def __init__(self, storage_path="q_table.json", alpha=0.1, gamma=0.9, epsilon=0.2):
        self.storage_path = storage_path
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (epsilon-greedy)

        # Ações possíveis do robô
        self.actions = [
            "AVANCAR",      # Move ambas as pernas para avançar
            "RECUAR",       # Move pernas para recuar
            "GIRAR_ESQ",    # Move perna direita para desviar/girar à esquerda
            "GIRAR_DIR",    # Move perna esquerda para desviar/girar à direita
            "OLHAR_FRENTE",  # Reseta o servo de olhar para 90 graus
            "OLHAR_ESQ",    # Direciona o olhar para a esquerda
            "OLHAR_DIR",    # Direciona o olhar para a direita
            "PEGAR",        # Aciona os servos do braço e garra para agarrar um objeto
            "SOLTAR",       # Abre a garra para soltar
            "PARAR"         # Coloca servos na posição neutra
        ]

        self.q_table = {}
        self.load_q_table()

    def get_state_key(self, sensor_dist, obstacle_cam, object_detected):
        """
        Discretiza as leituras dos sensores em uma chave de estado textual.
        - sensor_dist: distância medida pelo sensor ultrassônico (int)
        - obstacle_cam: booleano indicando obstáculo detectado pela visão computacional
        - object_detected: booleano indicando objeto de interesse detectado para pegar
        """
        # Discretização da distância do sensor ultrassônico
        if sensor_dist < 15:
            dist_state = "PERTO"
        elif sensor_dist < 40:
            dist_state = "MEDIO"
        else:
            dist_state = "LONGE"

        obs_state = "OBS_CAM" if obstacle_cam else "LIVRE_CAM"
        obj_state = "OBJ_FOUND" if object_detected else "NO_OBJ"

        return f"{dist_state}_{obs_state}_{obj_state}"

    def load_q_table(self):
        """Carrega a tabela Q persistida de um arquivo JSON."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
                print(f"[Q-Learning] Tabela Q carregada com sucesso do arquivo: {self.storage_path}")
            except Exception as e:
                print(f"[Q-Learning] Erro ao carregar tabela Q: {e}. Inicializando nova.")
                self.q_table = {}
        else:
            self.q_table = {}

    def save_q_table(self):
        """Salva a tabela Q atualizada em arquivo JSON para persistência."""
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[Q-Learning] Erro ao salvar tabela Q: {e}")

    def get_q_values(self, state_key):
        """Obtém ou inicializa os valores Q para um determinado estado."""
        if state_key not in self.q_table:
            # Inicializa todas as ações com valor 0.0
            self.q_table[state_key] = {act: 0.0 for act in self.actions}
        return self.q_table[state_key]

    def choose_action(self, state_key):
        """Escolhe uma ação com base na política Epsilon-Greedy."""
        q_vals = self.get_q_values(state_key)

        # Exploração
        if random.random() < self.epsilon:
            chosen = random.choice(self.actions)
            # print(f"[Q-Learning] Exploração: Escolheu {chosen}")
            return chosen

        # Explotação (escolhe a ação com maior valor Q)
        max_val = max(q_vals.values())
        best_actions = [act for act, val in q_vals.items() if val == max_val]
        chosen = random.choice(best_actions)
        # print(f"[Q-Learning] Explotação: Escolheu {chosen} (Q={max_val:.2f})")
        return chosen

    def update_q_value(self, state, action, reward, next_state):
        """Aplica a equação de Bellman para atualizar o valor Q."""
        current_q = self.get_q_values(state)[action]
        max_next_q = max(self.get_q_values(next_state).values())

        # Equação clássica do Q-Learning: Q(s,a) = Q(s,a) + alpha * [Reward + gamma * max(Q(s',a')) - Q(s,a)]
        new_q = current_q + self.alpha * (reward + self.gamma * max_next_q - current_q)
        self.q_table[state][action] = new_q
        self.save_q_table()


# =====================================================================
# 2. COMUNICAÇÃO SERIAL COM ARDUINO NANO (COM MOCK PARA TESTES)
# =====================================================================
class RobotSerialBridge:
    """
    Faz a ponte de comunicação entre o tablet Android (Pydroid 3) e o Arduino Nano.
    Caso a porta serial física não esteja conectada, ativa o modo simulação (Mock).
    """
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, timeout=1.0):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_conn = None
        self.mock_mode = True

        # Estados internos simulados para o modo Mock
        self.mock_distance = 50
        self.mock_servos = {
            "OLHAR": 90,
            "BRACO": 90,
            "GARRA": 90,
            "PERNA_ESQ": 90,
            "PERNA_DIR": 90
        }

        self.try_connect()

    def try_connect(self):
        """Tenta abrir a conexão serial com o Arduino Nano."""
        if serial is None:
            print("[Serial] Biblioteca 'pyserial' não disponível. Executando em MODO SIMULADO.")
            self.mock_mode = True
            return

        # Lista de portas comuns no Android USB OTG e Linux/PC
        possible_ports = [self.port, "/dev/ttyUSB1", "/dev/ttyACM0", "COM3", "COM4", "/dev/tty.usbserial"]
        for p in possible_ports:
            try:
                self.serial_conn = serial.Serial(p, self.baudrate, timeout=self.timeout)
                time.sleep(2) # Aguarda inicialização do Arduino
                self.port = p
                self.mock_mode = False
                print(f"[Serial] Conectado com sucesso na porta: {p}")
                return
            except Exception:
                continue

        print("[Serial] Nenhum Arduino Nano detectado fisicamente nas portas comuns. Iniciando MODO SIMULADO.")
        self.mock_mode = True

    def send_command(self, cmd):
        """Envia um comando textual para o Arduino e aguarda o retorno."""
        if self.mock_mode:
            return self._process_mock_command(cmd)

        try:
            self.serial_conn.write(f"{cmd}\n".encode('utf-8'))
            self.serial_conn.flush()
            response = self.serial_conn.readline().decode('utf-8').strip()
            return response
        except Exception as e:
            print(f"[Serial] Erro na comunicação USB: {e}. Alternando para Modo Simulado.")
            self.mock_mode = True
            return self._process_mock_command(cmd)

    def read_distance(self):
        """Lê a distância medida pelo sensor ultrassônico do Arduino Nano."""
        resp = self.send_command("PING")
        if resp and resp.startswith("DISTANCE:"):
            try:
                return int(resp.split(":")[1])
            except ValueError:
                return 999
        return 999

    def _process_mock_command(self, cmd):
        """Simula as respostas do firmware do Arduino para testes locais."""
        cmd_strip = cmd.strip()
        if cmd_strip == "PING":
            # Retorna uma distância dinâmica simulada
            return f"DISTANCE:{self.mock_distance}"

        if cmd_strip == "RESET":
            for k in self.mock_servos:
                self.mock_servos[k] = 90
            return "OK:RESET_SUCCESS"

        if cmd_strip == "STATE":
            return (f"STATE:DIST={self.mock_distance};OLHAR={self.mock_servos['OLHAR']};"
                    f"BRACO={self.mock_servos['BRACO']};GARRA={self.mock_servos['GARRA']};"
                    f"PERNA_ESQ={self.mock_servos['PERNA_ESQ']};PERNA_DIR={self.mock_servos['PERNA_DIR']}")

        if ',' in cmd_strip:
            parts = cmd_strip.split(',', 1)
            action = parts[0]
            params = parts[1]

            if action == "LOOK":
                self.mock_servos["OLHAR"] = int(params)
                return f"OK:LOOK={params}"
            elif action == "GRIP":
                self.mock_servos["GARRA"] = int(params)
                return f"OK:GRIP={params}"
            elif action == "ARM":
                self.mock_servos["BRACO"] = int(params)
                return f"OK:ARM={params}"
            elif action == "MOVE":
                move_parts = params.split(',')
                if len(move_parts) == 2:
                    self.mock_servos["PERNA_ESQ"] = int(move_parts[0])
                    self.mock_servos["PERNA_DIR"] = int(move_parts[1])
                    return f"OK:MOVE={params}"

        return "ERROR:UNKNOWN_MOCK_COMMAND"


# =====================================================================
# 3. MÓDULO COGNITIVO COM GOOGLE GEMINI E INTERAÇÃO POR VOZ
# =====================================================================
class RobotCognitiveAI:
    """
    Fornece capacidades de IA generativa de alto nível.
    Permite responder a perguntas por voz e tomar decisões cognitivas complexas.
    """
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.configured = False

        if self.api_key and GEMINI_AVAILABLE:
            try:
                genai.configure(api_key=self.api_key)
                # Usando o modelo adequado para tarefas textuais rápidas e eficientes
                self.model = genai.GenerativeModel('gemini-pro')
                self.configured = True
                print("[Cognitivo] API do Google Gemini configurada com sucesso!")
            except Exception as e:
                print(f"[Cognitivo] Erro ao configurar Google Gemini: {e}")
        else:
            if not GEMINI_AVAILABLE:
                print("[Cognitivo] Biblioteca 'google-generativeai' não instalada.")
            else:
                print("[Cognitivo] GEMINI_API_KEY não informada no ambiente ou parâmetros.")

    def think(self, prompt, system_instruction=None):
        """
        Gera uma resposta textual baseada no prompt.
        Se a API do Gemini não estiver ativa, simula com regras heurísticas rápidas.
        """
        full_prompt = prompt
        if system_instruction:
            full_prompt = f"{system_instruction}\n\nPergunta do usuário: {prompt}"

        if self.configured:
            try:
                response = self.model.generate_content(full_prompt)
                return response.text
            except Exception as e:
                return f"[Cognitivo - Modo de Segurança] Tive um erro ao acessar meu cérebro Gemini: {e}"
        else:
            # IA Baseada em Regras Locais quando offline ou sem API Key
            prompt_lower = prompt.lower()
            if "quem é você" in prompt_lower or "seu nome" in prompt_lower:
                return "Eu sou o Robô Humanoide Autônomo Geral, impulsionado por Q-Learning e Gemini!"
            elif "olhar" in prompt_lower or "cabeça" in prompt_lower:
                return "Eu posso olhar ao redor usando meu servomotor da cabeça para identificar objetos."
            elif "pegar" in prompt_lower or "braço" in prompt_lower:
                return "Minha garra e meu braço articulado me permitem agarrar e manipular objetos no chão."
            elif "desviar" in prompt_lower or "obstáculo" in prompt_lower:
                return "Eu utilizo meu sensor ultrassônico e inteligência por reforço para desviar de qualquer obstáculo."
            elif "ajuda" in prompt_lower:
                return "Eu sou capaz de pegar objetos, desviar de obstáculos e bater um papo interativo com você."
            else:
                return f"Estou em modo offline de processamento local. Entendi que você disse: '{prompt}'. Para respostas complexas, insira a chave da API do Gemini."

    def speak(self, text):
        """
        Imprime o texto de fala no console e opcionalmente interage com o sistema de voz (TTS).
        No Android (Pydroid 3), podemos opcionalmente usar o 'androidhelper' ou 'gtts' se instalados.
        """
        print(f"\n[Robô diz]: {text}\n")
        # Tentativa de usar Speech Synthesis local se suportado
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
        except Exception:
            # Caso não haja engine de TTS local instalada, imprimimos apenas para evitar falhas
            pass


# =====================================================================
# 4. PROCESSADOR DE VISÃO COMPUTACIONAL (OPENCV)
# =====================================================================
class RobotVision:
    """
    Gerencia as câmeras do tablet (frente/olhar e chão).
    Identifica obstáculos visuais ou objetos de interesse (ex. cor específica).
    """
    def __init__(self):
        self.camera_face = None
        self.camera_ground = None
        self.obstacle_detected = False
        self.object_detected = False

    def process_frames(self):
        """
        Simula ou processa um frame da câmera para determinar presença de objetos/obstáculos.
        Caso o OpenCV e a câmera estejam disponíveis, realiza a captura real.
        """
        # Se OpenCV não estiver disponível, gera leituras simuladas simulando processamento visual
        if cv2 is None:
            self._simulate_vision_frames()
            return

        # Se OpenCV estiver disponível, tenta abrir as câmeras reais (0 ou 1)
        try:
            # Inicializa captura rápida se ainda não inicializado
            if self.camera_face is None:
                self.camera_face = cv2.VideoCapture(0) # Câmera 0

            # Tenta ler um frame da câmera
            ret, frame = self.camera_face.read()
            if ret and frame is not None:
                # Processa detecção de objeto colorido (ex. verde do kit iniciante)
                self.object_detected = self.detect_colored_object(frame)

                # Para detecção de obstáculos por visão, convertemos para cinza e verificamos densidade
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                blur = cv2.GaussianBlur(gray, (5, 5), 0)
                _, thresh = cv2.threshold(blur, 60, 255, cv2.THRESH_BINARY_INV)
                white_pixels = cv2.countNonZero(thresh)
                total_pixels = thresh.shape[0] * thresh.shape[1]
                ratio = white_pixels / total_pixels
                self.obstacle_detected = ratio > 0.45 # Se >45% da tela estiver escura/bloqueada
            else:
                # Fallback caso a câmera não consiga capturar
                self._simulate_vision_frames()
        except Exception:
            # Garante resiliência contra erros de câmera ou permissões no Android/Tablet
            self._simulate_vision_frames()

    def _simulate_vision_frames(self):
        """Simulação interna resiliente de leituras visuais de câmera."""
        self.obstacle_detected = random.random() < 0.15
        self.object_detected = random.random() < 0.10

    def detect_colored_object(self, frame, lower_hsv=(35, 50, 50), upper_hsv=(85, 255, 255)):
        """
        Processa uma imagem real de câmera buscando objetos (padrão: verde para o kit iniciante).
        Retorna True caso encontre contornos significativos.
        """
        if frame is None:
            return False

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, lower_hsv, upper_hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 1000: # Filtro de ruído por tamanho de área do contorno
                return True
        return False


# =====================================================================
# 5. CONTROLADOR DO ROBÔ INTEGRADO E INTERFACE INTERATIVA
# =====================================================================
class AutonomousHumanoidRobot:
    """
    Classe centralizadora que une o Q-learning, a Visão Computacional,
    a IA do Gemini, a comunicação serial com o Arduino Nano e a UI.
    """
    def __init__(self, api_key=None):
        self.brain = RobotQLearning()
        self.serial = RobotSerialBridge()
        self.cognitive_ai = RobotCognitiveAI(api_key=api_key)
        self.vision = RobotVision()

        self.running = False
        self.manual_mode = False
        self.last_state = "LONGE_LIVRE_CAM_NO_OBJ"
        self.last_action = "PARAR"

        # Estatísticas de aprendizado
        self.total_steps = 0
        self.rewards_history = []

    def execute_arduino_action(self, action):
        """Traduz a ação lógica do Q-learning em comandos reais para o Arduino."""
        # print(f"[Ação] Executando comando físico para a ação: {action}")

        if action == "AVANCAR":
            # Avança as pernas (ex: inclina perna esquerda e direita em ângulos alternados de caminhada)
            self.serial.send_command("MOVE,120,60")
        elif action == "RECUAR":
            self.serial.send_command("MOVE,60,120")
        elif action == "GIRAR_ESQ":
            # Gira para desviar de obstáculos à esquerda
            self.serial.send_command("MOVE,90,45")
        elif action == "GIRAR_DIR":
            # Gira para desviar de obstáculos à direita
            self.serial.send_command("MOVE,135,90")
        elif action == "OLHAR_FRENTE":
            self.serial.send_command("LOOK,90")
        elif action == "OLHAR_ESQ":
            self.serial.send_command("LOOK,140")
        elif action == "OLHAR_DIR":
            self.serial.send_command("LOOK,40")
        elif action == "PEGAR":
            # Sequência física para pegar: Abaixa braço, fecha garra, levanta braço
            self.serial.send_command("ARM,140") # Braço desce em direção ao chão
            time.sleep(0.5)
            self.serial.send_command("GRIP,130") # Garra fecha firmemente
            time.sleep(0.5)
            self.serial.send_command("ARM,50")  # Braço sobe com o objeto
        elif action == "SOLTAR":
            # Sequência física para soltar: Abaixa braço, abre garra, sobe braço
            self.serial.send_command("ARM,140")
            time.sleep(0.5)
            self.serial.send_command("GRIP,40")  # Garra se abre totalmente
            time.sleep(0.5)
            self.serial.send_command("ARM,90")  # Braço retorna à posição neutra
        elif action == "PARAR":
            self.serial.send_command("RESET")

    def calculate_reward(self, current_state, action, next_state):
        """
        Calcula a recompensa associada à transição de estados.
        Foca em recompensar o robô por evitar colisões, achar objetos e pegar coisas.
        """
        reward = 0

        # Desmembra os estados para análise inteligente das recompensas
        is_near = "PERTO" in current_state
        is_blocked_cam = "OBS_CAM" in current_state
        has_object = "OBJ_FOUND" in current_state

        next_is_near = "PERTO" in next_state
        next_is_blocked_cam = "OBS_CAM" in next_state
        next_has_object = "OBJ_FOUND" in next_state

        # Regra 1: Penaliza fortemente colisões ou proximidade excessiva
        if is_near or is_blocked_cam:
            if action in ["GIRAR_ESQ", "GIRAR_DIR", "RECUAR"]:
                # Recompensa ações de fuga e desvio de obstáculos
                reward += 15
                if not next_is_near and not next_is_blocked_cam:
                    reward += 30 # Grande bônus por conseguir escapar do perigo!
            else:
                reward -= 20 # Penaliza se continuar avançando contra obstáculos

        # Regra 2: Recompensa busca por objetos de interesse para pegar
        if has_object:
            if action == "PEGAR":
                reward += 50 # Alta recompensa por tentar pegar o objeto detectado
            elif action in ["AVANCAR", "OLHAR_FRENTE"]:
                reward += 10 # Se aproximar do objeto
        else:
            # Se não tem objeto e está livre, andar/avançar e olhar ao redor são boas ações exploratórias
            if action in ["AVANCAR", "OLHAR_FRENTE", "OLHAR_ESQ", "OLHAR_DIR"]:
                reward += 5
            elif action == "PEGAR":
                reward -= 15 # Penaliza tentar pegar o vento (gastar bateria inutilmente)

        return reward

    def update_cycle(self):
        """
        Executa um único passo do ciclo de controle autônomo (Percepção -> Decisão -> Ação -> Aprendizado).
        """
        if self.manual_mode:
            return

        # 1. Percepção (Lê os dados dos sensores do Arduino e do OpenCV)
        dist = self.serial.read_distance()
        self.vision.process_frames()

        # 2. Definição do Estado Atual
        state_key = self.brain.get_state_key(
            sensor_dist=dist,
            obstacle_cam=self.vision.obstacle_detected,
            object_detected=self.vision.object_detected
        )

        # 3. Decisão (Escolhe a melhor ação baseando-se no aprendizado Q-learning)
        action = self.brain.choose_action(state_key)

        # 4. Ação (Envia comandos físicos para os motores no Arduino Nano)
        self.execute_arduino_action(action)
        time.sleep(0.4) # Tempo para os servos se moverem e sensores estabilizarem

        # 5. Nova Percepção pós-ação
        next_dist = self.serial.read_distance()
        self.vision.process_frames()
        next_state_key = self.brain.get_state_key(
            sensor_dist=next_dist,
            obstacle_cam=self.vision.obstacle_detected,
            object_detected=self.vision.object_detected
        )

        # 6. Aprendizado (Calcula a recompensa e atualiza o conhecimento na tabela Q)
        reward = self.calculate_reward(state_key, action, next_state_key)
        self.brain.update_q_value(state_key, action, reward, next_state_key)

        # Atualiza histórico de monitoramento
        self.last_state = state_key
        self.last_action = action
        self.total_steps += 1
        self.rewards_history.append(reward)

        # Mantém histórico de tamanho fixo para não estourar memória no tablet
        if len(self.rewards_history) > 100:
            self.rewards_history.pop(0)

    def start_autonomous_loop(self):
        """Inicia a thread do ciclo de decisões autônomas do robô."""
        self.running = True
        def loop_runner():
            print("[Loop] Ciclo autônomo do robô humanoide INICIADO.")
            while self.running:
                try:
                    self.update_cycle()
                except Exception as e:
                    print(f"[Loop - Erro] Falha no ciclo de controle: {e}")
                time.sleep(0.1)

        self.loop_thread = threading.Thread(target=loop_runner, daemon=True)
        self.loop_thread.start()

    def stop_autonomous_loop(self):
        """Para a thread do ciclo autônomo."""
        self.running = False
        print("[Loop] Ciclo autônomo do robô humanoide PARADO.")


# =====================================================================
# 6. INTERFACE DE TERMINAL INTERATIVA E RECURSO GRÁFICO (PYDROID 3)
# =====================================================================
def run_interactive_terminal_demo():
    """
    Roda um terminal interativo com design gráfico ASCII amigável,
    perfeito para testar as capacidades interativas do robô e o Gemini.
    """
    print("=" * 65)
    print("      ROBÔ HUMANOIDE AUTÔNOMO INTERATIVO GERAL (NANO + TABLET)  ")
    print("=" * 65)

    # Pergunta chave da API para habilitar IA de voz do Gemini de alto nível
    api_key_input = os.getenv("GEMINI_API_KEY", "")
    if not api_key_input:
        print("Dica: Você pode definir a variável de ambiente GEMINI_API_KEY para habilitar")
        print("todas as capacidades cognitivas do Google Gemini de forma 100% autônoma.")

    robot = AutonomousHumanoidRobot(api_key=api_key_input if api_key_input else None)
    robot.start_autonomous_loop()

    # Roda diálogo de apresentação por voz simulada
    apresentacao = (
        "Olá, Humano! Sou o seu Robô Humanoide Autônomo Geral. "
        "Estou ativo e pronto! Minha inteligência Q-learning está aprendendo a desviar, olhar e pegar com o tempo."
    )
    robot.cognitive_ai.speak(apresentacao)

    menu_txt = """
+-------------------------------------------------------------+
|               MENU INTERATIVO DE CONFIGURAÇÃO               |
+-------------------------------------------------------------+
| [1] Perguntar para a IA do Robô (Conectado ao Gemini)       |
| [2] Ver estado atual de sensores, servos e Q-table          |
| [3] Forçar ação física manual (Controle do Arduino Nano)   |
| [4] Simular mudança de cenário (Distância dos obstáculos)   |
| [5] Alternar modo manual/autônomo                           |
| [6] Sair e salvar dados de aprendizado                      |
+-------------------------------------------------------------+
Digite a sua opção: """

    while True:
        try:
            # Exibição de um pequeno robô interativo ASCII na tela do tablet
            olhos = "O___O"
            if robot.last_action == "AVANCAR":
                olhos = "^___^"
            elif "PERTO" in robot.last_state or "OBS_CAM" in robot.last_state:
                olhos = "X___X"
            elif robot.last_action == "PEGAR":
                olhos = "*___*"

            print("\n" + " " * 15 + f" [{olhos}] <--- (Tela/Face do Robô)")
            print(" " * 15 + f" Ação Atual: {robot.last_action}")
            print(" " * 15 + f" Estado Atual: {robot.last_state}")
            print(" " * 15 + f" Modo: {'MANUAL' if robot.manual_mode else 'AUTÔNOMO'}")
            print(" " * 15 + f" Conexão Física: {'Simulado (Mock)' if robot.serial.mock_mode else 'Arduino Conectado'}")

            opcao = input(menu_txt).strip()

            if opcao == "1":
                prompt = input("\nFale ou digite sua pergunta para o Robô: ")
                if prompt:
                    robot.cognitive_ai.speak("Deixe-me pensar...")
                    system_instruction = (
                        "Você é a mente de um robô humanoide físico controlado por Arduino Nano "
                        "e um tablet Android rodando Pydroid 3. Seja prestativo, interativo, inteligente e amigável. "
                        "Responda em português de forma clara e objetiva para o usuário."
                    )
                    resposta = robot.cognitive_ai.think(prompt, system_instruction=system_instruction)
                    robot.cognitive_ai.speak(resposta)

            elif opcao == "2":
                print("\n" + "=" * 50)
                print("           ESTADO COMPLETO DO ROBÔ")
                print("=" * 50)
                resp = robot.serial.send_command("STATE")
                print(f"Estado dos Servos e Sensores: {resp}")
                print(f"Total de Decisões Autônomas Tomadas: {robot.total_steps}")
                print(f"Quantidade de estados aprendidos (Q-table): {len(robot.brain.q_table)}")
                print("=" * 50)

            elif opcao == "3":
                robot.manual_mode = True
                print("\n--- Modo Manual Ativo para Envio de Comando Direto ---")
                print("Comandos suportados: LOOK,angulo | GRIP,angulo | ARM,angulo | MOVE,pernaEsq,pernaDir | RESET")
                cmd_manual = input("Digite o comando físico (ex: LOOK,120): ").strip()
                if cmd_manual:
                    ret = robot.serial.send_command(cmd_manual)
                    print(f"Resposta do Arduino: {ret}")

            elif opcao == "4":
                dist_input = input("\nDigite a nova distância simulada para os sensores (cm): ").strip()
                try:
                    val_dist = int(dist_input)
                    robot.serial.mock_distance = val_dist
                    # Se for valor baixo de distância, simula obstáculo na câmera também para testar os dois sensores
                    if val_dist < 15:
                        robot.vision.obstacle_detected = True
                    else:
                        robot.vision.obstacle_detected = False
                    print(f"Cenário alterado. Distância simulada: {val_dist} cm.")
                except ValueError:
                    print("Por favor, digite um número inteiro válido.")

            elif opcao == "5":
                robot.manual_mode = not robot.manual_mode
                if not robot.manual_mode:
                    robot.serial.send_command("RESET")
                print(f"\nModo de operação alterado com sucesso para: {'MANUAL' if robot.manual_mode else 'AUTÔNOMO'}")

            elif opcao == "6":
                print("\nFinalizando controlador do robô humanoide...")
                robot.cognitive_ai.speak("Até logo, criador! Guardando meus aprendizados em minha memória de longo prazo.")
                robot.stop_autonomous_loop()
                robot.brain.save_q_table()
                print("Tabela Q salva com sucesso! Desligando com segurança.")
                break
            else:
                print("Opção inválida! Selecione uma opção de 1 a 6.")

        except (KeyboardInterrupt, SystemExit):
            print("\nEncerrando forçadamente pelo teclado...")
            robot.stop_autonomous_loop()
            robot.brain.save_q_table()
            break


if __name__ == "__main__":
    run_interactive_terminal_demo()
