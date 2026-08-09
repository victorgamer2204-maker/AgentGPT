# -*- coding: utf-8 -*-
"""
humanoid_robot.py
Controlador Python principal para o robô humanoide autônomo rodando no Pydroid 3 (Android).
Integra:
1. Q-Learning para Aprendizado por Reforço com persistência em JSON.
2. Visão Computacional básica (via OpenCV) com simulação/fallback limpo.
3. Chatbot Interativo e raciocínio de alto nível usando a API do Google Gemini com fallback.
4. Comunicação Serial com o Arduino Nano.
5. Interface de Voz (Text-to-Speech / Speech-to-Text) com fallbacks amigáveis.
6. Interface de configuração e controle manual.
"""

import os
import json
import random
import time
import sys

# Tentativa de importação de bibliotecas para garantir compatibilidade com Pydroid 3
try:
    import cv2
    OPENCV_DISPONIVEL = True
except ImportError:
    OPENCV_DISPONIVEL = False

try:
    import serial
    SERIAL_DISPONIVEL = True
except ImportError:
    SERIAL_DISPONIVEL = False

try:
    import google.generativeai as genai
    GEMINI_DISPONIVEL = True
except ImportError:
    GEMINI_DISPONIVEL = False

# ==========================================
# 1. AGENTE DE APRENDIZADO POR REFORÇO (Q-LEARNING)
# ==========================================
class AgenteQLearning:
    """
    Agente de Aprendizado por Reforço para tomada de decisões do robô.
    Mantém uma tabela Q persistida localmente em arquivo JSON.
    """
    def __init__(self, arquivo_q_table="q_table.json", alpha=0.1, gamma=0.9, epsilon=0.2):
        self.arquivo_q_table = arquivo_q_table
        self.alpha = alpha      # Taxa de aprendizado
        self.gamma = gamma      # Fator de desconto
        self.epsilon = epsilon  # Taxa de exploração

        # Ações possíveis que o robô pode tomar
        self.acoes = ["OLHAR_E_BUSCAR", "PEGAR_OBJETO", "DESVIAR_OBSTACULO", "AGUARDAR_E_OUVIR"]

        # Estados possíveis baseados nas leituras dos sensores
        # O estado será uma string composta: "{presenca_objeto}_{obstaculo_proximo}"
        # Exemplo: "OBJETO_DETECTADO_SEM_OBSTACULO"
        self.q_table = {}
        self.carregar_q_table()

    def carregar_q_table(self):
        """Carrega a tabela Q salva anteriormente ou cria uma nova se não existir."""
        if os.path.exists(self.arquivo_q_table):
            try:
                with open(self.arquivo_q_table, 'r', encoding='utf-8') as f:
                    self.q_table = json.load(f)
                print(f"[Q-LEARNING] Tabela Q carregada com sucesso de {self.arquivo_q_table}.")
            except Exception as e:
                print(f"[Q-LEARNING] Erro ao carregar tabela Q: {e}. Inicializando uma nova tabela.")
                self.q_table = {}
        else:
            print("[Q-LEARNING] Nenhum arquivo existente. Iniciando nova Tabela Q.")
            self.q_table = {}

    def salvar_q_table(self):
        """Salva a tabela Q atual no arquivo JSON de forma persistente."""
        try:
            with open(self.arquivo_q_table, 'w', encoding='utf-8') as f:
                json.dump(self.q_table, f, indent=4, ensure_ascii=False)
            print("[Q-LEARNING] Tabela Q salva de forma persistente.")
        except Exception as e:
            print(f"[Q-LEARNING] Erro ao salvar tabela Q: {e}")

    def obter_valores_q(self, estado):
        """Retorna os valores Q para todas as ações em um determinado estado."""
        if estado not in self.q_table:
            # Inicializa valores Q para um novo estado com 0.0
            self.q_table[estado] = {acao: 0.0 for acao in self.acoes}
        return self.q_table[estado]

    def escolher_acao(self, estado):
        """Escolhe uma ação baseada na estratégia epsilon-greedy."""
        valores_q = self.obter_valores_q(estado)

        # Exploração: escolhe uma ação aleatória
        if random.random() < self.epsilon:
            acao_escolhida = random.choice(self.acoes)
            print(f"[Q-LEARNING] Exploração ativa! Escolhida ação aleatória: {acao_escolhida}")
            return acao_escolhida

        # Explotação: escolhe a ação com o maior valor Q
        melhor_valor = max(valores_q.values())
        melhores_acoes = [acao for acao, valor in valores_q.items() if valor == melhor_valor]
        acao_escolhida = random.choice(melhores_acoes) # Desempate aleatório
        print(f"[Q-LEARNING] Explotação ativa! Escolhida melhor ação: {acao_escolhida} (Valor Q: {valores_q[acao_escolhida]:.4f})")
        return acao_escolhida

    def atualizar_q(self, estado, acao, recompensa, proximo_estado):
        """Atualiza a tabela Q com base no feedback recebido."""
        valores_q_atual = self.obter_valores_q(estado)
        valores_q_proximo = self.obter_valores_q(proximo_estado)

        melhor_proximo_q = max(valores_q_proximo.values())

        # Fórmula clássica do Q-Learning: Q(s,a) = Q(s,a) + alpha * (R + gamma * max Q(s', a') - Q(s,a))
        q_antigo = valores_q_atual[acao]
        novo_q = q_antigo + self.alpha * (recompensa + self.gamma * melhor_proximo_q - q_antigo)

        self.q_table[estado][acao] = novo_q
        print(f"[Q-LEARNING] Atualizado Q({estado}, {acao}): {q_antigo:.4f} -> {novo_q:.4f}")

        # Salva as atualizações periodicamente
        self.salvar_q_table()


