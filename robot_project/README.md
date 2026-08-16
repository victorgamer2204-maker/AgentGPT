# Projeto Robô Humanoide Autônomo com Pydroid 3 e Arduino Nano

Este projeto implementa o software de controle para um robô humanoide autônomo baseado em um **Tablet Android rodando Pydroid 3** e uma placa de desenvolvimento **Arduino Nano** conectada via USB OTG.

---

## 🚀 Visão Geral das Capacidades

1. **Visão Computacional ("Olhar" e Rastreamento)**:
   - Utiliza OpenCV para identificar objetos/rostos e ajustar os servos Pan/Tilt da cabeça para manter o alvo centralizado na visão.
2. **Aprendizado por Reforço e Memória Persistente**:
   - Algoritmo Q-Learning que aprende decisões otimizadas ao longo do tempo (ex: desviar de obstáculos vs avanço/pega).
   - Tabela Q salva de forma permanente no arquivo `q_table.json`.
3. **Manipulação e Movimentação ("Pega" e "Desvia")**:
   - Controle multinível de servomotores para braços, garra, pernas/base e movimentos articulados da cabeça.
   - Integração com o sensor ultrassônico HC-SR04 para medição de distância em tempo real.
4. **Voz e Interatividade (Google Gemini API)**:
   - Integração com o modelo multimodal Gemini para conversação em linguagem natural e direcionamento de metas de alto nível.
   - O tablet serve como a interface/cara do robô e terminal interativo.

---

## 🛠️ Arquitetura de Hardware e Conexões

### **Placa Arduino Nano**
- **D3**: Servo Cabeça Pan (Movimento horizontal)
- **D5**: Servo Cabeça Tilt (Movimento vertical)
- **D6**: Servo Braço Esquerdo
- **D9**: Servo Braço Direito
- **D10**: Servo Garra (Pega)
- **D11**: Servo Pernas / Base de Locomoção
- **D12**: Sensor Ultrassônico HC-SR04 (TRIGGER)
- **D8**: Sensor Ultrassônico HC-SR04 (ECHO)

### **Tablet Android / Pydroid 3**
- Conectado ao Arduino Nano via cabo **USB OTG** (`/dev/ttyUSB0` ou `/dev/ttyACM0`).
- Câmeras do tablet acionadas via OpenCV para visão em tempo real.
- Tela do tablet como display interativo para voz e diagnósticos.

---

## 💻 Instalação e Execução no Pydroid 3

1. Instale os seguintes pacotes no Pydroid 3 (Aba **Pip**):
   ```bash
   pip install opencv-python numpy pyserial google-generativeai
   ```

2. Carregue o programa `robot_nano/robot_nano.ino` na sua placa Arduino Nano através da IDE Arduino em um PC ou app de gravação.

3. Defina a chave de API da Google Gemini (opcional, para voz e inteligência):
   ```bash
   export GEMINI_API_KEY="SuaChaveAPI"
   ```

4. Execute o programa principal:
   ```bash
   python humanoid_robot.py
   ```

---

## 📄 Protocolo de Comunicação Serial

A comunicação ocorre a **115200 baud**:

- **`READ_DIST`**: Retorna a leitura do sensor em centímetros (ex: `DIST:42.50`).
- **`SET <pin> <angle>`**: Define o ângulo de um servo específico (ex: `SET 3 90`).
- **`POSE <pan> <tilt> <l_arm> <r_arm> <gripper> <legs>`**: Ajusta todos os 6 servos simultaneamente.
- **`PING`**: Teste de conexão (retorna `PONG`).
