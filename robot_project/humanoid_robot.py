import os
import json
import random
import time
import sys
import threading

# Bibliotecas recomendadas para rodar no Pydroid 3 (Android) / PC antigo
try:
    import numpy as np
except ImportError:
    # Fallback caso numpy não esteja instalado inicialmente
    np = None

try:
    import cv2
except ImportError:
    cv2 = None


# Classe de Aprendizado por Reforço (Q-Learning) para Decisões de Movimento e Desvio
class QLearningController:
    def __init__(self, actions, alpha=0.1, gamma=0.9, epsilon=0.2, q_table_path="q_table.json"):
        """
        Controle de aprendizado por reforço para tomada de decisões autônomas.
        Estado é definido por: (Obstáculo_Detectado, Face_Detectada)
        Obstáculo_Detectado: 'LONGE', 'PERTO', 'MUITO_PERTO'
        Face_Detectada: 'NAO', 'ESQUERDA', 'CENTRO', 'DIREITA'
        """
        self.actions = actions
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.q_table_path = q_table_path
        self.q_table = {}
        self.load_q_table()

    def load_q_table(self):
        if os.path.exists(self.q_table_path):
            try:
                with open(self.q_table_path, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
            except Exception as e:
                print(f"[RL] Erro ao carregar q_table.json: {e}. Inicializando tabela vazia.")
                self.q_table = {}
        else:
            self.q_table = {}

    def save_q_table(self):
        try:
            with open(self.q_table_path, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[RL] Erro ao salvar q_table.json: {e}")

    def _get_state_key(self, obstacle_state, face_state):
        return f"{obstacle_state}_{face_state}"

    def get_q_values(self, state_key):
        if state_key not in self.q_table:
            # Inicializa valores Q zerados para todas as ações possíveis do estado
            self.q_table[state_key] = {act: 0.0 for act in self.actions}
        return self.q_table[state_key]

    def choose_action(self, obstacle_state, face_state):
        state_key = self._get_state_key(obstacle_state, face_state)
        q_vals = self.get_q_values(state_key)

        # Política epsilon-greedy para exploração vs. aproveitamento
        if random.random() < self.epsilon:
            return random.choice(self.actions)
        else:
            # Seleciona a ação com maior valor Q (com desempate aleatório)
            max_val = max(q_vals.values())
            best_actions = [act for act, val in q_vals.items() if val == max_val]
            return random.choice(best_actions)

    def learn(self, state_ob_old, state_face_old, action, reward, state_ob_new, state_face_new):
        old_key = self._get_state_key(state_ob_old, state_face_old)
        new_key = self._get_state_key(state_ob_new, state_face_new)

        old_q = self.get_q_values(old_key)[action]
        new_max_q = max(self.get_q_values(new_key).values())

        # Equação clássica do Q-learning
        td_target = reward + self.gamma * new_max_q
        self.q_table[old_key][action] = old_q + self.alpha * (td_target - old_q)
        self.save_q_table()


# Interface Simulada / Real de Comunicação Serial (Suporta USB OTG no Android)
class RobotSerialInterface:
    def __init__(self, port="/dev/ttyUSB0", baudrate=115200, mock=True):
        self.port = port
        self.baudrate = baudrate
        self.mock = mock
        self.serial_conn = None
        self.last_distance = 999  # Estado inicial livre
        self.running = False
        self.thread = None

    def connect(self):
        if self.mock:
            print(f"[Serial] Modo Simulador ativado (Sem conexão serial física).")
            return True
        try:
            import serial
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1)
            self.running = True
            self.thread = threading.Thread(target=self._read_loop, daemon=True)
            self.thread.start()
            print(f"[Serial] Conectado com sucesso na porta {self.port}!")
            return True
        except Exception as e:
            print(f"[Serial] Erro ao conectar na porta {self.port}: {e}. Ativando modo simulado.")
            self.mock = True
            return True

    def _read_loop(self):
        while self.running and self.serial_conn and self.serial_conn.is_open:
            try:
                line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                if line.startswith("D:"):
                    dist_str = line.split(":")[1]
                    try:
                        self.last_distance = int(dist_str)
                    except ValueError:
                        pass
                elif line.startswith("ACK:"):
                    print(f"[Serial Arduino] Confirmação recebida: {line}")
            except Exception as e:
                print(f"[Serial] Erro na leitura serial: {e}")
                break

    def send_servo_angle(self, servo_idx, angle):
        cmd = f"S,{servo_idx},{angle}\n"
        if self.mock:
            # Imprime para simulação visual
            print(f"[Serial MOCK] Enviando para Servo {servo_idx} o ângulo {angle}°")
            return
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(cmd.encode('utf-8'))
            except Exception as e:
                print(f"[Serial] Falha ao enviar comando para o Arduino: {e}")

    def get_distance(self):
        if self.mock:
            # Em modo simulado, retorna distância aleatória razoável ou obstáculo ocasional
            if random.random() < 0.15:
                self.last_distance = random.randint(5, 25)
            else:
                self.last_distance = random.randint(40, 200)
        return self.last_distance

    def close(self):
        self.running = False
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()


# Controlador Principal do Robô Humanoide
class HumanoidRobot:
    def __init__(self, serial_port="/dev/ttyUSB0", gemini_api_key=None, mock_serial=True):
        self.serial = RobotSerialInterface(port=serial_port, mock=mock_serial)

        # Ações do robô:
        # 'FRENTE': anda para frente
        # 'RE': desvia dando ré
        # 'OLHAR_ESQ': gira a cabeça (Servo 0) para a esquerda
        # 'OLHAR_DIR': gira a cabeça (Servo 0) para a direita
        # 'PE_ESQ': aciona perna esquerda para girar
        # 'PE_DIR': aciona perna direita para girar
        self.actions = ['FRENTE', 'RE', 'OLHAR_ESQ', 'OLHAR_DIR', 'PE_ESQ', 'PE_DIR']
        self.rl = QLearningController(actions=self.actions)

        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY")
        self.current_servo_angles = [90] * 6  # Inicialização com todos em 90 graus
        self.camera = None

    def initialize(self):
        self.serial.connect()
        self.setup_camera()

    def setup_camera(self):
        if cv2 is None:
            print("[Visão] OpenCV não está instalado ou disponível. Visão computacional indisponível.")
            return
        # Inicializa câmera do tablet ou webcam (Pydroid usa camera index 0 ou 1)
        try:
            self.camera = cv2.VideoCapture(0)
            if not self.camera.isOpened():
                print("[Visão] Não foi possível abrir a câmera 0. Tentando câmera 1.")
                self.camera = cv2.VideoCapture(1)
        except Exception as e:
            print(f"[Visão] Falha ao inicializar OpenCV VideoCapture: {e}")

    def detect_face(self):
        """
        Retorna o estado de detecção da face ('NAO', 'ESQUERDA', 'CENTRO', 'DIREITA')
        e a coordenada x central da face se detectada.
        """
        if cv2 is None or self.camera is None or not self.camera.isOpened():
            # Mock de visão se OpenCV não estiver funcional no ambiente
            if random.random() < 0.3:
                return random.choice(['ESQUERDA', 'CENTRO', 'DIREITA']), random.randint(100, 540)
            return 'NAO', -1

        ret, frame = self.camera.read()
        if not ret:
            return 'NAO', -1

        # Conversão em tons de cinza para processamento rápido
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Carrega classificador Haar cascade padrão do OpenCV para detecção de rostos
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5, minSize=(30, 30))

        if len(faces) == 0:
            return 'NAO', -1

        # Pega a primeira face detectada
        (x, y, w, h) = faces[0]
        face_center_x = x + w // 2
        frame_width = frame.shape[1]

        # Divide a tela em 3 regiões para determinar onde o usuário está posicionado
        left_boundary = frame_width / 3
        right_boundary = (frame_width / 3) * 2

        if face_center_x < left_boundary:
            return 'ESQUERDA', face_center_x
        elif face_center_x > right_boundary:
            return 'DIREITA', face_center_x
        else:
            return 'CENTRO', face_center_x

    def get_obstacle_state(self):
        dist = self.serial.get_distance()
        if dist < 15:
            return 'MUITO_PERTO'
        elif dist < 40:
            return 'PERTO'
        else:
            return 'LONGE'

    def interact_with_gemini(self, user_text):
        """
        Gera respostas inteligentes interativas usando a API oficial do Gemini.
        """
        if not self.gemini_api_key:
            return f"[Gemini] (Chave API ausente) Respondendo localmente: Sou um robô autônomo, você disse '{user_text}'. Configure a GEMINI_API_KEY para me dar uma mente completa!"

        try:
            # Integração oficial utilizando requests simples para manter compatibilidade no Pydroid sem instalar pacotes complexos
            import requests
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.gemini_api_key}"
            headers = {'Content-Type': 'application/json'}

            prompt = (
                f"Você é a mente de um robô humanoide amigável e autônomo de inteligência geral baseado em Pydroid 3 e Arduino Nano. "
                f"Responda ao usuário com personalidade e humor de forma breve (máximo 2 parágrafos). "
                f"Entrada do usuário: {user_text}"
            )

            data = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt}
                        ]
                    }
                ]
            }

            response = requests.post(url, headers=headers, json=data, timeout=10)
            if response.status_code == 200:
                res_json = response.json()
                return res_json['candidates'][0]['content']['parts'][0]['text']
            else:
                return f"[Gemini] Erro de API (HTTP {response.status_code}): {response.text}"
        except Exception as e:
            return f"[Gemini] Falha ao comunicar com Gemini: {e}"

    def speak(self, text):
        """
        Emite voz interativa. No Pydroid 3, podemos invocar o motor de Text-to-Speech do Android
        via termux-tts ou usando a biblioteca python androidhelper/gTTS/pyttsx3 se disponíveis.
        Como fallback, imprime em tela de forma limpa.
        """
        print(f"[Robô Fala]: {text}")
        try:
            # Tenta utilizar androidhelper (SL4A) do Pydroid/QPython para falar nativamente no Tablet Android
            import androidhelper
            droid = androidhelper.Android()
            droid.ttsSpeak(text)
        except Exception:
            try:
                # Fallback secundário usando pyttsx3 caso esteja rodando num PC ou ambiente configurado
                import pyttsx3
                engine = pyttsx3.init()
                engine.say(text)
                engine.runAndWait()
            except Exception:
                pass

    def execute_physical_action(self, action):
        """
        Envia os comandos correspondentes aos servomotores do Arduino para realizar as ações físicas.
        """
        # Servo 0: Cabeça (Yaw), Servo 1: Cabeça (Pitch), Servo 2: Braço Esquerdo, Servo 3: Braço Direito, Servos 4 e 5: Pernas
        if action == 'OLHAR_ESQ':
            self.current_servo_angles[0] = min(180, self.current_servo_angles[0] + 30)
            self.serial.send_servo_angle(0, self.current_servo_angles[0])
        elif action == 'OLHAR_DIR':
            self.current_servo_angles[0] = max(0, self.current_servo_angles[0] - 30)
            self.serial.send_servo_angle(0, self.current_servo_angles[0])
        elif action == 'FRENTE':
            # Movimenta braços e pernas de forma coordenada para simular passos para frente
            self.serial.send_servo_angle(2, 70)  # Braço esq
            self.serial.send_servo_angle(3, 110) # Braço dir
            self.serial.send_servo_angle(4, 110) # Perna esq
            self.serial.send_servo_angle(5, 70)  # Perna dir
            time.sleep(0.3)
            self.serial.send_servo_angle(4, 90)
            self.serial.send_servo_angle(5, 90)
        elif action == 'RE':
            # Movimento inverso para afastar do obstáculo
            self.serial.send_servo_angle(2, 110)
            self.serial.send_servo_angle(3, 70)
            self.serial.send_servo_angle(4, 70)
            self.serial.send_servo_angle(5, 110)
            time.sleep(0.4)
            self.serial.send_servo_angle(4, 90)
            self.serial.send_servo_angle(5, 90)
        elif action == 'PE_ESQ':
            # Inclina corpo e rotaciona perna esquerda para fazer uma curva leve
            self.serial.send_servo_angle(4, 120)
            time.sleep(0.2)
            self.serial.send_servo_angle(4, 90)
        elif action == 'PE_DIR':
            # Inclina corpo e rotaciona perna direita para fazer uma curva leve
            self.serial.send_servo_angle(5, 60)
            time.sleep(0.2)
            self.serial.send_servo_angle(5, 90)

    def calculate_reward(self, action, obstacle_before, obstacle_after, face_before, face_after):
        """
        Determina o reforço positivo ou negativo com base nas interações com o ambiente:
        - Penalidade alta se colidir (ficar 'MUITO_PERTO' de obstáculo).
        - Recompensa por desviar e ficar 'LONGE' de obstáculos.
        - Recompensa por manter ou alinhar o olhar centralizado com a face do usuário.
        """
        reward = 0

        # Penalizações de colisão / proximidade
        if obstacle_after == 'MUITO_PERTO':
            reward -= 15
        elif obstacle_after == 'PERTO' and action == 'FRENTE':
            reward -= 5

        # Recompensas de desvio bem-sucedido
        if obstacle_before == 'PERTO' and obstacle_after == 'LONGE' and action in ['RE', 'PE_ESQ', 'PE_DIR']:
            reward += 10
        elif obstacle_before == 'MUITO_PERTO' and obstacle_after in ['PERTO', 'LONGE'] and action in ['RE', 'PE_ESQ', 'PE_DIR']:
            reward += 20

        # Alinhamento da cabeça com a face do usuário
        if face_after == 'CENTRO':
            reward += 12
            if face_before in ['ESQUERDA', 'DIREITA']:
                reward += 15

        # Evitar movimentos repetitivos e ociosidade desnecessária
        if action == 'FRENTE' and obstacle_after == 'LONGE':
            reward += 5

        return reward

    def run_one_iteration(self):
        """
        Roda uma única iteração do ciclo de aprendizado e percepção física do robô.
        """
        # 1. Percepção do estado inicial
        ob_state_before = self.get_obstacle_state()
        face_state_before, _ = self.detect_face()

        # 2. Escolha da ação usando política do Q-learning
        action = self.rl.choose_action(ob_state_before, face_state_before)
        print(f"[Ciclo Autônomo] Estado Atual: Obstáculo={ob_state_before}, Face={face_state_before} -> Ação Escolhida: {action}")

        # 3. Execução física
        self.execute_physical_action(action)
        time.sleep(0.2)  # Sincronização e tempo de resposta física dos motores

        # 4. Percepção do estado resultante
        ob_state_after = self.get_obstacle_state()
        face_state_after, _ = self.detect_face()

        # 5. Cálculo do reforço (recompensa)
        reward = self.calculate_reward(action, ob_state_before, ob_state_after, face_state_before, face_state_after)
        print(f"[Ciclo Autônomo] Nova Percepção: Obstáculo={ob_state_after}, Face={face_state_after} -> Recompensa: {reward}")

        # 6. Atualização do conhecimento persistente
        self.rl.learn(
            ob_state_before, face_state_before,
            action, reward,
            ob_state_after, face_state_after
        )

    def shutdown(self):
        self.serial.close()
        if self.camera is not None and self.camera.isOpened():
            self.camera.release()
        print("[Robô] Sistema desligado com sucesso.")


