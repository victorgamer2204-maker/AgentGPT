# Robô Humanoide Autônomo com Pydroid 3 & Arduino Nano

Este projeto contém o código completo para construir e operar um **Robô Humanoide Autônomo Geral**, capaz de aprender com o tempo por meio de **Aprendizado por Reforço (Q-Learning)**, manter **Memória Persistente**, interagir por **Voz e IA (Google Gemini API)**, e executar capacidades de **visão computacional (olhar e rastrear)** e **manipulação (pegar objetos e desviar de obstáculos)**.

---

## 🛠️ Arquitetura do Sistema e Hardware

- **Cérebro / Processamento Principal**: Tablet Android com Pydroid 3 (ou PC antigo / Linux).
- **Controlador de Motores e Sensores**: Arduino Nano conectado via cabo **USB OTG** ao tablet.
- **Visual / Câmeras**: Tela do tablet atuando como a cara interativa do robô e câmeras (frontal/traseira) para visão computacional.
- **Atuadores**: 6 Servomotores de kit iniciante:
  - **Cabeça (Olhar)**: Servo Pan (Horizontal) e Servo Tilt (Vertical).
  - **Braços / Garras (Pegar)**: Servo Braço Esquerdo e Servo Braço Direito.
  - **Pernas / Base (Desviar / Andar)**: Servo Perna/Rodas Esquerda e Servo Perna/Rodas Direita.
- **Sensores**: Sensor Ultrassônico **HC-SR04** para detecção de distância e desvio de obstáculos.

---

## 📁 Estrutura de Arquivos

```
robot_project/
├── robot_nano/
│   └── robot_nano.ino     # Sketch C++ para o Arduino Nano
├── humanoid_robot.py      # Controlador Python principal (Pydroid 3)
├── test_humanoid.py       # Suíte de testes unitários
├── .gitignore             # Ignora dados temporários e de runtime
├── memory.json            # Memória persistente (fatos e conversas)
└── q_table.json           # Tabela de aprendizado por reforço (Q-table)
```

---

## 🔌 Esquema de Ligação dos Pinos no Arduino Nano

| Componente | Pino do Arduino Nano | Descrição |
| :--- | :--- | :--- |
| **Servo Cabeça Pan (Horizontal)** | `D2` | Movimento olhar esquerda/direita |
| **Servo Cabeça Tilt (Vertical)** | `D3` | Movimento olhar cima/baixo |
| **Servo Braço/Garra Esquerda** | `D4` | Abrir/Fechar garra esquerda |
| **Servo Braço/Garra Direita** | `D5` | Abrir/Fechar garra direita |
| **Servo Perna/Base Esquerda** | `D6` | Movimento de locomoção esquerda |
| **Servo Perna/Base Direita** | `D7` | Movimento de locomoção direita |
| **HC-SR04 Trig** | `D8` | Emissor ultrassônico |
| **HC-SR04 Echo** | `D9` | Receptor ultrassônico |
| **Alimentação dos Servos** | `5V Externo / Fonte` | **Atenção**: Alimentar servos por fonte externa (5V/2A a 3A) compartilhando GND com o Arduino |

---

## 🚀 Como Configurar e Executar no Pydroid 3 (Android)

### 1. Gravar o Sketch no Arduino Nano
1. Abra a IDE do Arduino no PC ou aplicativo ArduinoDroid.
2. Abra o arquivo `robot_project/robot_nano/robot_nano.ino`.
3. Selecione a placa **Arduino Nano** (processador ATmega328P ou Old Bootloader).
4. Faça o upload do código para o Arduino.

### 2. Configurar o Pydroid 3 no Tablet
1. Abra o **Pydroid 3** no seu tablet Android.
2. Instale as dependências executando no Terminal do Pydroid ou pelo menu `Pygments / Pip`:
   ```bash
   pip install numpy opencv-python-headless pyserial
   ```
3. Conecte o Arduino Nano ao tablet usando um adaptador **USB OTG**.

### 3. Executar o Controlador
1. No Pydroid 3, abra o arquivo `humanoid_robot.py`.
2. Pressione o botão **Play (Executar)**.
3. Será exibido o **Painel de Configuração Manual do Robô**:
   - Opção 1: Digitar/Salvar sua chave da **API do Gemini** (`GEMINI_API_KEY`).
   - Opção 2: Testar conversa por voz e texto.
   - Opção 3: Testar visão computacional (rastreamento de rosto e objeto alvo).
   - Opção 4: Testar posições dos servomotores.
   - Opção 5: Gravar fatos aprendidos na memória persistente (`memory.json`).
   - Opção 6: Iniciar o **Loop Autônomo Geral** (Aprendizado por Reforço + Visão + Sensores + Servos).

---

## 🧠 Aprendizado por Reforço (Q-Learning) & Memória

- O robô aprende continuamente com a experiência.
- Quando ele toma decisões acertadas (como desviar de obstáculos antes de colidir ou fechar a garra para pegar objetos detectados pela câmera), ele recebe **recompensas positivas**.
- A política de ações aprendida é salva automaticamente em `q_table.json`, permitindo que o robô retenha o conhecimento mesmo depois de ser desligado.
- Todas as conversas e preferências do usuário ficam gravadas em `memory.json`.

---

## 🧪 Como Rodar os Testes Unitários

Para garantir o funcionamento correto de todos os subsistemas:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
