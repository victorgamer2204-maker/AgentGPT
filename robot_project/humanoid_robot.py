import os
import sys
import json
import random
import time
import threading
try:
    import numpy as np
except ImportError:
    np = None

# Dependências opcionais no sandbox que serão usadas no tablet (Pydroid 3)
try:
    import cv2
except ImportError:
    cv2 = None

try:
    import serial
except ImportError:
    serial = None

# Simula ou importa a API do Google Gemini
try:
    import google.generativeai as genai
except ImportError:
    genai = None


class ArduinoBridge:
    """
    Classe responsável por gerenciar a comunicação serial via USB OTG
    com o Arduino Nano, tratando erros e permitindo emulação para testes.
    """
    def __init__(self, port="/dev/ttyUSB0", baudrate=9600, timeout=1.0, mock=False):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.mock = mock or (serial is None)
        self.connection = None
        self.last_distance = 999.0
        self.running = False
        self.read_thread = None

    def connect(self):
        if self.mock:
            print("[ArduinoBridge] Conectando no modo MOCK (Emulado)...")
            self.running = True
            self.read_thread = threading.Thread(target=self._mock_read_loop, daemon=True)
            self.read_thread.start()
            return True
        try:
            self.connection = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
            time.sleep(2)  # Aguarda reinicialização do Arduino Nano
            self.running = True
            self.read_thread = threading.Thread(target=self._read_loop, daemon=True)
            self.read_thread.start()
            print(f"[ArduinoBridge] Conectado na porta {self.port} com sucesso.")
            return True
        except Exception as e:
            print(f"[ArduinoBridge] Falha ao conectar na porta {self.port}: {e}")
            print("[ArduinoBridge] Mudando para o modo MOCK (Emulado).")
            self.mock = True
            self.running = True
            self.read_thread = threading.Thread(target=self._mock_read_loop, daemon=True)
            self.read_thread.start()
            return False

    def send_command(self, cmd: str):
        """Envia um comando formatado para o Arduino Nano."""
        if not self.running:
            return False

        command_bytes = f"{cmd}\n".encode('utf-8')
        if self.mock:
            print(f"[ArduinoBridge - Envio MOCK]: {cmd}")
            # Emula resposta de ACK instantânea
            if cmd.startswith("L:"):
                print(f"[ArduinoBridge - Resposta MOCK]: ACK:L:{cmd[2:]}")
            elif cmd.startswith("G:"):
                print(f"[ArduinoBridge - Resposta MOCK]: ACK:G:{cmd[2:]}")
            elif cmd.startswith("M:"):
                print(f"[ArduinoBridge - Resposta MOCK]: ACK:M:{cmd[2:]}")
            elif cmd == "PING":
                self.last_distance = random.choice([15.0, 45.0, 120.0, 8.0])
                print(f"[ArduinoBridge - Resposta MOCK]: PONG:DIST:{self.last_distance}")
            return True

        try:
            self.connection.write(command_bytes)
            return True
        except Exception as e:
            print(f"[ArduinoBridge] Erro ao enviar comando serial: {e}")
            return False

    def _read_loop(self):
        """Thread que lê continuamente mensagens do Arduino Nano."""
        buffer = ""
        while self.running:
            try:
                if self.connection and self.connection.in_waiting > 0:
                    data = self.connection.read(self.connection.in_waiting).decode('utf-8', errors='ignore')
                    buffer += data
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        self._process_line(line.strip())
            except Exception as e:
                print(f"[ArduinoBridge] Erro no loop de leitura serial: {e}")
            time.sleep(0.05)

    def _mock_read_loop(self):
        """Simula leituras periódicas do sensor ultrassônico no modo MOCK."""
        while self.running:
            # Simula a chegada periódica de leituras de distância do sensor ultrassônico
            self.last_distance = float(random.randint(10, 200))
            time.sleep(1.0)

    def _process_line(self, line: str):
        """Processa as mensagens recebidas via protocolo Serial."""
        if not line:
            return
        if line.startswith("DIST:"):
            try:
                self.last_distance = float(line.split(":")[1])
            except (IndexError, ValueError):
                pass
        elif line.startswith("PONG:DIST:"):
            try:
                self.last_distance = float(line.split(":")[2])
            except (IndexError, ValueError):
                pass
        elif line.startswith("ACK:"):
            print(f"[ArduinoBridge] Confirmação recebida: {line}")
        elif line.startswith("ERR:"):
            print(f"[ArduinoBridge] ERRO reportado pelo Arduino: {line}")

    def get_distance(self):
        """Retorna a última leitura de distância obtida do sensor ultrassônico."""
        return self.last_distance

    def close(self):
        self.running = False
        if self.connection:
            try:
                self.connection.close()
            except:
                pass
        print("[ArduinoBridge] Conexão serial encerrada.")


