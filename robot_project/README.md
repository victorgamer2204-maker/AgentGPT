# Robô Humanoide Autônomo Geral

Este projeto contém a arquitetura completa do código para um **Robô Humanoide Autônomo Geral**, projetado para rodar em um **Tablet Android utilizando o Pydroid 3** conectado via **USB OTG** a um **Arduino Nano** (sem o uso de ESP32).

---

## 🚀 Arquitetura do Sistema

O robô combina os seguintes componentes:

1. **Placa de Controle (Arduino Nano)**:
   - Gerencia 6 Servomotores de kit iniciante:
     - Cabeça / Olhar: Pan (Pino 3) e Tilt (Pino 5).
     - Braços / Pega: Esquerdo (Pino 6) e Direito (Pino 9).
     - Pernas / Desvio: Esquerda (Pino 10) e Direita (Pino 11).
   - Sensor Ultrassônico **HC-SR04**: Trig (Pino 2) e Echo (Pino 4).
   - Comunicação Serial `115200 baud` com o tablet via cabo USB OTG.

2. **Cérebro / Processador Principal (Pydroid 3 no Tablet Android)**:
   - **Visão Computacional (`OpenCV`)**: Utiliza as câmeras do tablet (frontal/traseira) para olhar, rastrear objetos e calcular offset.
   - **Aprendizado por Reforço (`Q-Learning`)**: Aprende autonomamente com o tempo a desviar de obstáculos e pegar objetos com base em recompensas/penalidades.
   - **Memória Persistente (`q_table.json`)**: Salva o progresso das decisões aprendidas em formato JSON local.
   - **Voz e Interatividade (`Google Gemini API`)**: Responde a comandos e conversas com IA geral avançada.
   - **Interface Tablet**: A tela do tablet serve como o "rosto" do robô e permite ajustes/configurações manuais.

---

## 🛠️ Eschema de Ligação (Hardware)

| Componente | Pino no Arduino Nano | Descrição / Função |
| :--- | :--- | :--- |
| **Servo Pan Cabeça** | Pino 3 (PWM) | Olhar Horizontal (Esquerda / Direita) |
| **Servo Tilt Cabeça** | Pino 5 (PWM) | Olhar Vertical (Cima / Baixo) |
| **Servo Braço Esquerdo**| Pino 6 (PWM) | Ação de Pega / Garra Esquerda |
| **Servo Braço Direito** | Pino 9 (PWM) | Ação de Pega / Garra Direita |
| **Servo Perna Esquerda**| Pino 10 (PWM) | Movimento / Desvio Esquerda |
| **Servo Perna Direita** | Pino 11 (PWM) | Movimento / Desvio Direita |
| **HC-SR04 Trig** | Pino 2 | Disparo do pulso ultrassônico |
| **HC-SR04 Echo** | Pino 4 | Recepção do eco ultrassônico |
| **USB OTG** | Porta Serial USB | Comunicação com Pydroid 3 |

---

## 📜 Protocolo de Comunicação Serial (USB OTG)

O Arduino aceita comandos via texto legível separados por quebra de linha (`\n`):

- `PING` / `DIST`: Retorna `DIST:<valor_cm>`
- `WALK_FORWARD`: Move as pernas para dar um passo à frente.
- `AVOID_LEFT` / `AVOID_RIGHT`: Realiza o desvio lateral.
- `GRAB` / `RELEASE`: Fecha ou abre os braços/garras para pegar/soltar objetos.
- `LOOK_LEFT` / `LOOK_RIGHT` / `LOOK_CENTER`: Ajusta a orientação do olhar.
- `SERVO:<pino>,<angulo>`: Controle manual direto de qualquer servomotor (0 a 180 graus).
- `RESET`: Retorna todos os servos à posição neutra (90°).

---

## 💻 Como Configurar e Rodar no Pydroid 3

1. **Instalar Dependências no Pydroid 3**:
   Abra o terminal do Pydroid 3 ou o menu PIP e instale:
   ```bash
   pip install numpy opencv-python pyserial
   ```

2. **Carregar o Código no Arduino Nano**:
   - Transfira o arquivo `robot_nano/robot_nano.ino` para a IDE Arduino no PC/Note e grave no Arduino Nano.

3. **Conectar e Executar**:
   - Conecte o Arduino Nano na porta USB do tablet com o adaptador USB OTG.
   - Defina sua chave da API Gemini (opcional para IA de voz):
     ```bash
     export GEMINI_API_KEY="sua_chave_aqui"
     ```
   - Execute o controlador principal:
     ```bash
     python humanoid_robot.py
     ```

---

## 🧪 Como Executar os Testes Unitários

Para rodar os testes da arquitetura e validar todos os componentes:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
