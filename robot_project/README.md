# Robô Humanoide Autônomo Geral (Pydroid 3 + Arduino Nano)

Este projeto implementa o sistema de controle para um robô humanoide autônomo com aprendizagem contínua por reforço (Q-Learning), memória persistente, visão computacional, síntese/reconhecimento de voz e integração com IA de alto nível via Google Gemini API.

## Arquitetura de Hardware e Conexões

- **Processador Principal:** Tablet Android (ou PC antigo) rodando **Pydroid 3**. Servindo como a "cabeça/cara" e interface do robô.
- **Microcontrolador:** **Arduino Nano** conectado ao tablet via cabo USB OTG.
- **Atuadores:** Servomotores para movimentos de:
  - Cabeça (Pan/Tilt - Pinos D3, D5)
  - Braços/Garras (Pinos D6, D9)
  - Pernas/Bipedalismo (Pinos D10, D11)
- **Sensores:** Sensor ultrassônico HC-SR04 (Trigger D7, Echo D8) para desvio de obstáculos.
- **Visão:** Câmeras do tablet/webcam via OpenCV.

## Estrutura do Projeto

```
robot_project/
├── humanoid_robot.py       # Controladora Python principal (Pydroid 3)
├── test_humanoid.py        # Suíte de testes unitários
├── q_table.json            # Memória persistente do aprendizado por reforço
├── README.md               # Este arquivo com instruções detalhadas
└── robot_nano/
    └── robot_nano.ino      # Firmware C++ para o Arduino Nano
```

## Funcionalidades Integradas

1. **Aprendizado por Reforço (Q-Learning) & Memória Persistente:**
   - O robô aprende dinamicamente a desviar de obstáculos, olhar e pegar objetos.
   - Os valores aprendidos (Q-table) são salvos no arquivo `q_table.json`, permitindo evolução contínua ao longo do tempo.

2. **Visão Computacional:**
   - Processamento em tempo real via OpenCV para detecção de objetos e posições no espaço.

3. **Voz e Raciocínio (Gemini API):**
   - Interação em linguagem natural.
   - Integração com a API Google Gemini para conversação adaptativa e tomada de decisão lógica contextualizada.

4. **Comunicação Serial USB OTG:**
   - Envio de comandos estruturados (`MOVE:FORWARD`, `SERVO:0:90`, `DIST?`) entre o Pydroid 3 e o Arduino Nano.
   - Suporte a modo simulação (`MockSerial`) quando o Arduino não estiver fisicamente conectado.

## Como Executar no Pydroid 3

1. Abra o **Pydroid 3** no tablet Android.
2. Instale as dependências executando no Terminal do Pydroid ou via Pip:
   ```bash
   pip install numpy opencv-python pyserial
   ```
3. Defina a chave de API do Gemini (opcional, caso queira utilizar a IA em nuvem):
   ```bash
   export GEMINI_API_KEY="sua_chave_aqui"
   ```
4. Execute o arquivo principal:
   ```bash
   python humanoid_robot.py
   ```

## Testes Unitários

Para rodar os testes da controladora:
```bash
python3 -m unittest test_humanoid.py
```
