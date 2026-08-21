# Robô Humanoide Autônomo Geral (Pydroid 3 + Arduino Nano + Gemini API)

Este projeto implementa o sistema de controle, visão computacional, aprendizado por reforço (Q-Learning com memória persistente) e interatividade por voz usando a API do Gemini para um robô humanoide.

---

## 🏗️ Arquitetura do Sistema

- **Cara e Cérebro de Alto Nível:** Tablet Android rodando **Pydroid 3** (conectado via USB OTG ao Arduino Nano). A tela do tablet atua como a cara/interface do robô e utiliza as duas câmeras para visão computacional.
- **Controlador de Baixo Nível:** **Arduino Nano** responsável pelo controle em tempo real dos servomotores e leitura do sensor ultrassônico HC-SR04.
- **Aprendizado e Memória Persistente:** Q-Learning com armazenamento em disco no arquivo `q_table.json`.
- **Inteligência e Voz Interativa:** API **Google Gemini 1.5 Flash** para raciocínio em linguagem natural e conversação.

---

## 🔌 Esquema de Ligações (Arduino Nano)

| Componente | Pino no Arduino Nano | Função |
| :--- | :--- | :--- |
| **Servo 0 (Pan)** | Pino Digital `D5` | Olhar Horizontal (Cabeça) |
| **Servo 1 (Tilt)** | Pino Digital `D6` | Olhar Vertical (Cabeça) |
| **Servo 2 (Braço Esquerdo)** | Pino Digital `D9` | Pega / Articulação Esquerda |
| **Servo 3 (Braço Direito)** | Pino Digital `D10` | Pega / Articulação Direita |
| **Servo 4 (Locomoção / Quadril)** | Pino Digital `D11` | Direção / Movimento da Base |
| **HC-SR04 Trig** | Pino Digital `D2` | Disparo do Pulso Ultrassônico |
| **HC-SR04 Echo** | Pino Digital `D3` | Leitura do Retorno Ultrassônico |
| **Alimentação Servos** | Fonte externa de 5V/6V (GND comum com o Arduino) | Alimentação dos motores |

---

## 🚀 Instalação no Pydroid 3 (Tablet Android)

1. **Upload do Firmware do Arduino:**
   - Abra o arquivo `robot_project/robot_nano/robot_nano.ino` na IDE do Arduino no PC e grave no seu Arduino Nano.

2. **Instalação de Dependências no Pydroid 3:**
   No Pydroid 3, acesse o terminal / PIP e instale as dependências:
   ```bash
   pip install numpy opencv-python pyserial
   ```

3. **Configuração da Chave da API do Gemini:**
   Defina a variável de ambiente ou informe sua chave diretamente:
   ```bash
   export GEMINI_API_KEY="SUA_CHAVE_AQUI"
   ```

4. **Execução do Robô:**
   ```bash
   python humanoid_robot.py
   ```

---

## 🧠 Aprendizado por Reforço e Memória Persistente

O robô aprende dinamicamente a desviar de obstáculos e realizar a pega de objetos:
- Os estados são compostos pela **categoria de distância do ultrassom** (`PERIGO_MUITO_PERTO`, `PERTO`, `MEDIO`, `LIVRE`) e pela **posição do alvo na visão** (`ESQUERDA`, `CENTRO`, `DIREITA`, `SEM_ALVO`).
- A tabela de Q-Values é salva automaticamente em `q_table.json`, permitindo que o robô retenha todo o aprendizado mesmo ao ser desligado e religado.

---

## 🧪 Testes Unitários

Para executar a suíte de testes:
```bash
PYTHONPATH=. python3 -m unittest robot_project/test_humanoid.py
```