# Menu de Controle Manual Interativo e Interface de Configuração (Tela do Tablet)
def interactive_menu(robot):
    print("\n" + "="*50)
    print("      INTERFACE INTERATIVA DO ROBÔ HUMANOIDE AMIGÁVEL")
    print("="*50)
    print("Use este menu no seu tablet ou teclado para interagir:")
    print("1. Iniciar Ciclo de Autonomia e Aprendizado (Reinforcement Learning)")
    print("2. Conversar por Voz com a Mente do Robô (Gemini API)")
    print("3. Testar Movimento Manual de Servo")
    print("4. Ver Tabela Q Aprendida")
    print("5. Sair")
    print("="*50)

    while True:
        try:
            choice = input("\nEscolha uma opção (1-5): ").strip()
            if choice == '1':
                print("[Menu] Iniciando modo autônomo. Pressione Ctrl+C para voltar ao menu.")
                iterations = 5
                for i in range(iterations):
                    print(f"\n--- Iteração {i+1} de {iterations} ---")
                    robot.run_one_iteration()
                    time.sleep(1)
            elif choice == '2':
                user_text = input("Você diz: ").strip()
                if user_text:
                    resposta = robot.interact_with_gemini(user_text)
                    robot.speak(resposta)
            elif choice == '3':
                servo_idx_str = input("Índice do Servo (0-5): ").strip()
                angle_str = input("Ângulo (0-180): ").strip()
                try:
                    idx = int(servo_idx_str)
                    angle = int(angle_str)
                    robot.serial.send_servo_angle(idx, angle)
                except ValueError:
                    print("Valores de entrada inválidos.")
            elif choice == '4':
                print(json.dumps(robot.rl.q_table, indent=4, ensure_ascii=False))
            elif choice == '5':
                break
            else:
                print("Opção inválida.")
        except KeyboardInterrupt:
            print("\nVoltando ao menu principal.")
        except Exception as e:
            print(f"Erro no menu: {e}")


if __name__ == "__main__":
    # Permite passar a chave da API do Gemini ou usar porta real do Arduino via linha de comando
    gemini_key = os.environ.get("GEMINI_API_KEY", None)

    print("Iniciando o Robô Humanoide Autônomo...")
    # Por padrão tentamos conexão física (mock_serial=False), com fallback automático para simulação se falhar
    robot = HumanoidRobot(gemini_api_key=gemini_key, mock_serial=False)
    robot.initialize()

    try:
        interactive_menu(robot)
    finally:
        robot.shutdown()
