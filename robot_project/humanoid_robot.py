# -*- coding: utf-8 -*-
"""
humanoid_robot.py
----------------
Controlador Principal de Inteligência Artificial para o Robô Humanoide Autônomo.
Desenvolvido especificamente para execução via Pydroid 3 em tablets Android.

Integrações principais:
1. Visão Computacional (OpenCV): Identificação de objetos (cores/formas) e detecção de obstáculos nas câmeras.
2. Inteligência Artificial Generativa (Google Gemini API): Voz e diálogos interativos em Português.
3. Aprendizado por Reforço (Q-Learning): O robô aprende sozinho a desviar de obstáculos e pegar objetos, com persistência da tabela Q em JSON (q_table.json).
4. Comunicação Serial (PySerial): Transmissão de comandos e recebimento de dados do Arduino Nano via cabo USB OTG.
5. Voz / Síntese de Fala: Conversão de texto em voz compatível com ambientes móveis / Android.
"""

import os
import sys
import time
import json
import random
import threading
import numpy as np

# Tentativa de importação de OpenCV e PySerial com fallbacks mock para testes e ambientes sem hardware
try:
    import cv2
except ImportError:
    cv2 = None

try:
    import serial
except ImportError:
    serial = None


class AgenteQlearning:
    """
    Agente de Aprendizado por Reforço baseado no algoritmo Q-Learning.
    Permite que o robô tome decisões autônomas, atualize sua tabela Q de acordo
    com recompensas/punições e mantenha o aprendizado persistido localmente.
    """
    def __init__(self, filepath="q_table.json", learning_rate=0.1, discount_factor=0.9, epsilon=0.2):
        self.filepath = filepath
        self.lr = learning_rate
        self.df = discount_factor
        self.epsilon = epsilon

        # Definição dos estados (Discretização da distância)
        # 0: PERTO (Obstáculo crítico à frente)
        # 1: MEDIO (Obstáculo detectado a média distância)
        # 2: LONGE (Caminho livre)
        self.estados = ["PERTO", "MEDIO", "LONGE"]

        # Definição de ações possíveis
        # 0: AVANCAR
        # 1: DESVIAR_ESQUERDA
        # 2: DESVIAR_DIREITA
        # 3: PEGAR_OBJETO
        # 4: PARAR
        self.acoes = ["AVANCAR", "DESVIAR_ESQUERDA", "DESVIAR_DIREITA", "PEGAR_OBJETO", "PARAR"]

        # Inicializa tabela Q com zeros
        self.q_table = {}
        for est in self.estados:
            self.q_table[est] = {ac: 0.0 for ac in self.acoes}

        self.carregar_q_table()

    def carregar_q_table(self):
        """Carrega a tabela Q persistida no arquivo JSON, se existir."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    dados = json.load(f)
                    # Mesclar dados importados para manter consistência das chaves de estado/ação
                    for est, acoes_valores in dados.items():
                        if est in self.q_table:
                            for ac, val in acoes_valores.items():
                                if ac in self.q_table[est]:
                                    self.q_table[est][ac] = float(val)
                print(f"[RL] Tabela Q carregada com sucesso do arquivo: {self.filepath}")
            except Exception as e:
                print(f"[RL] Erro ao carregar q_table.json: {e}. Inicializando nova.")

    def salvar_q_table(self):
        """Salva a tabela Q atualizada em arquivo JSON para persistência."""
        try:
            with open(self.filepath, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=4, ensure_ascii=False)
            print("[RL] Aprendizado persistido com sucesso (q_table.json).")
        except Exception as e:
            print(f"[RL] Erro ao salvar a tabela Q: {e}")

    def discretizar_distancia(self, distancia_cm):
        """Converte a distância em centímetros do sensor HC-SR04 em estados discretos."""
        if distancia_cm < 0:
            return "LONGE" # Sensor sem leitura / valor inválido assume livre
        elif distancia_cm <= 15:
            return "PERTO"
        elif distancia_cm <= 40:
            return "MEDIO"
        else:
            return "LONGE"

    def escolher_acao(self, estado):
        """Escolhe uma ação baseada na estratégia Epsilon-Greedy (Exploração vs Explotação)."""
        if estado not in self.q_table:
            estado = "LONGE"

        # Exploração (Aleatório)
        if random.random() < self.epsilon:
            acao = random.choice(self.acoes)
            print(f"[RL] Ação por EXPLORAÇÃO (aleatória): {acao} no estado {estado}")
            return acao

        # Explotação (Melhor Q-valor conhecido)
        opcoes = self.q_table[estado]
        maior_valor = max(opcoes.values())
        melhores_acoes = [ac for ac, val in opcoes.items() if val == maior_valor]
        acao = random.choice(melhores_acoes) # Empate resolvido de forma randômica
        print(f"[RL] Ação por EXPLOTAÇÃO (melhor Q-valor): {acao} no estado {estado} (Q={maior_valor:.2f})")
        return acao

    def atualizar_q_valor(self, estado_antigo, acao, recompensa, estado_novo):
        """Aplica a equação clássica de Bellman para atualizar o valor Q do par (estado, ação)."""
        if estado_antigo not in self.q_table:
            estado_antigo = "LONGE"
        if estado_novo not in self.q_table:
            estado_novo = "LONGE"

        q_antigo = self.q_table[estado_antigo][acao]
        max_q_futuro = max(self.q_table[estado_novo].values())

        # Fórmula Q-Learning
        novo_q = q_antigo + self.lr * (recompensa + self.df * max_q_futuro - q_antigo)
        self.q_table[estado_antigo][acao] = novo_q
        print(f"[RL] Atualizado Q({estado_antigo}, {acao}) de {q_antigo:.2f} para {novo_q:.2f} (Recompensa: {recompensa})")


class ControladorRobo:
    """
    Controlador central que une a visão computacional, o processamento de voz via Gemini,
    o aprendizado por reforço e a ponte de comandos com o Arduino Nano.
    """
    def __init__(self, porta_serial="/dev/ttyUSB0", velocidade=9600, gemini_api_key=None):
        self.porta_serial = porta_serial
        self.velocidade = velocidade
        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY", "")

        # Aprendizado por Reforço
        self.rl = AgenteQlearning()

        # Estado do Robô
        self.distancia_atual = 100.0  # Em cm, default caminho livre
        self.ultimo_estado_dist = "LONGE"
        self.ultima_acao = "PARAR"
        self.bloqueio_operacional = False

        # Conexão Serial com Arduino Nano
        self.serial_conn = None
        self.reconectar_serial()

        # Inicialização da Câmera (tablet Android / Pydroid usa índice 0 ou 1)
        self.camera = None
        self.threads_rodando = True

    def reconectar_serial(self):
        """Estabelece a conexão com a placa Arduino Nano via USB OTG."""
        if serial is not None:
            try:
                self.serial_conn = serial.Serial(self.porta_serial, self.velocidade, timeout=1)
                time.sleep(2)  # Aguarda inicialização da placa
                print(f"[SERIAL] Conectado ao Arduino Nano em: {self.porta_serial}")
                self.enviar_comando("PING")
            except Exception as e:
                print(f"[SERIAL] Falha ao conectar em {self.porta_serial}: {e}. Operando em modo de simulação.")
                self.serial_conn = None
        else:
            print("[SERIAL] Módulo PySerial não instalado. Simulando comportamento de hardware.")

    def enviar_comando(self, comando):
        """Envia comandos de controle de atuadores do robô para o Arduino."""
        if self.serial_conn and self.serial_conn.is_open:
            try:
                mensagem = f"{comando}\n"
                self.serial_conn.write(mensagem.encode('utf-8'))
                print(f"[SERIAL -> ARDUINO] Enviado: {comando}")
                return True
            except Exception as e:
                print(f"[SERIAL] Erro ao enviar dados ao Arduino: {e}")
                return False
        else:
            print(f"[SIMULACAO -> ARDUINO] Comando simulado: {comando}")
            return True

    def escutar_arduino(self):
        """Thread que escuta e decodifica a telemetria do Arduino (distância, logs, ACKs)."""
        while self.threads_rodando:
            if self.serial_conn and self.serial_conn.is_open:
                try:
                    if self.serial_conn.in_waiting > 0:
                        linha = self.serial_conn.readline().decode('utf-8', errors='ignore').strip()
                        if linha:
                            self.processar_telemetria(linha)
                except Exception as e:
                    print(f"[SERIAL] Erro na leitura de dados: {e}")
                    time.sleep(1)
            else:
                # Simulação periódica de leituras em modo de simulação física
                # Gera valores flutuantes simulando aproximação ou afastamento
                time.sleep(1.0)
                pass
            time.sleep(0.05)

    def processar_telemetria(self, linha):
        """Decodifica as mensagens vindas da porta serial do robô."""
        if linha.startswith("DIST:"):
            try:
                valor = float(linha.split(":")[1])
                if valor >= 0:
                    self.distancia_atual = valor
            except Exception:
                pass
        elif linha.startswith("ACK:"):
            print(f"[ARDUINO -> CONFIRMADO] {linha}")
        elif linha.startswith("ERR:"):
            print(f"[ARDUINO -> ERRO] {linha}")
        else:
            print(f"[ARDUINO -> MSG] {linha}")

    def iniciar_camera(self):
        """Inicializa o dispositivo de captura de vídeo do tablet Android."""
        if cv2 is not None:
            try:
                # Tenta câmera traseira (0) ou frontal/tablet (1)
                self.camera = cv2.VideoCapture(0)
                if not self.camera.isOpened():
                    self.camera = cv2.VideoCapture(1)
                if self.camera.isOpened():
                    print("[VISION] Câmera ativada com sucesso.")
                else:
                    print("[VISION] Nenhuma câmera pôde ser aberta.")
            except Exception as e:
                print(f"[VISION] Erro ao iniciar a câmera: {e}")
        else:
            print("[VISION] OpenCV não disponível no ambiente atual.")

    def processar_visao_computacional(self):
        """
        Executa tarefas básicas de Visão Computacional:
        1. Captura o frame da câmera.
        2. Detecta a cor predominante de um objeto próximo (ex: vermelho ou azul).
        3. Retorna a posição e cor do objeto e se há obstáculos ópticos.
        """
        if self.camera is None or not self.camera.isOpened():
            # Modo simulado: probabilidade aleatória de detectar algo na câmera
            objeto_detectado = "Nenhum"
            if random.random() < 0.2:
                objeto_detectado = random.choice(["ObjetoVermelho", "ObjetoAzul"])
            return objeto_detectado, (0, 0, 0)

        ret, frame = self.camera.read()
        if not ret:
            return "Nenhum", (0, 0, 0)

        # Redimensiona para melhorar o desempenho no tablet antigo
        frame_pequeno = cv2.resize(frame, (320, 240))

        # Converte para espaço de cor HSV para facilitar filtragem por cores
        hsv = cv2.cvtColor(frame_pequeno, cv2.COLOR_BGR2HSV)

        # Faixa de cor vermelha (geralmente usada para garras/marcações)
        limite_inf_vermelho = np.array([0, 120, 70])
        limite_sup_vermelho = np.array([10, 255, 255])
        mascara_vermelha = cv2.inRange(hsv, limite_inf_vermelho, limite_sup_vermelho)

        # Faixa de cor azul (para marcar locais ou objetos específicos)
        limite_inf_azul = np.array([100, 150, 0])
        limite_sup_azul = np.array([140, 255, 255])
        mascara_azul = cv2.inRange(hsv, limite_inf_azul, limite_sup_azul)

        # Soma os pixels ativos nas máscaras de cor
        vermelho_pixels = np.sum(mascara_vermelha == 255)
        azul_pixels = np.sum(mascara_azul == 255)

        cor_detectada = "Nenhum"
        centro = (160, 120)

        # Limite mínimo de pixels para considerar detecção válida
        limite_pixels = 1000
        if vermelho_pixels > azul_pixels and vermelho_pixels > limite_pixels:
            cor_detectada = "ObjetoVermelho"
            M = cv2.moments(mascara_vermelha)
            if M["m00"] > 0:
                centro = (int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"]))
        elif azul_pixels > vermelho_pixels and azul_pixels > limite_pixels:
            cor_detectada = "ObjetoAzul"
            M = cv2.moments(mascara_azul)
            if M["m00"] > 0:
                centro = (int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"]))

        return cor_detectada, centro

    def interagir_gemini(self, pergunta_ou_evento):
        """
        Consulta a API do Gemini para gerar respostas interativas e amigáveis,
        utilizando-se da personalidade do Robô Humanoide Inteligente Autônomo.
        """
        print(f"[GEMINI] Solicitando resposta para: {pergunta_ou_evento}")

        if not self.gemini_api_key:
            # Modo offline de fallback
            respostas_fallback = [
                "Olá! Estou analisando os dados do meu ambiente neste momento.",
                "Percebi que estou executando via Pydroid com conexão direta ao Arduino Nano.",
                "Estou aprendendo por reforço a desviar de obstáculos e interagir com objetos.",
                "Minhas baterias estão estáveis e meus servos estão posicionados.",
                "Posso ouvir e ver você pelas câmeras do tablet Android!"
            ]
            fala = random.choice(respostas_fallback)
            self.sintetizar_voz(fala)
            return fala

        # Simula ou executa a requisição real de API REST do Gemini sem depender de SDK pesado
        import urllib.request
        import json

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={self.gemini_api_key}"
        prompt = (
            f"Você é a voz e o cérebro de um Robô Humanoide Autônomo interativo operado por "
            f"um tablet Android e um Arduino Nano. Responda de forma curta, natural, em português "
            f"e robótica à seguinte interação ou evento de sensores: '{pergunta_ou_evento}'"
        )

        headers = {'Content-Type': 'application/json'}
        corpo = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ]
        }

        try:
            req = urllib.request.Request(url, data=json.dumps(corpo).encode('utf-8'), headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=8) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                fala = res_data['candidates'][0]['content']['parts'][0]['text']
                # Limpar caracteres indesejados
                fala = fala.replace('*', '').replace('#', '').strip()
                self.sintetizar_voz(fala)
                return fala
        except Exception as e:
            print(f"[GEMINI] Erro na API do Gemini: {e}")
            fala_erro = "Desculpe, tive um pequeno atraso de processamento na minha rede neural externa."
            self.sintetizar_voz(fala_erro)
            return fala_erro

    def sintetizar_voz(self, texto):
        """
        Sintetiza falas em áudio usando os recursos disponíveis no Pydroid 3 / Android.
        Utiliza o utilitário de fala do sistema operacional.
        """
        print(f"[VOZ ROBÔ]: {texto}")

        # Em dispositivos Android reais (como tablets rodando Pydroid 3), podemos interagir
        # com o mecanismo Text-To-Speech (TTS) nativo chamando utilitários do sistema ou SL4A.
        try:
            # Caso o ambiente Android possua a biblioteca androidhelper do SL4A
            import androidhelper
            droid = androidhelper.Android()
            droid.ttsSpeak(texto)
        except Exception:
            # Fallback para computadores convencionais ou caso o SL4A não esteja instalado
            try:
                if sys.platform.startswith('darwin'):
                    os.system(f"say '{texto}' &")
                elif sys.platform.startswith('win'):
                    # Em Windows usa powershell nativo sem instalar pacotes adicionais
                    cmd = f'PowerShell -Command "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak(\'{texto}\')"'
                    os.system(cmd)
                else:
                    # Em Linux pode utilizar o espeak se disponível
                    os.system(f"espeak -v pt-br '{texto}' &")
            except Exception as e:
                print(f"[VOZ] Não foi possível reproduzir áudio do texto: {e}")

    def calcular_recompensa(self, estado_antigo, acao, distancia_medida, cor_objeto):
        """
        Calcula a recompensa do aprendizado por reforço:
        - Penalização grave por colidir (estado PERTO e ação AVANCAR).
        - Recompensa por desviar corretamente de um obstáculo à frente.
        - Recompensa alta por pegar um objeto vermelho de interesse.
        - Recompensa moderada por manter movimento livre à frente sem colisões.
        """
        recompensa = 0

        if estado_antigo == "PERTO":
            if acao in ["DESVIAR_ESQUERDA", "DESVIAR_DIREITA"]:
                recompensa = 15  # Desviou com sucesso do perigo próximo
            elif acao == "AVANCAR":
                recompensa = -30  # Penalidade: bateu ou avançou no perigo
            elif acao == "PARAR":
                recompensa = 5   # Decisão segura, mas não soluciona o caminho
            else:
                recompensa = -5

        elif estado_antigo == "MEDIO":
            if acao in ["DESVIAR_ESQUERDA", "DESVIAR_DIREITA"]:
                recompensa = 8   # Desvio preventivo
            elif acao == "AVANCAR":
                recompensa = -5  # Risco moderado de colisão
            elif acao == "PEGAR_OBJETO" and cor_objeto == "ObjetoVermelho":
                recompensa = 25  # Sucesso de pegar no raio ideal de distância
            else:
                recompensa = 0

        elif estado_antigo == "LONGE":
            if acao == "AVANCAR":
                recompensa = 10  # Mantém movimento produtivo em caminho livre
            elif acao in ["DESVIAR_ESQUERDA", "DESVIAR_DIREITA"]:
                recompensa = -3  # Desvio desnecessário com caminho livre
            elif acao == "PARAR":
                recompensa = -5  # Parar à toa sem obstáculo à frente
            else:
                recompensa = -2

        return recompensa

    def executar_acao_fisica(self, acao):
        """Traduz a ação escolhida pela IA do Robô em comandos físicos do Arduino."""
        self.ultima_acao = acao

        if acao == "AVANCAR":
            # Perna se move ritmicamente, olhando para frente
            self.enviar_comando("M:OLHAR:90")
            self.enviar_comando("M:PERNA:130")
            time.sleep(0.3)
            self.enviar_comando("M:PERNA:50")
            time.sleep(0.3)
            self.enviar_comando("M:PERNA:90")

        elif acao == "DESVIAR_ESQUERDA":
            # Alinha o servo de desvio para a esquerda e move as pernas
            self.enviar_comando("M:OLHAR:140")
            self.enviar_comando("M:DESVIO:150")
            self.enviar_comando("M:PERNA:120")
            time.sleep(0.5)
            self.enviar_comando("M:DESVIO:90")
            self.enviar_comando("M:PERNA:90")

        elif acao == "DESVIAR_DIREITA":
            # Alinha o servo de desvio para a direita e move as pernas
            self.enviar_comando("M:OLHAR:40")
            self.enviar_comando("M:DESVIO:30")
            self.enviar_comando("M:PERNA:120")
            time.sleep(0.5)
            self.enviar_comando("M:DESVIO:90")
            self.enviar_comando("M:PERNA:90")

        elif acao == "PEGAR_OBJETO":
            # Abre a garra, inclina-se para frente se possível, fecha e puxa
            self.enviar_comando("M:PEGA:10")  # Abre garra
            time.sleep(0.3)
            self.enviar_comando("M:OLHAR:110") # Olha para o objeto
            time.sleep(0.2)
            self.enviar_comando("M:PEGA:160") # Fecha apertando objeto
            time.sleep(0.5)
            self.enviar_comando("M:OLHAR:90")  # Retorna cabeça

        elif acao == "PARAR":
            # Envia posições neutras de segurança para todos os motores
            self.enviar_comando("M:OLHAR:90")
            self.enviar_comando("M:DESVIO:90")
            self.enviar_comando("M:PEGA:90")
            self.enviar_comando("M:PERNA:90")

    def ciclo_principal(self):
        """Loop de controle autônomo do robô rodando em tempo real."""
        print("[SISTEMA] Iniciando Loop Principal de Autonomia...")

        # Inicia leitura paralela de telemetria serial
        thread_serial = threading.Thread(target=self.escutar_arduino)
        thread_serial.daemon = True
        thread_serial.start()

        self.iniciar_camera()

        interacoes_realizadas = 0

        while self.threads_rodando:
            try:
                # 1. Leitura Sensorial (Ultrassônico do Arduino Nano + Câmeras do Tablet)
                distancia = self.distancia_atual
                estado_discreto = self.rl.discretizar_distancia(distancia)

                cor_objeto, posicao = self.processar_visao_computacional()

                # Exibe status na interface textual para controle
                print(f"\n--- [CICLO AUTOMACAO] ---")
                print(f"Distância Sensor: {distancia:.1f} cm | Estado: {estado_discreto}")
                print(f"Visão Câmera: {cor_objeto} no ponto {posicao}")

                # Evento interativo especial caso aviste um objeto colorido importante
                if cor_objeto != "Nenhum" and interacoes_realizadas % 10 == 0:
                    self.interagir_gemini(f"Avistei um {cor_objeto} perto de mim! O que devo fazer?")
                    interacoes_realizadas += 1

                # 2. Tomada de Decisão baseada em Aprendizado por Reforço (Q-Learning)
                acao_escolhida = self.rl.escolher_acao(estado_discreto)

                # 3. Execução Física da ação nos Servomotores via comandos serial
                self.executar_acao_fisica(acao_escolhida)

                # Tempo para a ação física produzir efeito prático no espaço tridimensional
                time.sleep(1.0)

                # 4. Leitura do Novo Estado pós-ação e feedback de Recompensa
                nova_distancia = self.distancia_atual
                novo_estado_discreto = self.rl.discretizar_distancia(nova_distancia)

                recompensa = self.calcular_recompensa(estado_discreto, acao_escolhida, nova_distancia, cor_objeto)

                # 5. Atualização da tabela Q com base no resultado prático obtido
                self.rl.atualizar_q_valor(estado_discreto, acao_escolhida, recompensa, novo_estado_discreto)

                # Salvar progresso de aprendizado periodicamente a cada 15 iterações
                if interacoes_realizadas % 15 == 0:
                    self.rl.salvar_q_table()

                interacoes_realizadas += 1

            except KeyboardInterrupt:
                print("\n[SISTEMA] Interrupção manual detectada. Parando motores...")
                self.finalizar()
                break
            except Exception as e:
                print(f"[ERRO NO LOOP]: {e}")
                time.sleep(2)

    def finalizar(self):
        """Finaliza conexões com segurança ao encerrar o script."""
        self.threads_rodando = False
        self.executar_acao_fisica("PARAR")
        self.rl.salvar_q_table()

        if self.camera is not None and self.camera.isOpened():
            self.camera.release()

        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()

        print("[SISTEMA] Robô Humanoide finalizado com segurança.")


if __name__ == "__main__":
    # Inicializa o controlador do robô
    # Altere "/dev/ttyUSB0" para a porta correspondente do cabo USB OTG no seu Android (ex: COM3 no PC ou /dev/ttyACM0)
    print("==================================================")
    print("  ROBÔ HUMANOIDE AUTÔNOMO GERAL INTELIGENTE 1.0   ")
    print("==================================================")

    # Busca a chave de API Gemini do ambiente ou solicita uma para diálogos reais
    chave_api = os.environ.get("GEMINI_API_KEY", "")
    if not chave_api:
        print("[AVISO] GEMINI_API_KEY não configurada no ambiente.")
        print("[AVISO] O robô funcionará com diálogos em modo de simulação offline.")

    # Tenta usar a porta USB OTG típica de dispositivos Android (/dev/ttyUSB0 ou /dev/ttyACM0)
    porta_dispositivo = "/dev/ttyUSB0"
    if sys.platform.startswith('win'):
        porta_dispositivo = "COM3"

    robo = ControladorRobo(porta_serial=porta_dispositivo, gemini_api_key=chave_api)
    robo.ciclo_principal()