# ==========================================
# 2. SISTEMA DE VISÃO COMPUTACIONAL (OPENCV)
# ==========================================
class VisaoRobo:
    """
    Gerencia as capacidades visuais usando a câmera do tablet via OpenCV.
    Se o OpenCV não estiver disponível ou falhar, roda um simulador interno automático.
    """
    def __init__(self):
        self.disponivel = OPENCV_DISPONIVEL
        self.camera = None
        if self.disponivel:
            try:
                # Tenta abrir a câmera traseira ou frontal padrão do tablet
                self.camera = cv2.VideoCapture(0)
                if not self.camera.isOpened():
                    print("[VISÃO] Não foi possível abrir a câmera. Usando simulador visual.")
                    self.disponivel = False
            except Exception as e:
                print(f"[VISÃO] Erro ao iniciar OpenCV: {e}. Usando simulador visual.")
                self.disponivel = False
        else:
            print("[VISÃO] OpenCV não instalado ou indisponível. Usando simulador visual.")

    def processar_frame(self):
        """
        Captura e analisa um frame. Retorna se detectou objeto ou se há obstáculo visual.
        Retorno: (objeto_detectado: bool, obstaculo_proximo: bool)
        """
        if not self.disponivel or self.camera is None:
            # Simulador inteligente se a câmera física/OpenCV não estiver ativa
            # Simula de acordo com probabilidades realistas do ambiente
            objeto_detectado = random.choice([True, False])
            obstaculo_proximo = random.choice([True, False])
            return objeto_detectado, obstaculo_proximo

        try:
            ret, frame = self.camera.read()
            if not ret:
                return False, False

            # Redimensiona para economizar processamento no tablet
            frame_pequeno = cv2.resize(frame, (320, 240))
            cinza = cv2.cvtColor(frame_pequeno, cv2.COLOR_BGR2GRAY)
            desfocado = cv2.GaussianBlur(cinza, (5, 5), 0)

            # Detecção de círculos ou formas brilhantes que representam objetos para pegar
            # Algoritmo simples de detecção de bordas ou limiarização (thresholding)
            _, threshold = cv2.threshold(desfocado, 180, 255, cv2.THRESH_BINARY)
            contornos, _ = cv2.findContours(threshold, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            objeto_detectado = len(contornos) > 0

            # Uma área muito grande preenchida perto da câmera pode indicar obstáculo iminente
            obstaculo_proximo = False
            for c in contornos:
                if cv2.contourArea(c) > 15000: # Limiar de área grande para obstáculo próximo
                    obstaculo_proximo = True
                    break

            return objeto_detectado, obstaculo_proximo
        except Exception as e:
            print(f"[VISÃO] Erro ao processar frame real: {e}. Usando fallback simulado.")
            return random.choice([True, False]), random.choice([True, False])

    def fechar(self):
        if self.camera is not None:
            self.camera.release()


# ==========================================
# 3. CHATBOT E COGNIÇÃO GERAL (GOOGLE GEMINI)
# ==========================================
class InteligenciaRobo:
    """
    Controla o raciocínio central e a conversação interativa usando o Google Gemini API.
    Possui fallbacks locais para garantir autonomia mesmo offline ou sem chaves de API.
    """
    def __init__(self, api_key=None):
        self.disponivel = GEMINI_DISPONIVEL
        self.model = None
        self.prompt_sistema = (
            "Você é o cérebro de um robô humanoide autônomo, amigável e interativo. "
            "Suas capacidades incluem olhar, pegar objetos com sua garra e desviar de obstáculos usando o sensor "
            "ultrassônico conectado a um Arduino Nano. Você é controlado por um tablet Android (Pydroid 3). "
            "Sempre responda de forma curta, natural, entusiasmada e em português, como um robô vivo."
        )

        # Carrega a chave da API do ambiente ou parâmetro
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            print("[GEMINI] Chave de API GEMINI_API_KEY não configurada. Usando inteligência local integrada.")
            self.disponivel = False

        if self.disponivel:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-pro')
                print("[GEMINI] Conexão com Google Gemini inicializada.")
            except Exception as e:
                print(f"[GEMINI] Falha ao configurar Gemini: {e}. Usando fallback inteligente.")
                self.disponivel = False

    def responder(self, entrada_usuario):
        """Gera uma resposta inteligente em português."""
        if not self.disponivel or self.model is None:
            return self.obter_resposta_fallback(entrada_usuario)

        try:
            prompt_completo = f"{self.prompt_sistema}\nUsuário diz: {entrada_usuario}\nRobô responde:"
            resposta = self.model.generate_content(prompt_completo)
            return resposta.text.strip()
        except Exception as e:
            print(f"[GEMINI] Erro na requisição online: {e}. Executando resposta offline.")
            return self.obter_resposta_fallback(entrada_usuario)

    def obter_resposta_fallback(self, texto):
        """Respostas pré-configuradas offline para manter o robô interativo a qualquer momento."""
        texto = texto.lower()
        if "olhar" in texto or "olhe" in texto:
            return "Estou mexendo a minha cabeça para explorar o ambiente ao meu redor!"
        elif "pegar" in texto or "pegue" in texto:
            return "Vou tentar agarrar o objeto à minha frente com a minha garra robótica!"
        elif "desviar" in texto or "desvie" in texto:
            return "Percebi um obstáculo! Vou girar para desviar e continuar livre."
        elif "status" in texto or "sensores" in texto:
            return "Meus sistemas estão operacionais, aprendendo a cada instante por reforço!"
        elif "quem é você" in texto or "nome" in texto:
            return "Sou o seu assistente robô humanoide autônomo, controlado pelo Pydroid e Arduino Nano!"
        else:
            respostas = [
                "Entendi! Meus sensores estão monitorando tudo.",
                "Excelente! Como robô humanoide autônomo, estou sempre aprendendo.",
                "Interessante! Estou ajustando minha tabela de aprendizado por reforço.",
                "Estou pronto para os seus comandos e para me movimentar!",
                "Minha inteligência artificial local e conectada está processando o que você disse."
            ]
            return random.choice(respostas)


# ==========================================
# 4. INTERFACE DE VOZ (SÍNTESE E RECONHECIMENTO)
# ==========================================
class VozRobo:
    """
    Gerencia a comunicação sonora do robô em português.
    No Pydroid 3, pode utilizar fallbacks de texto elegantes na tela caso o áudio falhe.
    """
    def falar(self, texto):
        """Fala um texto usando a síntese de voz (TTS). Imprime também no console como fallback."""
        print(f"\n[ROBÔ DIZ]: {texto}")

        # Tenta usar a API do Android (através do pydroid / plyer se disponível)
        try:
            from plyer import tts
            tts.speak(texto)
        except Exception:
            # Caso não esteja em ambiente Android com plyer instalado, emite um bipe ou loga em texto
            pass

    def ouvir(self):
        """Simula ou obtém entrada de voz/texto interativa do usuário."""
        # Em dispositivos Pydroid 3, a entrada por teclado na tela simula a audição de forma excelente
        try:
            entrada = input("\n[FALE COM O ROBÔ / DIGITE]: ")
            return entrada.strip()
        except KeyboardInterrupt:
            return "Sair"


# ==========================================
# 5. COMUNICAÇÃO SERIAL COM O ARDUINO
# ==========================================
class ConexaoArduino:
    """
    Gerencia a conexão serial física via USB OTG com o Arduino Nano.
    Se o Arduino não estiver conectado, simula a comunicação com fidelidade para testes e depuração.
    """
    def __init__(self, porta="/dev/ttyUSB0", baudrate=115200):
        self.disponivel = SERIAL_DISPONIVEL
        self.conexao = None
        self.porta = porta
        self.baudrate = baudrate

        if self.disponivel:
            try:
                # Tenta abrir a conexão com a porta serial configurada
                self.conexao = serial.Serial(self.porta, self.baudrate, timeout=1.0)
                time.sleep(2) # Aguarda o reset padrão do Arduino após conexão
                print(f"[SERIAL] Conectado ao Arduino Nano na porta {self.porta}.")
            except Exception as e:
                print(f"[SERIAL] Não foi possível abrir {self.porta}: {e}. Ativando simulador de hardware.")
                self.disponivel = False
        else:
            print("[SERIAL] Biblioteca pySerial não encontrada. Ativando simulador de hardware.")

    def enviar_comando(self, comando):
        """Envia um comando em texto para o Arduino e aguarda a resposta."""
        if not self.disponivel or self.conexao is None:
            # Simula as respostas idênticas às enviadas pelo código do Arduino Nano (.ino)
            comando_limpo = comando.strip()
            print(f"[SIMULADOR ARDUINO] Recebido comando: {comando_limpo}")

            if comando_limpo.startswith("LOOK:"):
                ang = comando_limpo.split(":")[1]
                return f"ACK:LOOK={ang}"
            elif comando_limpo.startswith("GRAB:"):
                ang = comando_limpo.split(":")[1]
                return f"ACK:GRAB={ang}"
            elif comando_limpo.startswith("AVOID:"):
                ang = comando_limpo.split(":")[1]
                return f"ACK:AVOID={ang}"
            elif comando_limpo == "GET_DIST":
                # Retorna uma distância aleatória simulada
                dist_simulada = round(random.uniform(5.0, 150.0), 1)
                return f"DIST:{dist_simulada}"
            elif comando_limpo == "STATUS":
                return "STATUS:Olhar=90|Pega=90|Desvia=90|Distancia=45.2"
            else:
                return f"ERR:Comando nao reconhecido: {comando_limpo}"

        try:
            # Envia comando via Serial física
            self.conexao.write(f"{comando}\n".encode('utf-8'))
            self.conexao.flush()

            # Aguarda a resposta do Arduino
            resposta = self.conexao.readline().decode('utf-8').strip()
            return resposta
        except Exception as e:
            print(f"[SERIAL] Erro de comunicação: {e}")
            return "ERR:Falha de conexao serial física"

    def obter_distancia(self):
        """Solicita a leitura de distância do sensor ultrassônico."""
        resposta = self.enviar_comando("GET_DIST")
        if resposta.startswith("DIST:"):
            try:
                dist = float(resposta.split(":")[1])
                return dist
            except ValueError:
                return 999.0
        return 999.0

    def fechar(self):
        if self.conexao is not None:
            self.conexao.close()


# ==========================================
# 6. EXECUTOR PRINCIPAL / LOOP DE APRENDIZADO
# ==========================================
class HumanoidRobotController:
    """
    Controlador unificado que orquestra a inteligência, sensores, atuadores,
    aprendizado por reforço e interface com o usuário.
    """
    def __init__(self, porta_serial="/dev/ttyUSB0", api_gemini_key=None):
        self.agente_ql = AgenteQLearning()
        self.visao = VisaoRobo()
        self.inteligencia = InteligenciaRobo(api_key=api_gemini_key)
        self.voz = VozRobo()
        self.arduino = ConexaoArduino(porta=porta_serial)

        self.estado_anterior = "INICIAL"
        self.acao_anterior = "AGUARDAR_E_OUVIR"

    def ler_estado_sensores(self):
        """
        Lê dados visuais e de distância física para computar o estado atual do robô.
        Retorna uma string descritiva que mapeia o ambiente para o Q-Learning.
        """
        # 1. Obtém leitura do sensor ultrassônico
        distancia = self.arduino.obter_distancia()
        obstaculo_sensor = distancia < 30.0 # Obstáculo físico a menos de 30 centímetros

        # 2. Obtém leitura da visão computacional (OpenCV)
        objeto_visto, obstaculo_visto = self.visao.processar_frame()

        # Determina a presença de objetos e obstáculos
        presenca_objeto = "OBJETO_DETECTADO" if (objeto_visto and not obstaculo_sensor) else "SEM_OBJETO"
        obstaculo_proximo = "OBSTACULO_PRESENTE" if (obstaculo_sensor or obstaculo_visto) else "SEM_OBSTACULO"

        # Constrói o estado composto
        estado_atual = f"{presenca_objeto}_{obstaculo_proximo}"
        return estado_atual

    def avaliar_recompensa(self, estado, acao, proximo_estado):
        """
        Função de recompensa para o aprendizado por reforço.
        Recompensa o robô por tomar decisões seguras e produtivas:
        - Evitar colisões quando há obstáculo próximo.
        - Tentar pegar objetos quando um objeto é detectado.
        - Penaliza ações perigosas (tentar pegar quando há um obstáculo).
        """
        recompensa = 0.0

        # Caso haja obstáculo presente
        if "OBSTACULO_PRESENTE" in estado:
            if acao == "DESVIAR_OBSTACULO":
                recompensa = 15.0  # Grande recompensa por desviar e garantir a segurança
            elif acao == "PEGAR_OBJETO":
                recompensa = -15.0 # Forte penalidade por tentar pegar algo com perigo próximo
            else:
                recompensa = -5.0  # Penalidade leve por inércia ou olhar sob perigo

        # Caso haja objeto detectado e sem obstáculos
        elif "OBJETO_DETECTADO" in estado:
            if acao == "PEGAR_OBJETO":
                recompensa = 20.0  # Recompensa máxima por atingir o objetivo
            elif acao == "OLHAR_E_BUSCAR":
                recompensa = 5.0   # Recompensa pequena por manter o foco visual
            else:
                recompensa = -10.0 # Penalidade por ignorar o objeto detectado

        # Sem objetos e sem obstáculos (estado livre normal)
        else:
            if acao == "OLHAR_E_BUSCAR":
                recompensa = 5.0   # Incentiva a exploração ativa
            elif acao == "AGUARDAR_E_OUVIR":
                recompensa = 2.0   # Incentiva a interação vocal
            else:
                recompensa = -2.0  # Pequena penalidade por desvios desnecessários sem perigo

        return recompensa

    def executar_acao_fisica(self, acao):
        """Traduz a ação lógica de alto nível em comandos para o Arduino Nano."""
        print(f"[AÇÃO] Executando comando físico para a ação: {acao}")

        if acao == "OLHAR_E_BUSCAR":
            # Faz o servo do olhar se mover em uma varredura exploratória
            angulos = [45, 90, 135, 90]
            for ang in angulos:
                self.arduino.enviar_comando(f"LOOK:{ang}")
                time.sleep(0.3)
            self.voz.falar("Estou olhando ao redor em busca de objetos interessantes!")

        elif acao == "PEGAR_OBJETO":
            # Move o braço (garra) para a posição de pegar e depois recolhe
            self.arduino.enviar_comando("GRAB:30") # Fecha garra
            time.sleep(0.5)
            self.arduino.enviar_comando("GRAB:150") # Abre garra para simular o agarre
            time.sleep(0.5)
            self.arduino.enviar_comando("GRAB:90")  # Posição de transporte
            self.voz.falar("Movimentando garra para capturar o objeto detectado!")

        elif acao == "DESVIAR_OBSTACULO":
            # Move o servo de desvio para mudar a trajetória física das pernas/rodas
            self.voz.falar("Cuidado! Detectei perigo. Executando manobra de desvio!")
            self.arduino.enviar_comando("AVOID:45") # Gira esquerda
            time.sleep(0.6)
            self.arduino.enviar_comando("AVOID:135") # Gira direita
            time.sleep(0.6)
            self.arduino.enviar_comando("AVOID:90")  # Centraliza

        elif acao == "AGUARDAR_E_OUVIR":
            # Mantém posições neutras e fica receptivo
            self.arduino.enviar_comando("LOOK:90")
            self.arduino.enviar_comando("GRAB:90")
            self.arduino.enviar_comando("AVOID:90")
            self.voz.falar("Estou em modo de espera, ouvindo seus comandos e aprendendo de você.")

    def menu_configuracao_manual(self):
        """Interface em modo texto/tela para o usuário configurar o robô manualmente no tablet."""
        while True:
            print("\n" + "="*40)
            print(" PAINEL DE CONFIGURAÇÃO MANUAL DO ROBÔ ")
            print("="*40)
            print("1. Ajustar Angulo do Olhar (Servo 1)")
            print("2. Ajustar Angulo do Pega (Servo 2)")
            print("3. Ajustar Angulo de Desvio (Servo 3)")
            print("4. Obter Distancia Atual (Ultrassônico)")
            print("5. Exibir Status Geral dos Sensores")
            print("6. Visualizar Tabela Q atualizada")
            print("7. Redefinir Tabela Q (Apagar aprendizado)")
            print("8. Voltar ao Loop Autônomo")
            print("="*40)
            opcao = input("Escolha uma opção (1-8): ").strip()

            if opcao == "1":
                ang = input("Digite o ângulo para Olhar (0-180): ").strip()
                resp = self.arduino.enviar_comando(f"LOOK:{ang}")
                print(f"Resposta do Arduino: {resp}")
            elif opcao == "2":
                ang = input("Digite o ângulo para Pega (0-180): ").strip()
                resp = self.arduino.enviar_comando(f"GRAB:{ang}")
                print(f"Resposta do Arduino: {resp}")
            elif opcao == "3":
                ang = input("Digite o ângulo para Desvios (0-180): ").strip()
                resp = self.arduino.enviar_comando(f"AVOID:{ang}")
                print(f"Resposta do Arduino: {resp}")
            elif opcao == "4":
                dist = self.arduino.obter_distancia()
                print(f"Distância medida pelo sensor: {dist} cm")
            elif opcao == "5":
                resp = self.arduino.enviar_comando("STATUS")
                print(f"Status do Hardware: {resp}")
                objeto_v, obstaculo_v = self.visao.processar_frame()
                print(f"Status da Visão: Objeto Visto={objeto_v} | Obstáculo Visto={obstaculo_v}")
            elif opcao == "6":
                print(json.dumps(self.agente_ql.q_table, indent=4, ensure_ascii=False))
            elif opcao == "7":
                confirmacao = input("Tem certeza que deseja redefinir o aprendizado? (s/n): ").strip().lower()
                if confirmacao == "s":
                    self.agente_ql.q_table = {}
                    self.agente_ql.salvar_q_table()
                    print("Tabela Q reiniciada.")
            elif opcao == "8":
                print("Retornando ao funcionamento autônomo...")
                break
            else:
                print("Opção inválida. Tente novamente.")

    def iniciar_ciclo_autonomo(self, ciclos_limite=None):
        """
        Inicia o loop principal de funcionamento autônomo.
        Alterna entre tomadas de decisões inteligentes aprendendo com reforço e interação de voz com o usuário.
        """
        self.voz.falar("Olá! Estou inicializado e pronto para começar a interagir e aprender de forma autônoma.")
        ciclos = 0

        while True:
            if ciclos_limite is not None and ciclos >= ciclos_limite:
                print(f"[SISTEMA] Limite de {ciclos_limite} ciclos atingido no teste autônomo.")
                break

            print(f"\n--- CICLO DE APRENDIZADO AUTÔNOMO #{ciclos + 1} ---")

            # 1. Lê o estado atual do ambiente via sensores
            estado_atual = self.ler_estado_sensores()
            print(f"[ESTADO] Estado detectado: {estado_atual}")

            # 2. Atualiza a tabela Q com base no ciclo anterior (se houver histórico)
            if self.estado_anterior != "INICIAL":
                recompensa = self.avaliar_recompensa(self.estado_anterior, self.acao_anterior, estado_atual)
                self.agente_ql.atualizar_q(self.estado_anterior, self.acao_anterior, recompensa, estado_atual)

            # 3. Escolhe a melhor ação para o estado atual
            acao_escolhida = self.agente_ql.escolher_acao(estado_atual)

            # 4. Executa a ação fisicamente enviando comandos para os servos do Arduino Nano
            self.executar_acao_fisica(acao_escolhida)

            # Salva histórico do ciclo atual para o próximo passo de aprendizado
            self.estado_anterior = estado_atual
            self.acao_anterior = acao_escolhida

            # 5. Interação amigável periódica com o usuário (Voz + Gemini)
            if ciclos % 2 == 0:
                print("\n[INTERATIVIDADE] Robô está aberto para receber sua voz ou comando!")
                entrada = self.voz.ouvir()

                if entrada.lower() in ["sair", "exit", "parar"]:
                    self.voz.falar("Até logo! Salvando todo o meu aprendizado persistente para a próxima sessão.")
                    self.agente_ql.salvar_q_table()
                    break
                elif entrada.lower() in ["config", "configurar", "menu"]:
                    self.menu_configuracao_manual()
                elif entrada:
                    # Gera resposta via modelo de IA (Google Gemini com fallback)
                    resposta_inteligente = self.inteligencia.responder(entrada)
                    self.voz.falar(resposta_inteligente)

            ciclos += 1
            time.sleep(1) # Aguarda 1 segundo entre ciclos para estabilidade do loop


if __name__ == "__main__":
    # Inicializa e inicia o controlador unificado do robô
    # Altere a porta serial conforme detectado no seu tablet Android com Pydroid 3 (ex: '/dev/ttyUSB0', '/dev/ttyACM0', etc)
    controller = HumanoidRobotController(porta_serial="/dev/ttyUSB0")

    # Pergunta se o usuário deseja entrar no menu direto ou iniciar o modo autônomo
    print("="*50)
    print("   CONTROLADOR ROBÔ HUMANOIDE AUTÔNOMO GENERALIZADO ")
    print("="*50)
    print("1. Iniciar em Modo Autônomo com Aprendizado por Reforço")
    print("2. Abrir Menu de Configuração e Testes Manuais de Servos")
    opcao = input("Opção desejada (1-2): ").strip()

    if opcao == "2":
        controller.menu_configuracao_manual()

    # Inicia o loop autônomo por padrão
    try:
        controller.iniciar_ciclo_autonomo()
    except KeyboardInterrupt:
        print("\nPrograma encerrado pelo usuário. Finalizando conexões...")
        controller.visao.fechar()
        controller.arduino.fechar()