class HumanoidVision:
    """
    Classe de Visão Computacional integrada ao OpenCV.
    Utiliza duas câmeras (tablet) ou um dispositivo de captura de vídeo
    para detectar faces (olhar/seguir) e objetos de interesse (garra/pegar).
    """
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None
        # Haar Cascade padrão do OpenCV para detecção fácil de faces
        self.face_cascade = None
        self.mock_vision = (cv2 is None)

    def initialize_vision(self):
        if self.mock_vision:
            print("[HumanoidVision] OpenCV indisponível. Rodando no modo MOCK (Emulado).")
            return True
        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            # Tenta carregar o classificador em cascata padrão do OpenCV para rostos
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            self.face_cascade = cv2.CascadeClassifier(cascade_path)
            if self.face_cascade.empty():
                print("[HumanoidVision] Aviso: Não foi possível carregar o arquivo Cascade Classifier.")
            return True
        except Exception as e:
            print(f"[HumanoidVision] Falha ao inicializar OpenCV: {e}")
            self.mock_vision = True
            return False

    def detect_face_and_objects(self):
        """
        Captura um frame e retorna as coordenadas do maior objeto ou rosto detectado.
        Retorna (center_x, center_y, area, label) normalizados para o intervalo [-1.0, 1.0].
        - Se label for 'face': um rosto humano foi detectado.
        - Se label for 'object': um objeto genérico foi detectado via cor/contornos.
        - Se nenhum for detectado: retorna (0.0, 0.0, 0.0, None).
        """
        if self.mock_vision:
            # No modo MOCK, simula detecções aleatórias para fins de testes e controle por reforço
            if random.random() < 0.4:
                return (random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), random.uniform(0.1, 0.5), "face")
            return (0.0, 0.0, 0.0, None)

        try:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                return (0.0, 0.0, 0.0, None)

            h, w, _ = frame.shape
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # 1. Tentar detectar face se o classificador estiver carregado
            if self.face_cascade is not None and not self.face_cascade.empty():
                faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
                if len(faces) > 0:
                    # Encontra a maior face detectada
                    largest_face = max(faces, key=lambda rect: rect[2] * rect[3])
                    fx, fy, fw, fh = largest_face
                    cx = (fx + fw / 2.0) / w * 2.0 - 1.0  # Normaliza de -1.0 a 1.0
                    cy = (fy + fh / 2.0) / h * 2.0 - 1.0  # Normaliza de -1.0 a 1.0
                    area = (fw * fh) / (w * h)
                    return (cx, cy, area, "face")

            # 2. Se nenhuma face for detectada, tenta detectar um objeto baseado em limiarização de cor (ex: vermelho/laranja típico de garra do kit)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            # Filtro básico para cor vermelha viva
            lower_red = np.array([0, 120, 70])
            upper_red = np.array([10, 255, 255])
            mask = cv2.inRange(hsv, lower_red, upper_red)
            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

            if len(contours) > 0:
                largest_contour = max(contours, key=cv2.contourArea)
                if cv2.contourArea(largest_contour) > 500: # Filtra ruídos mínimos
                    ox, oy, ow, oh = cv2.boundingRect(largest_contour)
                    cx = (ox + ow / 2.0) / w * 2.0 - 1.0
                    cy = (oy + oh / 2.0) / h * 2.0 - 1.0
                    area = (ow * oh) / (w * h)
                    return (cx, cy, area, "object")

            return (0.0, 0.0, 0.0, None)
        except Exception as e:
            print(f"[HumanoidVision] Erro durante processamento de imagem: {e}")
            return (0.0, 0.0, 0.0, None)

    def release(self):
        if self.cap:
            try:
                self.cap.release()
            except:
                pass
        print("[HumanoidVision] Captura de vídeo encerrada.")


