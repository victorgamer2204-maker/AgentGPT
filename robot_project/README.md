# Projeto Robô Humanoide Autônomo com Aprendizado por Reforço

Este projeto consiste na arquitetura completa de software e firmware para um **Robô Humanoide Autônomo Geral**, projetado para rodar em dispositivos móveis Android via **Pydroid 3** (ou computador desktop) conectado a um **Arduino Nano** via cabo USB OTG.

---

## 📐 Arquitetura do Sistema

1. **Cérebro / Processamento Principal (Tablet Android / Pydroid 3):**
   - **Controle de Visão Computacional (OpenCV):** Rastreamento e identificação visual de objetos pelas câmeras do tablet.
   - **Aprendizado por Reforço (Q-Learning):** Agente autônomo com memória persistente salva em `q_table.json`. O robô aprende continuamente a desviar de obstáculos e interagir com o ambiente.
   - **Voz e IA Conversacional (Google Gemini API):** Interatividade natural em português e tomada de decisão avançada.
   - **Interface Manual e Configuração:** Painel CLI interativo na tela do tablet para testes, ajuste de servos e visualização de telemetria.

2. **Firmware de Controle Embarcado (Arduino Nano):**
   - **Servomotores:** Controle de movimento da cabeça (Pan/Tilt), braços (esquerdo/direito), garra e caminhada/passos.
   - **Sensor Ultrassônico (HC-SR04):** Leitura constante de distância para desvio de obstáculos.

---

## 🔌 Esquema de Conexões (Arduino Nano)

| Componente / Função | Pino no Arduino Nano |
| :--- | :--- |
| **Servo Pan Cabeça (Horizontal)** | D3 |
| **Servo Tilt Cabeça (Vertical)** | D4 |
| **Servo Braço Esquerdo** | D5 |
| **Servo Braço Direito** | D6 |
| **Servo Garra / Pega** | D7 |
| **Servo Locomoção / Passos** | D8 |
| **HC-SR04 Trigger** | D10 |
| **HC-SR04 Echo** | D11 |
| **Alimentação dos Servos** | Fonte Externa 5V (Não alimentar diretamente pelo 5V do Arduino) |

---

## 🚀 Como Executar no Pydroid 3 (Android)

1. **Instalar o Pydroid 3** pela Google Play Store no seu tablet.
2. **Instalar as dependências** no menu Pip do Pydroid 3:
   ```bash
   pip install numpy opencv-python pyserial google-generativeai
   ```
3. **Conectar o Arduino Nano** à porta micro-USB/USB-C do tablet usando um adaptador **USB OTG**.
4. **Carregar o firmware no Arduino Nano:**
   - Abra o arquivo `robot_nano/robot_nano.ino` na Arduino IDE no PC e grave no Arduino Nano.
5. **Configurar a API do Gemini (Opcional):**
   ```bash
   export GEMINI_API_KEY="sua_chave_api_aqui"
   ```
6. **Executar o controlador:**
   - Abra o `humanoid_robot.py` no Pydroid 3 e pressione o botão **Play (Executar)**.

---

## 🧪 Testes de Execução Local (PC)

Você pode executar a suíte de testes unitários a partir do diretório raiz do repositório:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```

---

## 🧠 Memória Persistente (Q-Table)

O agente grava automaticamente o histórico de aprendizado no arquivo `q_table.json`. A cada ação e recompensa obtida (desvio bem-sucedido de obstáculo, pega de objetos), os valores Q são atualizados e salvos.
