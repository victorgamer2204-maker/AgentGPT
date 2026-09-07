# Manual de Configuração e Execução do Robô Humanoide Autônomo

Este diretório contém o projeto completo para um **Robô Humanoide Autônomo Geral**, capaz de:
1. **Aprender com o tempo** por meio de Aprendizado por Reforço (Q-Learning) com memória persistente salva em formato JSON.
2. **Visão Computacional e Rastreamento (Olhar e Pegar)** usando OpenCV no tablet/smartphone Android.
3. **Desvio de Obstáculos** através de sensor ultrassônico HC-SR04 conectado ao Arduino Nano.
4. **Voz e Interatividade** integrando a API Google Gemini para conversação e tomada de decisões em alto nível.
5. **Comunicação Direta via USB OTG** entre o Pydroid 3 (no tablet Android) e o Arduino Nano.

---

## 🛠️ Arquitetura do Sistema e Componentes Hardware

* **Cérebro / Processamento Superior:** Tablet Android com Pydroid 3 + Câmera + Tela (atuando como a "cara" do robô e interface de configuração manual).
* **Controlador de Motores e Sensores:** Arduino Nano v3.0 (sem necessidade de ESP32).
* **Atuadores:** Servomotores SG90 / MG995 de kit iniciante (Cabeça Pan/Tilt, Braços Esquerdo/Direito, Garras Esquerda/Direita).
* **Sensor de Proximidade:** Sensor Ultrassônico HC-SR04.
* **Comunicação:** Cabo USB OTG ligando o tablet Android à porta Mini-USB do Arduino Nano.

---

## 🔌 Esquema de Conexões (Arduino Nano)

| Componente / Função | Pino Arduino Nano |
| :--- | :--- |
| **Cabeça - Pan (Giro Horiz.)** | Pino D3 (PWM) |
| **Cabeça - Tilt (Giro Vert.)** | Pino D5 (PWM) |
| **Braço Esquerdo** | Pino D6 (PWM) |
| **Braço Direito** | Pino D9 (PWM) |
| **Garra Esquerda** | Pino D10 (PWM) |
| **Garra Direita** | Pino D11 (PWM) |
| **HC-SR04 - Trigger** | Pino D2 |
| **HC-SR04 - Echo** | Pino D4 |
| **Alimentação dos Servos** | Fonte Externa 5V/3A (GND Unificado com Arduino) |

---

## 🚀 Passo a Passo de Instalação e Execução

### 1. Gravar o Sketch no Arduino Nano
1. Abra a Arduino IDE no PC ou no app ArduinoDroid no Android.
2. Abra o arquivo `robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** e o processador **ATmega328P (Old Bootloader)** se necessário.
4. Conecte o Arduino via USB e faça o Upload do código.

### 2. Configurar o Ambiente Python no Tablet (Pydroid 3)
1. Abra o app **Pydroid 3** no tablet Android.
2. No menu do Pydroid, acesse **Pip** -> **Install** e instale as bibliotecas necessárias:
   ```bash
   pip install opencv-python numpy pyserial google-generativeai
   ```
3. Garanta que o cabo **USB OTG** está conectado entre o tablet e o Arduino Nano e conceda permissão de acesso Serial no Android.

### 3. Configurar a Chave da API do Google Gemini
Defina a variável de ambiente com sua chave do Gemini ou informe diretamente no script:
```bash
export GEMINI_API_KEY="SUA_CHAVE_API_AQUI"
```

### 4. Executar o Robô Humanoide
Execute o programa principal a partir do Pydroid 3 ou do terminal:
```bash
PYTHONPATH=. python3 robot_project/humanoid_robot.py
```

---

## 🧠 Como Funciona o Aprendizado por Reforço e Memória Persistente

O robô utiliza **Q-Learning** com persistência em disco no arquivo `q_table.json`:
* **Estados ($S$):** Discretizados com base na distância lida pelo HC-SR04 e nas coordenadas/tamanho do objeto detectado pela câmera.
* **Ações ($A$):** `LOOK_CENTER`, `TURN_LEFT`, `TURN_RIGHT`, `MOVE_FORWARD`, `GRAB_OBJECT`, `AVOID_OBSTACLE`.
* **Recompensa ($R$):**
  * Recompensa positiva ao centralizar objetos de interesse e executar a pega (`GRAB_OBJECT`).
  * Penalização em caso de proximidade de obstáculos sem executar a manobra de desvio (`AVOID_OBSTACLE`).
* **Memória Persistente:** Ao ser desligado, a tabela Q permanece salva em `q_table.json`. Na próxima reinicialização, o robô mantém todo o conhecimento acumulado!

---

## 🧪 Como Executar os Testes Unitários

Para validar todo o funcionamento dos módulos sem necessidade de hardware conectado:
```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