class HumanoidGeminiVoice:
    """
    Interface com a API do Google Gemini para conversação e inteligência de alto nível.
    Permite diálogo por voz via entrada/saída textual (compatível com TTS/STT do Android/Pydroid).
    """
    def __init__(self, api_key=None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.model = None
        self.chat = None
        self.initialized = False

    def initialize(self):
        if self.api_key and genai is not None:
            try:
                genai.configure(api_key=self.api_key)
                # Utiliza o modelo estável recomendado para tarefas gerais de chat e raciocínio rápido
                self.model = genai.GenerativeModel("gemini-1.5-flash")
                # Configura personalidade inicial para o robô humanoide interativo
                self.chat = self.model.start_chat(history=[])
                # Envia um prompt do sistema em formato de mensagem inicial oculta ou configuração
                self.initialized = True
                print("[HumanoidGeminiVoice] API do Gemini inicializada com sucesso.")
                return True
            except Exception as e:
                print(f"[HumanoidGeminiVoice] Erro ao inicializar a API do Gemini: {e}")
                self.initialized = False
                return False
        else:
            print("[HumanoidGeminiVoice] API Key não encontrada ou biblioteca 'google-generativeai' não instalada.")
            print("[HumanoidGeminiVoice] Executando em modo de Resposta Local Padrão.")
            self.initialized = False
            return False

    def get_response(self, user_message: str) -> str:
        """
        Gera resposta interativa inteligente em Português usando a API Gemini.
        Caso offline, retorna respostas locais padrões inteligentes de fallback.
        """
        if self.initialized and self.chat:
            try:
                response = self.chat.send_message(user_message)
                return response.text
            except Exception as e:
                print(f"[HumanoidGeminiVoice] Erro ao obter resposta do Gemini: {e}")
                # Fallback para IA local simples

        # Respostas de Fallback local para interatividade contínua
        user_message_lower = user_message.lower()
        if "olá" in user_message_lower or "oi" in user_message_lower:
            return "Olá! Eu sou o seu robô humanoide autônomo. Estou pronto para aprender e interagir!"
        elif "quem é você" in user_message_lower:
            return "Eu sou um robô humanoide movido por inteligência artificial (Gemini) e aprendizado por reforço!"
        elif "o que você pode fazer" in user_message_lower:
            return "Eu posso olhar ao redor, detectar rostos e objetos com visão computacional, desviar de obstáculos e segurar coisas com a minha garra."
        elif "aprenda" in user_message_lower or "aprendeu" in user_message_lower:
            return "Estou constantemente ajustando minha Q-table com aprendizado por reforço para tomar as melhores decisões possíveis."
        else:
            return f"Entendi! Você disse: '{user_message}'. Estou analisando meus sensores e processando o ambiente."


class QLearningAgent:
    """
    Agente de Aprendizado por Reforço (Q-Learning) com persistência em JSON.
    Controla as ações do robô para otimizar comportamento autônomo com base nas metas:
    - Desviar de obstáculos detectados pelo sensor ultrassônico.
    - Centralizar/Olhar para rostos humanos detectados por visão.
    - Pegar objetos de interesse se estiverem ao alcance da garra.
    """
    def __init__(self, filename="q_table.json", alpha=0.1, gamma=0.9, epsilon=0.2):
        self.filename = filename
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração (epsilon-greedy)
        self.q_table = {}       # Formato: { "estado": [Q_action0, Q_action1, ...] }

        # Definição de Ações Possíveis:
        # 0: Olhar para esquerda (gira servo de olhar +15 graus)
        # 1: Olhar para direita (gira servo de olhar -15 graus)
        # 2: Centralizar olhar (olhar para 90 graus)
        # 3: Mover para frente (ajusta servo de movimento)
        # 4: Recuar e desviar (move para longe de obstáculo)
        # 5: Fechar garra (pegar objeto)
        # 6: Abrir garra (soltar objeto)
        self.actions = [0, 1, 2, 3, 4, 5, 6]
        self.load_q_table()

    def get_state_key(self, distance, cx, cy, label):
        """
        Discretiza as leituras dos sensores em estados discretos legíveis.
        - distance: 'PROXIMO' (< 20cm), 'MEDIO' (20-50cm), 'LONGE' (> 50cm)
        - vision: 'ESQUERDA' (cx < -0.3), 'DIREITA' (cx > 0.3), 'CENTRO' (entre -0.3 e 0.3), 'NENHUM'
        - target: 'face', 'object', 'none'
        """
        # Discretiza distância
        if distance < 20:
            dist_state = "PROXIMO"
        elif distance < 50:
            dist_state = "MEDIO"
        else:
            dist_state = "LONGE"

        # Discretiza visão
        if label is None:
            vis_state = "NENHUM"
            tgt_state = "none"
        else:
            tgt_state = label
            if cx < -0.3:
                vis_state = "ESQUERDA"
            elif cx > 0.3:
                vis_state = "DIREITA"
            else:
                vis_state = "CENTRO"

        return f"dist:{dist_state}_vis:{vis_state}_tgt:{tgt_state}"

    def load_q_table(self):
        """Carrega a Q-table persistente do arquivo JSON."""
        if os.path.exists(self.filename):
            try:
                with open(self.filename, 'r') as f:
                    self.q_table = json.load(f)
                print(f"[QLearningAgent] Q-Table carregada com {len(self.q_table)} estados persistidos.")
            except Exception as e:
                print(f"[QLearningAgent] Falha ao carregar Q-Table, iniciando vazia: {e}")
                self.q_table = {}
        else:
            print("[QLearningAgent] Arquivo de Q-Table não encontrado. Iniciando nova tabela.")
            self.q_table = {}

    def save_q_table(self):
        """Salva a Q-table atual no arquivo JSON para manter a memória persistente."""
        try:
            with open(self.filename, 'w') as f:
                json.dump(self.q_table, f, indent=4)
        except Exception as e:
            print(f"[QLearningAgent] Erro ao salvar Q-Table: {e}")

    def choose_action(self, state: str) -> int:
        """Escolhe uma ação usando a estratégia Epsilon-Greedy."""
        # Se o estado nunca foi visto, inicializa os valores Q para zero para todas as ações
        if state not in self.q_table:
            self.q_table[state] = [0.0] * len(self.actions)

        # Epsilon-Greedy
        if random.random() < self.epsilon:
            # Exploração: Escolhe ação aleatória
            return random.choice(self.actions)
        else:
            # Explotação: Escolhe a ação com maior valor Q
            q_values = self.q_table[state]
            max_q = max(q_values)
            # Em caso de múltiplos valores máximos iguais, escolhe um deles aleatoriamente
            max_indices = [i for i, q in enumerate(q_values) if q == max_q]
            return random.choice(max_indices)

    def learn(self, state: str, action: int, reward: float, next_state: str):
        """Atualiza a Q-table usando a fórmula padrão de Q-learning."""
        if state not in self.q_table:
            self.q_table[state] = [0.0] * len(self.actions)
        if next_state not in self.q_table:
            self.q_table[next_state] = [0.0] * len(self.actions)

        # Q-learning core formula
        old_q = self.q_table[state][action]
        max_future_q = max(self.q_table[next_state])
        new_q = old_q + self.alpha * (reward + self.gamma * max_future_q - old_q)
        self.q_table[state][action] = new_q


class AutonomousHumanoidRobot:
    """
    Orquestrador Principal que unifica Visão Computacional, IA Gemini,
    Comunicação Serial Arduino Nano e Aprendizado por Reforço.
    """
    def __init__(self, port="/dev/ttyUSB0", gemini_api_key=None):
        self.bridge = ArduinoBridge(port=port)
        self.vision = HumanoidVision()
        self.gemini = HumanoidGeminiVoice(api_key=gemini_api_key)
        self.agent = QLearningAgent()

        # Ângulos internos mantidos para envio ao Arduino
        self.angle_look = 90
        self.angle_grab = 90
        self.angle_move = 90

        self.running = False
        self.control_thread = None

    def initialize_systems(self):
        """Inicializa todos os sistemas de hardware e software."""
        print("[HumanoidRobot] Inicializando todos os sistemas...")
        self.bridge.connect()
        self.vision.initialize_vision()
        self.gemini.initialize()
        return True

    def calculate_reward(self, action: int, distance: float, cx: float, cy: float, label: str) -> float:
        """
        Função de recompensa para o aprendizado por reforço.
        Premeia o robô por tomar decisões corretas segundo os objetivos definidos.
        """
        reward = 0.0

        # Objetivo 1: Evitar colisões (Sensor ultrassônico)
        if distance < 20.0:
            if action == 4:  # Desviar/Recuar
                reward += 20.0
            else:
                reward -= 15.0  # Penaliza severamente ações de aproximação ou estáticas se próximo de obstáculo

        # Objetivo 2: Seguir rosto humano com olhar
        if label == "face":
            # Se rosto na esquerda e ação foi olhar para esquerda (0)
            if cx < -0.3 and action == 0:
                reward += 10.0
            # Se rosto na direita e ação foi olhar para direita (1)
            elif cx > 0.3 and action == 1:
                reward += 10.0
            # Se rosto já centralizado e ação foi olhar centro ou manter
            elif abs(cx) <= 0.3 and action == 2:
                reward += 15.0
            # Penaliza por desviar o olhar do rosto humano
            elif abs(cx) <= 0.3 and action in [0, 1]:
                reward -= 5.0

        # Objetivo 3: Pegar objetos de interesse
        if label == "object":
            # Se o objeto estiver por perto e centralizado, tenta agarrar (ação 5: fechar garra)
            if abs(cx) <= 0.3 and distance < 30.0:
                if action == 5:
                    reward += 25.0
                elif action == 6:
                    reward -= 10.0
            # Se objeto está longe ou desalinhado e tenta fechar garra, penaliza levemente
            elif (abs(cx) > 0.3 or distance >= 30.0) and action == 5:
                reward -= 5.0

        return reward

    def execute_action(self, action: int):
        """Envia comandos para os servomotores do Arduino Nano baseado na ação decidida."""
        if action == 0:  # Olhar para a esquerda
            self.angle_look = min(180, self.angle_look + 15)
            self.bridge.send_command(f"L:{self.angle_look}")
        elif action == 1:  # Olhar para a direita
            self.angle_look = max(0, self.angle_look - 15)
            self.bridge.send_command(f"L:{self.angle_look}")
        elif action == 2:  # Centralizar olhar
            self.angle_look = 90
            self.bridge.send_command(f"L:{self.angle_look}")
        elif action == 3:  # Mover para frente
            self.angle_move = 135  # Ajuste do ângulo de movimento seguro
            self.bridge.send_command(f"M:{self.angle_move}")
        elif action == 4:  # Recuar e desviar de obstáculos
            self.angle_move = 45   # Ângulo inverso para desviar
            self.bridge.send_command(f"M:{self.angle_move}")
            # Centraliza o olhar também para procurar novas rotas
            self.angle_look = 90
            self.bridge.send_command(f"L:{self.angle_look}")
        elif action == 5:  # Fechar garra (Pegar)
            self.angle_grab = 45   # Exemplo de ângulo fechado
            self.bridge.send_command(f"G:{self.angle_grab}")
        elif action == 6:  # Abrir garra (Soltar)
            self.angle_grab = 135  # Exemplo de ângulo aberto
            self.bridge.send_command(f"G:{self.angle_grab}")

    def run_one_step(self):
        """Executa um passo completo do loop de controle autónomo e aprendizado por reforço."""
        # 1. Obtém leituras atuais dos sensores
        distance = self.bridge.get_distance()
        cx, cy, area, label = self.vision.detect_face_and_objects()

        # 2. Determina o estado discreto atual
        state = self.agent.get_state_key(distance, cx, cy, label)

        # 3. Escolhe a ação com base no estado (Epsilon-Greedy)
        action = self.agent.choose_action(state)

        # 4. Executa a ação fisicamente nos servos através do Arduino
        self.execute_action(action)

        # Aguarda brevemente para que a ação tenha efeito físico e o sensor perceba as mudanças
        time.sleep(0.5)

        # 5. Mede as novas condições do ambiente após a ação
        new_distance = self.bridge.get_distance()
        new_cx, new_cy, new_area, new_label = self.vision.detect_face_and_objects()
        new_state = self.agent.get_state_key(new_distance, new_cx, new_cy, new_label)

        # 6. Calcula a recompensa gerada pela ação executada
        reward = self.calculate_reward(action, distance, cx, cy, label)

        # 7. Atualiza os valores na Q-table usando o algoritmo Q-Learning
        self.agent.learn(state, action, reward, new_state)

        # Salva periodicamente para não perder progresso
        if random.random() < 0.1:  # 10% de chance a cada passo para reduzir escrita em disco
            self.agent.save_q_table()

        return state, action, reward, new_state

    def start_autonomous_loop(self):
        """Inicia a thread de controle autônomo contínuo."""
        self.running = True
        self.control_thread = threading.Thread(target=self._autonomous_loop, daemon=True)
        self.control_thread.start()
        print("[HumanoidRobot] Loop de controle autônomo iniciado com sucesso.")

    def _autonomous_loop(self):
        while self.running:
            try:
                self.run_one_step()
            except Exception as e:
                print(f"[HumanoidRobot] Erro no loop de controle: {e}")
            time.sleep(0.1)

    def stop(self):
        self.running = False
        self.agent.save_q_table()  # Força salvamento final da memória persistente
        self.bridge.close()
        self.vision.release()
        print("[HumanoidRobot] Todos os subsistemas do robô humanoide foram parados com segurança.")


if __name__ == "__main__":
    # Ponto de entrada amigável para testes interativos no terminal ou interface do Pydroid 3
    print("---------------------------------------------------------------")
    print("  Inicializando Controlador Geral do Robô Humanoide Autônomo   ")
    print("---------------------------------------------------------------")

    # Cria a instância do robô (pode-se passar a porta correta obtida via USB OTG no tablet, ex: /dev/ttyUSB0 ou similar)
    robot = AutonomousHumanoidRobot(port="/dev/ttyUSB0")
    robot.initialize_systems()

    # Inicia o controle autônomo
    robot.start_autonomous_loop()

    # Loop interativo simples de voz/diálogo na tela do tablet
    print("\nVocê pode conversar com o robô! Digite a mensagem abaixo (ou 'sair' para encerrar):")
    try:
        while True:
            msg = input("\nVocê: ")
            if msg.strip().lower() in ["sair", "exit", "quit"]:
                break
            # Obtém resposta inteligente do Gemini (com fallback local caso offline)
            resposta = robot.gemini.get_response(msg)
            print(f"Robô: {resposta}")
    except KeyboardInterrupt:
        pass
    finally:
        robot.stop()
        print("\nSessão encerrada.")
