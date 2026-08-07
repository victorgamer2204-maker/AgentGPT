#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
=============================================================================
Robô Humanoide Autônomo Geral - Sistema Principal de IA, Visão e Reinforço
=============================================================================
Este script implementa o cérebro autônomo do robô humanoide projetado para
rodar em Pydroid (Tablet Android conectado ao Arduino via cabo USB OTG) ou PC.

Capacidades Integradas:
1. Comunicação Serial com Arduino Nano (Envio de ações, leitura de distância).
2. Visão Computacional (OpenCV): Rastreamento de rosto/objetos ("Olha" e "Pega"),
   e detecção básica de obstáculos na tela.
3. IA de Aprendizado por Reforço (RL): Q-Learning simples para aprender a
   desviar de obstáculos e orientar a garra para segurar itens.
4. Voz e Interação: Speech-to-Text (reconhecimento de voz) e Text-to-Speech (falar),
   interagindo com a API Gemini do Google para raciocínio abstrato geral.
5. Memória Persistente: Armazenamento local da tabela Q, diálogos e logs de aprendizado.
=============================================================================
"""

import os
import sys
import time
import json
import random
import threading
import math

# Bibliotecas opcionais com fallbacks elegantes para rodar em qualquer ambiente
try:
    import serial
except ImportError:
    serial = None

try:
    import cv2
except ImportError:
    cv2 = None

# Gemini API setup helper
try:
    import google.generativeai as genai
except ImportError:
    genai = None

# Banco de dados persistente
DB_FILE = "robot_memory.json"

class HumanoidRobotBrain:
    def __init__(self):
        print("[Iniciando] Cérebro do Robô Humanoide Autônomo Inicializado...")
        self.running = True

        # Estado dos Servos (0-5)
        # 0: Neck Pan, 1: Neck Tilt, 2: Left Arm/Claw, 3: Right Arm/Claw, 4: Left Leg/Base, 5: Right Leg/Base
        self.servo_angles = [90, 90, 90, 90, 90, 90]

        # Telemetria do Arduino
        self.latest_distance = 999.0
        self.serial_conn = None
        self.serial_port = None

        # Configurações do Gemini
        self.gemini_api_key = os.environ.get("GEMINI_API_KEY", "")
        self.gemini_model = None

        # Memória Persistente do Robô
        self.memory = {
            "q_table": {},         # Tabela de aprendizado por reforço
            "total_episodes": 0,
            "learned_commands": {},
            "personality_notes": "Sou um robô humanoide geral e amigável. Aprendo com o tempo.",
            "conversation_history": []
        }

        self.load_memory()
        self.setup_gemini()
        self.find_and_connect_serial()

    # -------------------------------------------------------------------------
    # 1. COMUNICAÇÃO SERIAL (ARDUINO NANO INTERFACE)
    # -------------------------------------------------------------------------
    def find_and_connect_serial(self):
        """Tenta encontrar a porta serial do Arduino Nano em USB OTG ou PC."""
        if serial is None:
            print("[Serial] Biblioteca 'pyserial' não encontrada. Simulação ativada.")
            return

        # Portas comuns no Android (Pydroid / OTG) e PCs (Linux/Mac/Windows)
        potential_ports = [
            '/dev/ttyUSB0', '/dev/ttyUSB1', '/dev/ttyACM0', '/dev/ttyACM1',
            '/dev/rfcomm0', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7'
        ]

        for port in potential_ports:
            try:
                print(f"[Serial] Tentando conectar na porta: {port}")
                conn = serial.Serial(port, 115200, timeout=1.0)
                time.sleep(2)  # Aguarda reset do Arduino
                conn.write(b"PING\n")
                response = conn.readline().decode('utf-8', errors='ignore').strip()
                if "PONG" in response or "INFO" in response:
                    print(f"[Serial] Arduino conectado com sucesso em: {port}!")
                    self.serial_conn = conn
                    self.serial_port = port
                    # Inicia thread para leitura contínua de telemetria
                    threading.Thread(target=self.serial_reader_loop, daemon=True).start()
                    return
                conn.close()
            except Exception as e:
                pass

        print("[Serial] ATENÇÃO: Nenhum Arduino encontrado. Iniciando em MODO SIMULADO.")

    def serial_reader_loop(self):
        """Thread que lê continuamente mensagens do Arduino."""
        while self.running and self.serial_conn:
            try:
                if self.serial_conn.in_waiting > 0:
                    line = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                    if line.startswith("D:"):
                        # Telemetria do Sensor Ultrassônico (Distância em cm)
                        try:
                            self.latest_distance = float(line.split(":")[1])
                        except ValueError:
                            pass
                    elif line.startswith("OK:"):
                        # Confirmação de comando do Arduino
                        pass
                    elif line.startswith("INFO:"):
                        print(f"[Arduino-Info] {line}")
                    elif line.startswith("ERR:"):
                        print(f"[Arduino-Error] {line}")
            except Exception as e:
                print(f"[Serial] Erro na leitura serial: {e}")
                time.sleep(1)

    def send_servo_command(self, servo_idx, angle):
        """Envia o comando para ajustar o ângulo de um servo específico."""
        angle = max(0, min(180, int(angle))) # Garante limite seguro de 0 a 180
        self.servo_angles[servo_idx] = angle

        cmd = f"S{servo_idx}:{angle}\n"
        if self.serial_conn:
            try:
                self.serial_conn.write(cmd.encode('utf-8'))
            except Exception as e:
                print(f"[Serial] Falha ao enviar comando de servo {servo_idx}: {e}")
        else:
            # Modo simulado
            pass

    def send_multi_servo_command(self, angles):
        """Envia o comando para ajustar múltiplos servos simultaneamente."""
        for i in range(min(len(angles), 6)):
            self.servo_angles[i] = max(0, min(180, int(angles[i])))

        cmd = "M:" + ",".join(str(self.servo_angles[i]) for i in range(6)) + "\n"
        if self.serial_conn:
            try:
                self.serial_conn.write(cmd.encode('utf-8'))
            except Exception as e:
                print(f"[Serial] Falha ao enviar comando multi-servo: {e}")
        else:
            # Modo simulado
            pass

    # -------------------------------------------------------------------------
    # 2. MEMÓRIA PERSISTENTE
    # -------------------------------------------------------------------------
    def load_memory(self):
        """Carrega o arquivo JSON com a memória acumulada do robô."""
        if os.path.exists(DB_FILE):
            try:
                with open(DB_FILE, 'r', encoding='utf-8') as f:
                    saved_memory = json.load(f)
                    # Atualiza dicionário de memória
                    self.memory.update(saved_memory)
                print(f"[Memória] Memória carregada com sucesso do arquivo {DB_FILE}!")
            except Exception as e:
                print(f"[Memória] Erro ao ler a memória: {e}. Inicializando nova memória.")
        else:
            print("[Memória] Arquivo de memória persistente não encontrado. Criando um novo.")
            self.save_memory()

    def save_memory(self):
        """Salva o estado atual do cérebro em um arquivo JSON persistente."""
        try:
            with open(DB_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.memory, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"[Memória] Erro ao salvar memória localmente: {e}")

    def add_to_history(self, speaker, text):
        """Mantém histórico de conversação para alimentar o contexto do robô."""
        self.memory["conversation_history"].append({"speaker": speaker, "text": text, "timestamp": time.time()})
        # Mantém histórico nos últimos 30 diálogos para economizar tokens
        if len(self.memory["conversation_history"]) > 30:
            self.memory["conversation_history"].pop(0)
        self.save_memory()

    # -------------------------------------------------------------------------
    # 3. CONFIGURAÇÃO DA API GEMINI (INTELIGÊNCIA GERAL / VOZ)
    # -------------------------------------------------------------------------
    def setup_gemini(self):
        """Configura o cliente Gemini do Google."""
        if genai is None:
            print("[Gemini] SDK google-generativeai não instalado. Usando inteligência básica local.")
            return

        if not self.gemini_api_key:
            print("[Gemini] API Key do Gemini não configurada em GEMINI_API_KEY. Inteligência básica ativada.")
            return

        try:
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model = genai.GenerativeModel("gemini-1.5-flash")
            print("[Gemini] Conectado à API do Gemini com sucesso!")
        except Exception as e:
            print(f"[Gemini] Erro de autenticação/inicialização da API: {e}")

    def query_gemini(self, prompt):
        """Envia um prompt para o Gemini respondendo com o tom de voz do robô humanoide."""
        if not self.gemini_model:
            # Fallback amigável local se a API não estiver conectada
            responses = [
                "Estou processando dados do meu ambiente.",
                "Posso ouvir você claramente, como posso ajudar no nosso aprendizado?",
                "Meus servomotores estão prontos para agir!",
                "Estou monitorando meus sensores. Distância atual detectada: " + str(self.latest_distance) + " centímetros.",
                "A memória persistente está ativa e aprendendo."
            ]
            return random.choice(responses)

        system_instruction = (
            "Você é o cérebro autônomo de um robô humanoide construído com Arduino Nano e Pydroid. "
            f"Seus servos estão nas seguintes posições atuais: {self.servo_angles}. "
            f"Sensor de proximidade ultrassônico lê atualmente: {self.latest_distance} cm. "
            "Suas principais capacidades são: PEGAR coisas com as garras, DESVIAR de obstáculos e OLHAR ao redor. "
            "Responda de forma concisa, inteligente e amigável em português."
        )

        full_prompt = f"{system_instruction}\n\nHistórico Recente:\n"
        for msg in self.memory["conversation_history"][-5:]:
            full_prompt += f"{msg['speaker']}: {msg['text']}\n"

        full_prompt += f"Usuário: {prompt}\nRobô:"

        try:
            response = self.gemini_model.generate_content(full_prompt)
            return response.text.strip()
        except Exception as e:
            return f"Desculpe, ocorreu um erro de conexão com meu módulo de IA: {e}"

    # -------------------------------------------------------------------------
    # 4. CAPACIDADES DE VOZ INTERATIVA (STT & TTS)
    # -------------------------------------------------------------------------
    def speak(self, text):
        """Converte texto em fala usando ferramentas integradas ou Pydroid/Android."""
        print(f"[Robô Falando]: {text}")
        self.add_to_history("Robô", text)

        # Tentativa de TTS nativo do sistema
        # Se rodar no Android/Pydroid via termux-speech-to-text / Android API
        # Caso contrário, fallback simples usando espeak no Linux ou SAPI5 no Windows
        if sys.platform.startswith('linux'):
            # Se for no Android via Termux/Pydroid, podemos chamar termux-tts-speak
            os.system(f"termux-tts-speak '{text}' > /dev/null 2>&1 || espeak -v pt-br '{text}' > /dev/null 2>&1 || true")
        elif sys.platform == 'win32':
            # Comando simples Windows PowerShell
            os.system(f'PowerShell -Command "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak(\'{text}\')" > NUL 2>&1')

    def listen_and_interact(self):
        """Interface simples de escuta. No console, simula entrada ou captura se disponível."""
        print("\n=== SISTEMA DE INTERAÇÃO POR VOZ ATIVO ===")
        print("Digite sua mensagem para conversar com o robô humanoide (ou diga algo se configurado):")

        while self.running:
            try:
                user_input = input("\nVocê: ")
                if not user_input.strip():
                    continue
                if user_input.lower() in ["sair", "exit", "quit"]:
                    self.running = False
                    break

                self.add_to_history("Usuário", user_input)

                # Resposta inteligente via Gemini / Fallback
                reply = self.query_gemini(user_input)
                self.speak(reply)

                # Executa ações com base nas intenções detectadas pelo texto do usuário
                self.parse_and_execute_actions(user_input)
            except KeyboardInterrupt:
                self.running = False
                break
            except Exception as e:
                print(f"[Interação] Erro inesperado: {e}")

    def parse_and_execute_actions(self, text):
        """Interpreta comandos textuais para acionar capacidades físicas."""
        text_lower = text.lower()
        if "olha" in text_lower or "olhar" in text_lower:
            self.speak("Olhando ao redor para explorar.")
            self.action_look_around()
        elif "pega" in text_lower or "pegar" in text_lower:
            self.speak("Iniciando rotina de agarrar objetos com garra.")
            self.action_grab()
        elif "desvia" in text_lower or "desviar" in text_lower:
            self.speak("Executando manobra para desviar de qualquer obstáculo à frente.")
            self.action_avoid_obstacle()
        elif "frente" in text_lower or "andar" in text_lower:
            self.speak("Movimentando-me para a frente.")
            self.send_multi_servo_command([90, 90, 90, 90, 120, 60]) # Exemplo de marcha

    # -------------------------------------------------------------------------
    # 5. MANOBRAS FÍSICAS EXPLICITAS (CAPACIDADES DIRETAS)
    # -------------------------------------------------------------------------
    def action_look_around(self):
        """Molda o pescoço do robô para olhar em várias direções."""
        print("[Ação] Iniciando Rotação de Olhar...")
        angles_pan = [30, 90, 150, 90]
        angles_tilt = [70, 90, 110, 90]

        for pan in angles_pan:
            self.send_servo_command(0, pan) # Servo 0 = Pan
            time.sleep(0.5)
            for tilt in angles_tilt:
                self.send_servo_command(1, tilt) # Servo 1 = Tilt
                time.sleep(0.3)

    def action_grab(self):
        """Rotina para aproximar garra, fechar e levantar."""
        print("[Ação] Rotina de garra iniciada...")
        # Abre garras (Servo 2 e 3)
        self.send_servo_command(2, 45)
        self.send_servo_command(3, 45)
        time.sleep(1)
        # Fecha garras
        self.send_servo_command(2, 135)
        self.send_servo_command(3, 135)
        time.sleep(1)
        # Eleva o braço/ombro de volta para posição neutra
        self.send_servo_command(2, 90)
        self.send_servo_command(3, 90)

    def action_avoid_obstacle(self):
        """Manobra para afastar o robô se houver perigo detectado."""
        print("[Ação] Desviando de obstáculo detectado!")
        # Recua pernas/articuladores direcionais (Servo 4 e 5)
        self.send_multi_servo_command([90, 90, 90, 90, 45, 135])
        time.sleep(1.2)
        # Gira para a direita para mudar rota
        self.send_multi_servo_command([90, 90, 90, 90, 135, 135])
        time.sleep(1.0)
        # Restabelece postura estável de repouso
        self.send_multi_servo_command([90, 90, 90, 90, 90, 90])

    # -------------------------------------------------------------------------
    # 6. APRENDIZADO POR REFORÇO (RL / Q-LEARNING)
    # -------------------------------------------------------------------------
    # O robô aprende de forma contínua a melhor ação física com base nos feedbacks
    # dos sensores. Exemplo: aprender qual ângulo das rodas/pernas evita colisões.
    # Estados possíveis: Distância Lida (Muito Perto < 15, Próximo 15-40, Seguro > 40)
    # Ações possíveis: 0 (Avançar), 1 (Girar Esquerda), 2 (Girar Direita), 3 (Recuar)
    # -------------------------------------------------------------------------
    def get_rl_state(self):
        """Classifica a telemetria do robô em estados discretos para o Q-Learning."""
        d = self.latest_distance
        if d < 15.0:
            return "PERTO"
        elif d < 40.0:
            return "PROXIMO"
        else:
            return "SEGURO"

    def rl_step(self, alpha=0.1, gamma=0.9, epsilon=0.2):
        """Executa um ciclo único de aprendizado por reforço baseando-se no sensor."""
        state = self.get_rl_state()
        q_table = self.memory["q_table"]

        # Inicializa o estado se for inédito
        if state not in q_table:
            q_table[state] = [0.0, 0.0, 0.0, 0.0] # 4 ações possíveis

        # Política Epsilon-Greedy
        if random.random() < epsilon:
            action = random.randint(0, 3)
        else:
            action = q_table[state].index(max(q_table[state]))

        # Executa a ação fisicamente nos servomotores direcionais (Servo 4 e 5)
        if action == 0: # Avançar
            self.send_multi_servo_command([90, 90, 90, 90, 120, 60])
        elif action == 1: # Girar Esquerda
            self.send_multi_servo_command([90, 90, 90, 90, 60, 60])
        elif action == 2: # Girar Direita
            self.send_multi_servo_command([90, 90, 90, 90, 120, 120])
        elif action == 3: # Recuar
            self.send_multi_servo_command([90, 90, 90, 90, 60, 120])

        # Aguarda movimento ocorrer
        time.sleep(0.8)

        # Mede novo estado e calcula recompensa (Reward)
        new_state = self.get_rl_state()
        if new_state not in q_table:
            q_table[new_state] = [0.0, 0.0, 0.0, 0.0]

        # Recompensa baseada em distância segura
        if new_state == "PERTO":
            reward = -20.0 # Punição severa (colisão iminente)
        elif new_state == "PROXIMO":
            reward = -2.0
        else:
            # Recompensa positiva por manter-se seguro
            if action == 0:
                reward = 15.0 # Premiar o avanço seguro
            else:
                reward = 5.0 # Manobras de escape são neutras/boas

        # Atualização Bellman Optimality do Q-Table
        old_value = q_table[state][action]
        next_max = max(q_table[new_state])

        # Q(s, a) = Q(s, a) + alpha * [Reward + gamma * max Q(s', a') - Q(s, a)]
        new_value = old_value + alpha * (reward + gamma * next_max - old_value)
        q_table[state][action] = round(new_value, 3)

        # Salva o progresso na persistência
        self.memory["total_episodes"] += 1
        if self.memory["total_episodes"] % 10 == 0:
            self.save_memory()
            print(f"[Reinforcement Learning] Episódio {self.memory['total_episodes']} completado. Q-table atualizada!")

    # -------------------------------------------------------------------------
    # 7. VISÃO COMPUTACIONAL (OPENCV INTERFACE)
    # -------------------------------------------------------------------------
    def run_computer_vision_loop(self):
        """Detecta rostos/objetos na câmera do tablet e ajusta o pescoço para seguir (Olhar)."""
        if cv2 is None:
            print("[Visão] OpenCV não disponível no sistema. Ignorando visão de rastreamento.")
            return

        # Abre a câmera nativa do Tablet/PC
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("[Visão] Erro: Não foi possível acessar a câmera do dispositivo.")
            return

        print("[Visão] Câmera ativada. Iniciando rastreamento de rostos e desvios visuais.")

        # Carrega classificador clássico de rostos de face do OpenCV (HaarCascade)
        face_cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        face_cascade = cv2.CascadeClassifier(face_cascade_path)

        while self.running and cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            # Inverte horizontalmente para efeito de espelho amigável na tela
            frame = cv2.flip(frame, 1)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(50, 50))

            frame_height, frame_width, _ = frame.shape
            center_x, center_y = frame_width // 2, frame_height // 2

            for (x, y, w, h) in faces:
                # Desenha quadrado no rosto detectado
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

                # Centro do rosto detectado
                face_center_x = x + w // 2
                face_center_y = y + h // 2

                # Desvios em relação ao centro da tela
                diff_x = face_center_x - center_x
                diff_y = face_center_y - center_y

                # Malha de controle simples para mover pescoço (Servo 0 - Pan, Servo 1 - Tilt)
                # Se o rosto estiver à direita, move pan para direita, etc.
                if abs(diff_x) > 30:
                    new_pan = self.servo_angles[0] - (diff_x // 15)
                    self.send_servo_command(0, new_pan)

                if abs(diff_y) > 30:
                    new_tilt = self.servo_angles[1] + (diff_y // 15) # Ajusta sinal conforme montagem
                    self.send_servo_command(1, new_tilt)

                break # Rastreia apenas um rosto de cada vez para simplicidade

            # Desenha as informações no feed de vídeo do tablet ("cara do robô")
            cv2.putText(frame, f"Distancia HC-SR04: {self.latest_distance} cm", (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(frame, f"Servos: {self.servo_angles}", (15, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            # Exibe o feed na tela do Tablet
            cv2.imshow("Robot AI Face Screen", frame)

            # Atalho de segurança na tela: Pressione 'q' para sair
            if cv2.waitKey(1) & 0xFF == ord('q'):
                self.running = False
                break

        cap.release()
        cv2.destroyAllWindows()

    # -------------------------------------------------------------------------
    # 8. LOOP PRINCIPAL DE AUTONOMIA GERAL
    # -------------------------------------------------------------------------
    def run_autonomy_loop(self):
        """Processamento contínuo em segundo plano para o aprendizado por reforço e vigilância."""
        print("[Autonomia] Loop de tomada de decisões autônomas ativado!")
        while self.running:
            # Se o obstáculo estiver muito perto, aciona rotina de desvio imediata
            if self.latest_distance < 15.0:
                print("[Alerta] Obstáculo detectado via hardware ultrassônico! Desviando...")
                self.action_avoid_obstacle()
            else:
                # Caso contrário, executa ciclos de aprendizado contínuo para calibrar as melhores rotas
                self.rl_step()

            time.sleep(1.0) # Ciclos de tomada de decisão a cada 1 segundo

    def start(self):
        """Inicia todas as threads concorrentes do robô."""
        # 1. Thread de Visão Computacional (OpenCV)
        threading.Thread(target=self.run_computer_vision_loop, daemon=True).start()

        # 2. Thread de Tomada de Decisão Autônoma & RL
        threading.Thread(target=self.run_autonomy_loop, daemon=True).start()

        # 3. Interação principal na thread principal (Voz e Chatbot)
        self.speak("Olá! Meu cérebro humanoide inteligente está ativado e pronto para aprender com você.")
        self.listen_and_interact()

        # Ao encerrar a interação principal
        self.running = False
        print("[Finalizando] Salvando dados finais de aprendizado e memória...")
        self.save_memory()
        if self.serial_conn:
            self.serial_conn.close()
        print("[Encerrado] Sistema desligado com segurança.")

if __name__ == "__main__":
    robot = HumanoidRobotBrain()
    robot.start()
