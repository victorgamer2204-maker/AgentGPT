# 🤖 Projeto Robô Humanoide Autônomo Geral (Nano-Bot)

Este projeto consiste em um sistema completo de software e hardware para desenvolver um **Robô Humanoide Autônomo Geral** capaz de interagir, ver, falar, pegar objetos, desviar de obstáculos e aprender de forma contínua com o tempo usando Aprendizado por Reforço (Q-Learning).

O robô é controlado por um **Tablet Android rodando Pydroid 3**, o qual atua como a "cabeça e cérebro principal" do robô (utilizando suas câmeras traseira/frontal e tela para expressões faciais), conectado via cabo **USB OTG** a um microcontrolador **Arduino Nano**, responsável pelo controle físico dos servomotores do kit inicial e leitura do sensor de proximidade.

---

## 🛠️ Especificações de Hardware e Pinagem

### Componentes Utilizados:
1. **Arduino Nano** (Microcontrolador de baixo custo, sem necessidade de ESP32).
2. **Servomotores** (Kit iniciante, ex: SG90 ou MG90S).
3. **Sensor Ultrassônico HC-SR04** (Para detecção de barreiras e desvio).
4. **Cabo USB OTG** + Cabo USB Mini (Para conectar o tablet Android ao Arduino Nano).
5. **Tablet Android** (Como tela interativa e processador OpenCV/Gemini via Pydroid 3).

### Pinagem de Conexão no Arduino Nano:
| Componente | Função | Pino Arduino Nano |
| :--- | :--- | :--- |
| **Servo Pan** | Olhar Horizontal | `D3` |
| **Servo Tilt** | Olhar Vertical | `D5` |
| **Servo Braço Esquerdo** | Movimentação de Braço | `D6` |
| **Servo Braço Direito** | Movimentação de Braço | `D9` |
| **Servo Garra** | Abrir/Fechar para Pegar | `D10` |
| **Servo Base** | Direcionamento de Desvio | `D11` |
| **Sensor HC-SR04 Trigger** | Envio de Pulso Ultrassônico | `D7` |
| **Sensor HC-SR04 Echo** | Retorno de Eco | `D8` |

---

## 🔌 Protocolo de Comunicação Serial (USB OTG)

A comunicação entre o Tablet (Python) e o Arduino Nano ocorre através de mensagens de texto simples via Serial com baud rate de **115200**:

*   **Do Python para o Arduino:**
    *   `S <servo_id> <angulo>\n` : Move o servo especificado (`0` a `5`) para o ângulo de `0` a `180` graus.
        *   `0`: Olhar Horiz. (Pan)
        *   `1`: Olhar Vert. (Tilt)
        *   `2`: Braço Esquerdo
        *   `3`: Braço Direito
        *   `4`: Garra
        *   `5`: Base (Navegação/Desvio)
    *   `PING\n` : Solicita verificação de conexão.
*   **Do Arduino para o Python:**
    *   `D:<distancia>\n` : Envia a leitura periódica do sensor ultrassônico em centímetros (ex: `D:45`).
    *   `ACK S <servo_id> <angulo>\n` : Confirmação de que o movimento do servo foi executado.
    *   `PONG\n` : Retorno de verificação de pulso.
    *   `ROBOT_READY\n` : Enviado quando o Arduino é reiniciado com sucesso.

---

## 🧠 Aprendizado por Reforço (Q-Learning Persistente)

O robô possui um algoritmo de **Q-Learning** integrado que opera de forma totalmente local no Pydroid 3. Ele aprende continuamente como desviar de obstáculos com base nas seguintes regras:

1.  **Estados (Distância do Sensor):**
    *   `perto` (< 30 cm)
    *   `medio` (30 cm a 80 cm)
    *   `longe` (> 80 cm)
2.  **Ações:**
    *   `0` (Seguir reto - Base em 90°)
    *   `1` (Girar para a Esquerda - Base em 45°)
    *   `2` (Girar para a Direita - Base em 135°)
3.  **Modelo de Recompensa (Reward):**
    *   Aproximação perigosa ou colisão (`< 30cm`): penalidade severa de `-15`.
    *   Afastamento bem-sucedido do obstáculo (distância aumentou): recompensa de `+10`.
    *   Movimento seguro contínuo: recompensa neutra ou positiva de `+2` ou `-5`.

Todas as decisões e aprendizados são salvos de forma persistente no arquivo **`q_table.json`**. Com o tempo, o robô maximizará suas recompensas, aprendendo a manter-se sempre longe de obstáculos de forma autônoma.

---

## 👁️ Visão Computacional e Inteligência Artificial

*   **Rastreamento com OpenCV:** O robô utiliza a câmera traseira ou frontal do tablet para buscar e rastrear objetos de cor vermelha (ou rostos). Ele ajusta dinamicamente os servos de Pan/Tilt (`servo_id 0` e `1`) para centralizar o objeto no campo de visão, guiando o olhar do robô de forma realista.
*   **Mente Cognitiva via Google Gemini:** Ao receber comandos de conversação por voz ou texto, o cérebro processa o prompt usando o modelo generativo da API do Google Gemini. Se o usuário mandar o robô executar tarefas físicas (como "olha para lá", "pega o objeto" ou "desvia"), o robô traduz isso em comandos físicos para os servomotores do Arduino Nano em tempo real.

---

## 🚀 Como Executar no Pydroid 3 (Tablet Android)

### 1. Preparação do Arduino Nano:
*   Abra a IDE do Arduino no computador.
*   Abra o sketch `robot_nano/robot_nano.ino`.
*   Selecione a placa **Arduino Nano** (se necessário selecione o processador *ATmega328P (Old Bootloader)*) e a porta COM correspondente.
*   Grave o código no Arduino Nano.

### 2. Instalação de Dependências no Pydroid 3:
No terminal ou instalador PIP integrado do Pydroid 3, instale os pacotes necessários:
```bash
pip install pyserial opencv-python numpy google-generativeai gTTS pygame
```
*   *(Opcional para TTS local se preferir offline):* `pip install pyttsx3`

### 3. Rodando o Robô:
*   Conecte o Arduino Nano à porta USB do tablet Android usando o cabo **USB OTG**.
*   Abra o arquivo `humanoid_robot.py` dentro do Pydroid 3.
*   Defina sua chave de API do Gemini nas configurações do app ou salve-a no ambiente.
*   Clique no botão **Play** no Pydroid 3 para executar.
*   **Modo Sem Cabo (Simulação):** O código possui simulação automática inteligente. Se não houver Arduino conectado fisicamente ou se você estiver apenas testando, marque a opção "Modo Simulação" na aba de configurações para validar toda a lógica de desvio, rostos virtuais piscando e chat de IA!
