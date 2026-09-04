# Projecto Robô Humanoide Autônomo com Pydroid 3 & Arduino Nano

Este projeto implementa um robô humanoide autônomo com aprendizagem por reforço (Q-Learning), memória persistente em JSON, visão computacional (OpenCV), processamento de linguagem natural por voz (Google Gemini API) e controle físico via Arduino Nano e servomotores.

---

## 🛠️ Arquitetura de Hardware

- **Processador Principal / Cérebro**: Tablet Android executando **Pydroid 3** (conectado ao Arduino via cabo USB OTG).
- **Rosto / Interface do Robô**: Tela do Tablet exibindo expressões e console interativo.
- **Microcontrolador**: Arduino Nano (NÃO ESP32).
- **Atuadores**: Servomotores de kit iniciante.
  - **Pino 3**: Pan da Cabeça (Olhar esquerda/direita)
  - **Pino 5**: Tilt da Cabeça (Olhar cima/baixo)
  - **Pino 6**: Braço Esquerdo
  - **Pino 9**: Braço Direito
  - **Pino 10**: Garra / Mecanismo de Pega
  - **Pino 13**: Rotação da Base / Movimento de Desvio
- **Sensores**:
  - **Sensor Ultrassônico HC-SR04** (Trig: Pino 12, Echo: Pino 11) para medir distâncias e evitar obstáculos.
  - **Câmeras do Tablet**: Visão computacional via OpenCV para rastreamento de alvos.

---

## 📂 Estrutura de Arquivos

```
robot_project/
├── robot_nano/
│   └── robot_nano.ino    # Firmware C++ para o Arduino Nano
├── humanoid_robot.py     # Controlador principal Python (Pydroid 3)
├── test_humanoid.py      # Suíte de testes unitários
├── q_table.json          # Memória persistente do Q-Learning (gerado dinamicamente)
└── README.md             # Documentação do projeto
```

---

## 🚀 Como Configurar e Executar

### 1. Gravar o Firmware no Arduino Nano
1. Abra o arquivo `robot_project/robot_nano/robot_nano.ino` na Arduino IDE.
2. Selecione a placa **Arduino Nano** e a porta correspondente.
3. Faça o upload do código para a placa.

### 2. Configurar o Pydroid 3 no Tablet Android
1. Instale o **Pydroid 3** na Google Play Store.
2. Instale as dependências via Terminal do Pydroid ou menu `Pip`:
   ```bash
   pip install numpy pyserial opencv-python
   ```
3. Defina sua chave da API do Gemini no ambiente (opcional para voz inteligente):
   ```bash
   export GEMINI_API_KEY="Sua_Chave_Gemini_Aqui"
   ```
4. Conecte o Tablet ao Arduino Nano usando um cabo **USB OTG**.

### 3. Executar o Controlador do Robô
Rode o script principal:
```bash
python3 humanoid_robot.py
```

---

## 🧠 Aprendizado por Reforço & Memória Persistente

O agente utiliza a equação de Bellman para aprender as melhores ações (avançar, desviar à esquerda/direita, olhar ao redor, pegar objeto) com base na distância de obstáculos e na detecção de alvos. A tabela de valores Q é salva e recarregada continuamente do arquivo `q_table.json`, permitindo que o robô acumule aprendizado ao longo do tempo.

---

## 🧪 Executando os Testes Unitários

Para validar todo o sistema e simulações antes da conexão com hardware real:
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
