# Projeto Robô Humanoide Autônomo Geral

Este projeto é um sistema completo para controle de um **Robô Humanoide Autônomo** utilizando **Arduino Nano**, **Pydroid 3 (Android)**, **Visão Computacional (OpenCV)**, **IA Gemini (Google)** e **Aprendizado por Reforço com Memória Persistente (Q-Learning)**.

---

## 🛠️ Arquitetura do Hardware

- **Processador Principal / Cérebro**: Tablet Android rodando **Pydroid 3** (conectado via USB OTG).
- **Interface da Cabeça / Cara do Robô**: Tela do Tablet (exibe status e interface interativa).
- **Controlador de Motores**: Arduino Nano (sem ESP32).
- **Câmera**: Câmeras do Tablet / Webcam USB.
- **Sensor de Distância**: Sensor Ultrassônico HC-SR04.
- **Atuadores (Servomotores)**:
  - Servo Pan (Olhar horizontal): Pino `D2`
  - Servo Tilt (Olhar vertical): Pino `D3`
  - Servo Garra (Pega/Abertura): Pino `D4`
  - Servo Braço (Extensão): Pino `D5`
  - Servo Perna Esquerda (Locomoção): Pino `D6`
  - Servo Perna Direita (Locomoção): Pino `D7`
- **Ultrassônico HC-SR04**:
  - `TRIG`: Pino `D8`
  - `ECHO`: Pino `D9`

---

## 🧠 Recursos do Sistema

1. **Aprendizado por Reforço (RL - Q-Learning)**:
   - O robô aprende a navegar, evitar obstáculos e pegar objetos com o tempo.
   - **Memória Persistente**: A tabela de conhecimento (`q_table.json`) é salva automaticamente no disco e recarregada sempre que o robô é iniciado.

2. **Visão Computacional (OpenCV)**:
   - Rastreia alvos visuais.
   - Ajusta o olhar da cabeça (Pan / Tilt) para centralizar objetos.

3. **Interatividade por Voz / LLM (Google Gemini)**:
   - Responde dúvidas e interage com o usuário usando a API do Google Gemini.
   - Funciona em modo fallback offline caso não haja conexão ou API key configurada.

4. **Comunicação USB OTG Serial**:
   - Protocolo leve e rápido operando a `115200 baud` entre o Pydroid 3 e o Arduino Nano.

---

## 🚀 Como Executar no Pydroid 3

1. **Carregar o Código no Arduino Nano**:
   - Grave o sketch `robot_nano/robot_nano.ino` no seu Arduino Nano usando o Arduino IDE.

2. **Conectar o Hardware**:
   - Conecte o Arduino Nano à porta USB do tablet usando um adaptador **USB OTG**.

3. **Instalar Dependências no Pydroid 3**:
   ```bash
   pip install numpy opencv-python google-generativeai pyserial
   ```

4. **Configurar a Chave da API do Gemini (Opcional)**:
   ```bash
   export GEMINI_API_KEY="sua_chave_aqui"
   ```

5. **Executar o Controlador**:
   ```bash
   python3 humanoid_robot.py
   ```

---

## 🧪 Executando os Testes Unitários

Para rodar a suíte de testes e verificar o funcionamento do sistema em modo simulação:

```bash
PYTHONPATH=. python3 -m unittest test_humanoid.py
```
