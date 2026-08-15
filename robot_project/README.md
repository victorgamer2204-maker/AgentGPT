# Projecto Robô Humanoide Autônomo Geral

Este projeto disponibiliza o software completo e o firmware para um **Robô Humanoide Autônomo** interativo, capaz de aprender continuamente através de **Aprendizado por Reforço (Q-Learning)** com **Memória Persistente (`q_table.json`)**, visão computacional (OpenCV) e inteligência de voz com a **API Google Gemini**.

O sistema foi arquitetado para rodar em dispositivos móveis Android utilizando **Pydroid 3** (conectado via cabo USB OTG ao Arduino Nano) ou num PC com Python 3.

---

## 📐 Estrutura do Hardware & Conexões

### Componentes Utilizados:
1. **Arduino Nano** (Placa de controle dos atuadores e sensores de ultrassom).
2. **5x Servomotores de Kit Iniciante**:
   - **Cabeça Pan (Giro horizontal - "Olhar")**: Pino D3
   - **Cabeça Tilt (Giro vertical)**: Pino D5
   - **Braço Esquerdo**: Pino D6
   - **Braço Direito**: Pino D9
   - **Garra / Pega**: Pino D10
3. **Sensor Ultrassônico HC-SR04** (Detecção de distância - "Desviar"):
   - **Trig**: Pino D11
   - **Echo**: Pino D12
4. **Tablet Android / Smartphone (Tela do Robô)**:
   - Conectado ao Arduino Nano via **Adaptador USB OTG**.
   - Duas câmeras (câmera frontal/traseira para visão computacional).

---

## ⚡ 1. Programando o Arduino Nano

1. Abra a IDE do Arduino no PC.
2. Carregue o arquivo `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e o processador adequado (ATmega328P ou ATmega328P Old Bootloader).
4. Configure a velocidade da porta Serial para `115200`.
5. Faça o **Upload** do firmware para a placa.

---

## 📱 2. Configurando no Pydroid 3 (Android)

1. Instale o **Pydroid 3** na Google Play Store no Tablet.
2. Abra o terminal do Pydroid 3 e instale as dependências:
   ```bash
   pip install opencv-python numpy pyserial
   ```
3. Transfira a pasta `robot_project` para a memória interna do Tablet.
4. Conecte o Arduino Nano à porta USB do Tablet usando o cabo **USB OTG**.
5. (Opcional) Configure a sua chave da API do Google Gemini no ambiente:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_AQUI"
   ```

---

## 🤖 3. Capacidades do Robô

* **Olhar (Rastreamento Visual)**: Processa o feed da câmera via OpenCV para identificar alvos e ajustar os servos Pan/Tilt da cabeça.
* **Pega (Manipulação da Garra)**: Estende os braços e aciona a garra ao detectar alvos na zona de alcance.
* **Desvia (Anti-colisão)**: Lê em tempo real a distância via HC-SR04; ao chegar próximo de um obstáculo (< 15-20 cm), aciona comportamento de desvio automático.
* **Voz & Interatividade (Gemini)**: Interface de conversa natural onde o robô responde comandos do usuário.
* **Aprendizado por Reforço & Memória Persistente**: Grava e atualiza os Q-values na tabela `q_table.json`, permitindo aperfeiçoar suas ações a cada ciclo de operação.

---

## 🧪 4. Como Executar os Testes Unitários

Para validar todo o funcionamento do sistema (Q-learning, persistência em JSON, visão, mock de porta serial e lógica do Gemini):

No terminal do diretório raiz do projeto, execute:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
