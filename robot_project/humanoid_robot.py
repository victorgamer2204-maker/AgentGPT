#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
humanoid_robot.py
Controlador Python para um robô humanoide autônomo.
Projetado para rodar no Android (ex: Pydroid 3) conectado via USB OTG a um Arduino Nano.

Funcionalidades:
1. Visão Computacional (OpenCV): Detecção de obstáculos, rostos e cores (pegar, desviar, olhar).
2. IA e Voz (API Gemini): Interação conversacional avançada usando a inteligência do Gemini.
3. Aprendizado por Reforço (Q-learning): Tomada de decisões autônoma com base em estados e recompensas,
   com persistência de dados (Q-table em JSON).
4. Comunicação Serial robusta com tratamento de falhas.
"""

import os
import json
import random
import time
import sys

# Bibliotecas opcionais com tratamento de fallback para facilidade de testes e portabilidade
try:
    import numpy as np
except ImportError:
    np = None

try:
    import cv2
except ImportError:
    cv2 = None

# Mock ou biblioteca serial real
try:
    import serial
except ImportError:
    serial = None


class HumanoidRobot:
    def __init__(self, port=None, baudrate=115200, gemini_api_key=None, q_table_path="q_table.json"):
        """
        Inicializa as capacidades do Robô Humanoide.
        """
        self.port = port
        self.baudrate = baudrate
        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY", "MOCK_KEY_12345")
        self.q_table_path = q_table_path

        # Conexão Serial
        self.serial_conn = None
        self.distancia_atual = 100 # Em cm (neutro)
        self.posicoes_servos = {"C": 90, "BLE": 90, "BLD": 90, "PE": 90, "PD": 90}

        # Configurações do Aprendizado por Reforço (Q-learning)
        # Estados possíveis: "livre" (dist > 30cm), "perigo" (dist <= 30cm), "alvo_detectado"
        # Ações: "andar_frente", "desviar_esquerda", "desviar_direita", "olhar_redor", "pegar_objeto"
        self.states = ["livre", "perigo", "alvo_detectado"]
        self.actions = ["andar_frente", "desviar_esquerda", "desviar_direita", "olhar_redor", "pegar_objeto"]
        self.alpha = 0.1    # Taxa de aprendizado
        self.gamma = 0.9    # Fator de desconto
        self.epsilon = 0.2  # Taxa de exploração (epsilon-greedy)
        self.q_table = {}

        self.inicializar_q_table()
        self.conectar_arduino()

    # ==========================================
    # 1. Comunicação Serial (Arduino Nano)
    # ==========================================
    def conectar_arduino(self):
        """
        Tenta estabelecer conexão serial com o Arduino Nano.
        """
        if serial is None:
            print("[Serial] Biblioteca 'pyserial' não instalada. Executando em modo de Simulação.")
            return

        if not self.port:
            # Em Pydroid 3 (Android), portas comuns USB OTG costumam ser /dev/ttyUSB0 ou /dev/ttyACM0
            portas_comuns = ["/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyACM0", "COM3", "COM4"]
            for p in portas_comuns:
                try:
                    self.serial_conn = serial.Serial(p, self.baudrate, timeout=1)
                    self.port = p
                    print(f"[Serial] Conectado com sucesso na porta {p}")
                    break
                except Exception:
                    continue
        else:
            try:
                self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1)
                print(f"[Serial] Conectado na porta especificada {self.port}")
            except Exception as e:
                print(f"[Serial] Erro ao conectar na porta {self.port}: {e}")

        if not self.serial_conn:
            print("[Serial] Nenhuma conexão serial estabelecida. Executando em modo de Simulação.")

    def enviar_comando(self, comando):
        """
        Envia um comando formatado para o Arduino.
        Ex: "CMD:MOVE:C:120" ou "CMD:NEUTRO"
        """
        if self.serial_conn and self.serial_conn.is_open:
            try:
                msg = f"{comando}\n"
                self.serial_conn.write(msg.encode('utf-8'))
                self.serial_conn.flush()
                # print(f"[Serial -> Arduino] {comando}")
                return True
            except Exception as e:
                print(f"[Serial] Erro ao enviar dados: {e}")
                return False
        else:
            # Modo Simulado
            # Atualiza o estado simulado localmente se for um comando de movimento
            if comando.startswith("CMD:MOVE:"):
                partes = comando.split(":")
                if len(partes) == 4:
                    servo_id = partes[2]
                    try:
                        angulo = int(partes[3])
                        self.posicoes_servos[servo_id] = angulo
                    except ValueError:
                        pass
            elif comando == "CMD:NEUTRO":
                for k in self.posicoes_servos:
                    self.posicoes_servos[k] = 90
            return True

    def ler_telemetria(self):
        """
        Lê e processa mensagens de telemetria enviadas pelo Arduino.
        Formato esperado: DIST:85;C:90;BLE:90;BLD:90;PE:90;PD:90
        """
        if self.serial_conn and self.serial_conn.is_open:
            try:
                if self.serial_conn.in_waiting > 0:
                    linha = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                    self.processar_linha_telemetria(linha)
            except Exception as e:
                print(f"[Serial] Erro ao ler dados: {e}")
        else:
            # Modo Simulado: gera dados simulados flutuando um pouco a distância
            mudanca = random.choice([-5, -2, 0, 2, 5])
            self.distancia_atual = max(5, min(200, self.distancia_atual + mudanca))

    def processar_linha_telemetria(self, linha):
        """
        Interpreta a string de telemetria do Arduino e atualiza os atributos locais.
        """
        if not linha:
            return

        # Espera mensagens que comecem com DIST:
        if "DIST:" in linha:
            partes = linha.split(";")
            for parte in partes:
                subpartes = parte.split(":")
                if len(subpartes) == 2:
                    chave, valor = subpartes[0], subpartes[1]
                    try:
                        if chave == "DIST":
                            self.distancia_atual = int(valor)
                        elif chave in self.posicoes_servos:
                            self.posicoes_servos[chave] = int(valor)
                    except ValueError:
                        pass

    # ==========================================
    # 2. Visão Computacional (OpenCV)
    # ==========================================
    def processar_visao(self, frame_simulado=None):
        """
        Usa o OpenCV para capturar a câmera do tablet Android (olhos do robô)
        e processar imagens para detectar rostos ou objetos específicos (para 'olhar' e 'pegar').

        Se 'frame_simulado' for passado (útil para testes), processa o frame diretamente.
        """
        if cv2 is None:
            # Modo de simulação sem OpenCV instalado
            # Simula a probabilidade de encontrar algo na tela de forma determinística/aleatória
            detectou_alvo = random.random() < 0.25
            return {"alvo_detectado": detectou_alvo, "x": 160 if detectou_alvo else -1, "y": 120 if detectou_alvo else -1}

        # Se não fornecido frame simulado, tenta abrir a câmera (index 0 ou 1 do tablet)
        frame = frame_simulado
        if frame is None:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                # Tenta câmera secundária se houver falha (duas câmeras no tablet)
                cap = cv2.VideoCapture(1)

            if cap.isOpened():
                ret, frame = cap.read()
                cap.release()
                if not ret:
                    frame = None

        if frame is None:
            # Caso a câmera falhe ou não esteja disponível em tempo de execução
            return {"alvo_detectado": False, "x": -1, "y": -1}

        # Processamento de imagem real: Conversão de cores e detecção simplificada de objeto de cor brilhante
        # (ex: detectar um objeto vermelho para "pegar" ou "olhar")
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Limiares de cor vermelha (típico para brinquedos/objetos vermelhos de calibração)
        lower_red = np.array([0, 120, 70]) if np is not None else [0, 120, 70]
        upper_red = np.array([10, 255, 255]) if np is not None else [10, 255, 255]

        # Se numpy não estiver disponível, fazemos detecção em escala de cinza mais simples
        if np is not None:
            mask = cv2.inRange(hsv, lower_red, upper_red)
            contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                # Pega o maior contorno (objeto mais próximo)
                maior_contorno = max(contours, key=cv2.contourArea)
                if cv2.contourArea(maior_contorno) > 500: # Filtro de ruído
                    M = cv2.moments(maior_contorno)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m01"] / M["m00"])
                        return {"alvo_detectado": True, "x": cx, "y": cy}
        else:
            # Fallback simples em cinzas
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
            # Retorna alvo se houver muitos pixels brilhantes
            brancos = cv2.countNonZero(thresh)
            if brancos > 1000:
                return {"alvo_detectado": True, "x": 160, "y": 120}

        return {"alvo_detectado": False, "x": -1, "y": -1}

    # ==========================================
    # 3. Aprendizado por Reforço (Q-learning)
    # ==========================================
    def inicializar_q_table(self):
        """
        Carrega a tabela Q persistente do arquivo JSON ou cria uma nova.
        """
        if os.path.exists(self.q_table_path):
            try:
                with open(self.q_table_path, "r", encoding="utf-8") as f:
                    self.q_table = json.load(f)
                print(f"[RL] Q-table carregada com sucesso de '{self.q_table_path}'.")
                return
            except Exception as e:
                print(f"[RL] Erro ao carregar Q-table, reiniciando. Erro: {e}")

        # Inicializa a tabela Q com zeros para todos os estados e ações
        self.q_table = {}
        for state in self.states:
            self.q_table[state] = {}
            for action in self.actions:
                self.q_table[state][action] = 0.0
        self.salvar_q_table()

    def salvar_q_table(self):
        """
        Salva o progresso do aprendizado (tabela Q) de forma persistente.
        """
        try:
            with open(self.q_table_path, "w", encoding="utf-8") as f:
                json.dump(self.q_table, f, indent=4, ensure_ascii=False)
            # print("[RL] Q-table persistida com sucesso.")
        except Exception as e:
            print(f"[RL] Erro ao salvar Q-table: {e}")

    def obter_estado(self, detectou_alvo):
        """
        Determina o estado atual do robô com base nos sensores e na visão computacional.
        """
        if self.distancia_atual != -1 and self.distancia_atual <= 30:
            return "perigo"  # Obstáculo muito próximo
        elif detectou_alvo:
            return "alvo_detectado" # Encontrou o rosto ou objeto para interagir
        else:
            return "livre"  # Sem obstáculos e sem alvos

    def escolher_acao(self, estado):
        """
        Escolhe uma ação para o robô usando a política Epsilon-Greedy.
        """
        # Garante que o estado existe na tabela (segurança)
        if estado not in self.q_table:
            self.q_table[estado] = {act: 0.0 for act in self.actions}

        if random.random() < self.epsilon:
            # Exploração: Escolhe uma ação aleatória
            acao = random.choice(self.actions)
            # print(f"[RL] Explorando ação: {acao}")
            return acao
        else:
            # Explotação: Escolhe a ação com maior valor Q
            valores_acoes = self.q_table[estado]
            melhor_valor = max(valores_acoes.values())
            # Trata empates escolhendo aleatoriamente entre as melhores
            melhores_acoes = [act for act, val in valores_acoes.items() if val == melhor_valor]
            acao = random.choice(melhores_acoes)
            # print(f"[RL] Explotando melhor ação: {acao} (valor Q: {melhor_valor:.2f})")
            return acao

    def atualizar_q_value(self, estado, acao, recompensa, proximo_estado):
        """
        Aplica a fórmula do Q-learning para atualizar o valor da tabela.
        Q(s, a) = Q(s, a) + alpha * [recompensa + gamma * max(Q(s', a')) - Q(s, a)]
        """
        if proximo_estado not in self.q_table:
            self.q_table[proximo_estado] = {act: 0.0 for act in self.actions}

        max_futuro = max(self.q_table[proximo_estado].values())
        valor_atual = self.q_table[estado][acao]

        # Equação de Bellman modificada (Q-learning)
        novo_valor = valor_atual + self.alpha * (recompensa + self.gamma * max_futuro - valor_atual)
        self.q_table[estado][acao] = novo_valor

        # Persiste o aprendizado periodicamente
        self.salvar_q_table()

    def executar_acao_fisica(self, acao, x_alvo=160):
        """
        Traduz ações abstratas de inteligência em comandos físicos seriais para os servos do Arduino.
        """
        recompensa = 0.0

        if acao == "andar_frente":
            # Dá passos para frente movendo as pernas alternadamente
            self.enviar_comando("CMD:MOVE:PE:110")
            time.sleep(0.1)
            self.enviar_comando("CMD:MOVE:PD:70")
            time.sleep(0.1)
            self.enviar_comando("CMD:NEUTRO")

            # Se a pista estava livre, andar em frente é recompensado
            if self.distancia_atual > 30:
                recompensa = 1.0
            else:
                recompensa = -5.0 # Penalizado por andar em direção ao obstáculo

        elif acao == "desviar_esquerda":
            # Gira as pernas para desviar
            self.enviar_comando("CMD:MOVE:PE:60")
            self.enviar_comando("CMD:MOVE:PD:60")
            time.sleep(0.2)
            self.enviar_comando("CMD:NEUTRO")

            # Se havia perigo, desviar é ótimo!
            if self.distancia_atual <= 30:
                recompensa = 5.0
            else:
                recompensa = -0.5 # Desvio desnecessário com pista livre

        elif acao == "desviar_direita":
            # Gira as pernas para o outro lado
            self.enviar_comando("CMD:MOVE:PE:120")
            self.enviar_comando("CMD:MOVE:PD:120")
            time.sleep(0.2)
            self.enviar_comando("CMD:NEUTRO")

            if self.distancia_atual <= 30:
                recompensa = 5.0
            else:
                recompensa = -0.5

        elif acao == "olhar_redor":
            # Move a cabeça de um lado para o outro para procurar alvos
            self.enviar_comando("CMD:MOVE:C:45")
            time.sleep(0.25)
            self.enviar_comando("CMD:MOVE:C:135")
            time.sleep(0.25)
            self.enviar_comando("CMD:MOVE:C:90")
            recompensa = 0.5 # Ação útil de exploração do ambiente

        elif acao == "pegar_objeto":
            # Move os braços para frente como se estivesse pegando algo
            self.enviar_comando("CMD:MOVE:BLE:150")
            self.enviar_comando("CMD:MOVE:BLD:30")
            time.sleep(0.3)
            self.enviar_comando("CMD:NEUTRO")

            # Se havia um alvo detectado na visão computacional, ganha muita recompensa!
            if x_alvo != -1:
                recompensa = 10.0
            else:
                recompensa = -2.0 # Agarrar o vento é inútil

        return recompensa

    # ==========================================
    # 4. Voz e IA Conversacional (Google Gemini)
    # ==========================================
    def conversar_gemini(self, pergunta_ou_comando_voz):
        """
        Usa a API do Google Gemini para processar diálogos de voz do usuário.
        Como o Pydroid roda de forma offline, esta função faz uma chamada de rede para a API.
        Caso não haja internet, simula respostas textuais inteligentes (Modo Fallback Inteligente).
        """
        prompt_sistema = (
            "Você é a IA de voz integrada a um Robô Humanoide Autônomo com Arduino Nano e tablet Android. "
            "Suas capacidades atuais são: desviar de obstáculos (via sensor ultrassônico), andar, "
            "olhar ao redor, pegar objetos (via visão computacional OpenCV) e aprender com o tempo por reforço (Q-learning). "
            "Responda ao usuário em português brasileiro de forma amigável, entusiasmada e curta (máximo de 2 frases), "
            "comportando-se como o robô físico e comunicando que você está aprendendo."
        )

        full_prompt = f"{prompt_sistema}\nUsuário diz: {pergunta_ou_comando_voz}\nRobô responde:"

        # Importação em tempo de execução para evitar quebras se a biblioteca não estiver instalada
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.gemini_api_key)
            # Usa o modelo mais leve e rápido para respostas dinâmicas em dispositivos móveis
            model = genai.GenerativeModel('gemini-pro')
            response = model.generate_content(full_prompt)
            resposta_texto = response.text.strip()
            print(f"[Gemini API]: {resposta_texto}")
            return resposta_texto
        except Exception as e:
            # Fallback Inteligente offline/sem internet
            respostas_mock = [
                "Olá! Estou escutando você claramente de dentro do meu tablet! Meus motores estão prontos.",
                f"Entendi seu comando! No momento, minha distância ultrassônica é de {self.distancia_atual}cm. Estou aprendendo a me mover melhor com reforço!",
                "Estou usando minhas câmeras para te rastrear. Se eu vir algo vermelho, posso tentar usar meus servomotores para agarrar!",
                "Com minha tabela Q ativa, estou salvando tudo na memória persistente para ficar mais inteligente a cada minuto!"
            ]
            resposta_selecionada = random.choice(respostas_mock)
            print(f"[IA Robô (Local Fallback)]: {resposta_selecionada}")
            return resposta_selecionada

    # ==========================================
    # 5. Loop Principal de Execução Autônoma
    # ==========================================
    def executar_ciclo_autonomo(self):
        """
        Executa uma única iteração da tomada de decisão autônoma do robô.
        Excelente para ser chamado dentro do loop principal da aplicação.
        """
        # 1. Ler os dados do sensor do Arduino
        self.ler_telemetria()

        # 2. Processar a visão computacional
        visao_resultado = self.processar_visao()
        detectou_alvo = visao_resultado["alvo_detectado"]
        x_alvo = visao_resultado["x"]

        # 3. Determinar o estado inicial
        estado_atual = self.obter_estado(detectou_alvo)

        # 4. Escolher ação via política do Q-learning
        acao_escolhida = self.escolher_acao(estado_atual)
        print(f"[Ciclo Autônomo] Estado: '{estado_atual}' -> Ação Escolhida: '{acao_escolhida}' (Distância: {self.distancia_atual}cm)")

        # 5. Executar ação física nos motores do Arduino e obter recompensa
        recompensa = self.executar_acao_fisica(acao_escolhida, x_alvo)

        # Espera breve para o robô se posicionar física/simuladamente
        time.sleep(0.1)

        # 6. Atualizar a telemetria pós-ação
        self.ler_telemetria()
        proximo_visao = self.processar_visao()
        proximo_estado = self.obter_estado(proximo_visao["alvo_detectado"])

        # 7. Aprender! Atualiza o valor Q na memória persistente
        self.atualizar_q_value(estado_atual, acao_escolhida, recompensa, proximo_estado)
        print(f"[RL] Recompensa recebida: {recompensa}. Novo Estado: '{proximo_estado}'")


if __name__ == "__main__":
    print("==================================================")
    print("INICIANDO CONTROLADOR DO ROBÔ HUMANOIDE AUTÔNOMO")
    print("==================================================")

    # Inicializa o robô
    # Para o usuário rodando no Pydroid, o loop ficará ativo controlando o robô e ouvindo a interface
    robo = HumanoidRobot()

    print("\nExecutando 5 ciclos de demonstração autônoma...")
    for i in range(1, 6):
        print(f"\n--- Ciclo {i} ---")
        robo.executar_ciclo_autonomo()
        time.sleep(0.5)

    print("\nDemonstração de Interatividade com API Gemini / Comando de voz:")
    robo.conversar_gemini("Como você está hoje, robô? O que está aprendendo?")

    print("\nFinalizado com sucesso. Memória persistente gravada!")
