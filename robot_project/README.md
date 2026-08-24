# Projeto Robô Humanoide Autônomo (Pydroid 3 + Arduino Nano)

Este projeto implementa o software completo para um **Robô Humanoide Autônomo Geral**, capaz de aprender com o tempo usando **Aprendizado por Reforço (Q-Learning)** com **Memória Persistente (JSON)**, **Visão Computacional (OpenCV)** para detecção visual e desvio de obstáculos, além de **Voz e Inteligência Conversacional** usando a **API Google Gemini**.

---

## 🛠️ Hardware Utilizado

1. **Processamento Central & "Rosto" do Robô**:
   - Tablet Android antigo com **Pydroid 3** instalado.
   - 2 Câmeras (frontal/traseira) para visão computacional e interação visual.
   - Conexão via adaptador **USB OTG** para comunicação com o microcontrolador.

2. **Microcontrolador**:
   - **Arduino Nano** (sem ESP32).

3. **Atuadores e Sensores (Kit Iniciante)**:
   - Servomotores (SG90 ou similares):
     - Olhar/Cabeça: Servos Pan (D3) e Tilt (D5).
     - Braços/Pegar: Servo Braço Esquerdo (D6), Servo Braço Direito (D9) e Servo Garra (D10).
     - Locomoção: Servos Roda/Coxa Esquerda (D11) e Direita (D12).
   - Sensor Ultrassônico **HC-SR04** (Trig: D7, Echo: D8) para desvio de obstáculos.

---

## 📂 Estrutura de Arquivos

```
robot_project/
├── robot_nano/
│   └── robot_nano.ino     # Sketch C++ para o Arduino Nano
├── humanoid_robot.py       # Controlador Python principal (Q-Learning, Visão, Gemini, Serial)
├── test_humanoid.py       # Suíte de testes unitários
├── README.md              # Guia de montagem e utilização
└── .gitignore             # Arquivos ignorados pelo Git (q_table.json, pycache)
```

---

## 🔌 Ligação Elétrica & Pinos no Arduino Nano

| Componente / Função | Pino Arduino Nano | Descrição |
| :--- | :--- | :--- |
| **Servo Olhar (Pan)** | D3 | Movimento horizontal da cabeça |
| **Servo Olhar (Tilt)** | D5 | Movimento vertical da cabeça |
| **Servo Braço Esquerdo** | D6 | Articulação do braço esquerdo |
| **Servo Braço Direito** | D9 | Articulação do braço direito |
| **Servo Garra (Pegar)** | D10 | Abertura/fechamento da garra |
| **Servo Motor Esquerdo** | D11 | Locomoção esquerda |
| **Servo Motor Direito** | D12 | Locomoção direita |
| **HC-SR04 Trigger** | D7 | Disparo ultrassônico |
| **HC-SR04 Echo** | D8 | Eco ultrassônico |
| **Alimentação Servos** | Fonte externa 5V 2A-3A | G sequence comum com Arduino |
| **Comunicação USB** | Porta USB OTG | Conectado ao Tablet Android |

---

## 🚀 Como Executar no Pydroid 3 (Android)

### 1. Carregar o Firmware no Arduino Nano
- Abra o arquivo `robot_nano/robot_nano.ino` na **Arduino IDE** no seu PC antigo.
- Selecione a placa **Arduino Nano** (Processador ATmega328P ou ATmega328P Old Bootloader).
- Faça o upload via cabo USB.

### 2. Configurar o Pydroid 3 no Tablet
- Instale o **Pydroid 3** da Play Store no Tablet.
- No Pydroid 3, instale as bibliotecas necessárias usando o Terminal/Pip:
  ```bash
  pip install pyserial numpy opencv-python google-generativeai
  ```

### 3. Configurar a Chave da API Gemini
- Obtenha sua chave da API no [Google AI Studio](https://aistudio.google.com/).
- No Pydroid 3 (ou terminal), defina a variável de ambiente:
  ```bash
  export GEMINI_API_KEY="sua_chave_aqui"
  ```

### 4. Executar o Robô
- Conecte o Arduino Nano ao Tablet através do adaptador **USB OTG**.
- Execute o script `humanoid_robot.py` no Pydroid 3.

---

## 🧠 Aprendizado por Reforço & Memória Persistente

O robô aprende de forma autônoma a desviar de obstáculos e interagir com objetos.
- **Tabela Q (`q_table.json`)**: Armazena o conhecimento adquirido pelo robô. A tabela é salva automaticamente no disco após cada ciclo de aprendizado.
- **Evolução Contínua**: Mesmo ao desligar o robô ou o tablet, as experiências anteriores são preservadas e recarregadas na inicialização.

---

## 🧪 Testes Unitários

Para rodar os testes unitários do sistema a partir da raiz do repositório:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
