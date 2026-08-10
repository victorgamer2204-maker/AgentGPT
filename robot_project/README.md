# Robô Humanoide Autônomo Geral (Arduino Nano + Tablet)

Este projeto contém o código completo para criar um **Robô Humanoide Autônomo Geral** com tomada de decisões em tempo real através de **Aprendizado por Reforço (Q-Learning)**, **Visão Computacional (OpenCV)**, **Raciocínio de Alto Nível (Google Gemini API)** e **Interação por Voz**.

O robô foi especialmente otimizado para rodar em hardware acessível: um **Arduino Nano** controlando atuadores e um **Tablet Android** (rodando Python via aplicativo **Pydroid 3**) atuando como a face interativa, "cérebro" de visão computacional, voz e portal de configurações manuais.

---

## 🛠️ Arquitetura de Hardware e Conexões

### Componentes Necessários:
1. **Arduino Nano** (microcontrolador responsável pela interface física).
2. **Tablet Android** (com Pydroid 3 instalado) ou **PC Antigo** conectado via cabo USB OTG ao Arduino.
3. **Servomotores** do Kit Iniciante:
   - **Servo Olhar (Cabeça)**: Controla a direção em que o robô está olhando (ângulo horizontal).
   - **Servo Braço (Ombro/Membro)**: Sobe ou desce o braço para alcançar objetos.
   - **Servo Garra (Mão)**: Abre e fecha para pregar/agarrar objetos.
   - **Servo Perna Esquerda & Servo Perna Direita**: Efetuam passos de locomoção e desvios de obstáculos.
4. **Sensor Ultrassônico HC-SR04**: Usado para medir a distância de obstáculos à frente.
5. **Fonte de Alimentação Externa (5V - 6V)**: Fundamental para alimentar os servos separadamente do Arduino Nano (evitando resets por sobrecarga).

### Esquema de Conexão de Pinos (Arduino Nano):

| Componente | Pino no Arduino Nano | Descrição |
|---|---|---|
| **Sensor Ultrassônico Trigger** | Pin D3 | Envio do sinal de ultrassom |
| **Sensor Ultrassônico Echo** | Pin D4 | Retorno do sinal de ultrassom |
| **Servo Perna Esquerda** | Pin D5 | Controle da locomoção esquerda |
| **Servo Perna Direita** | Pin D6 | Controle da locomoção direita |
| **Servo Olhar (Cabeça)** | Pin D9 | Movimento horizontal do olhar |
| **Servo Braço** | Pin D10 | Articulação vertical do braço |
| **Servo Garra (Mão)** | Pin D11 | Movimento de pinça para agarrar |

> ⚠️ **AVISO IMPORTANTE DE ENERGIA**: Nunca alimente os servomotores diretamente pelo pino de 5V do Arduino Nano conectado ao USB do tablet. Use um pack de pilhas (ex: 4 pilhas AA) ou bateria externa conectada ao VCC dos servos e interconecte todos os GNDs (Terra da bateria com o GND do Arduino).

---

## 💻 Estrutura de Software

O projeto é dividido em duas partes principais:

1. **Firmware Arduino (`robot_nano/robot_nano.ino`)**:
   - Desenvolvido em C++.
   - Controla a angulação direta de cada servo utilizando a biblioteca `Servo.h`.
   - Realiza leituras ultrassônicas de alta precisão através do pulso do `HC-SR04`.
   - Implementa um protocolo serial bidirecional simplificado e rápido a 115200 bps.

2. **Controlador Inteligente Python (`humanoid_robot.py`)**:
   - **Q-Learning Autônomo**: O robô possui estados dinâmicos baseados na distância ultrassônica e nas câmeras. Ele aprende sozinho com o tempo quais ações (avançar, girar para desviar, olhar, pegar) geram mais recompensas positivas, salvando tudo persistido em um arquivo local `q_table.json`.
   - **Visão Computacional**: Processa as imagens das duas câmeras do tablet (frontal para "cara/olhar" e traseira apontando para o chão para "localizar objetos para pegar") via OpenCV.
   - **Cognição Gemini**: Integração nativa com a API do Google Gemini para responder perguntas cognitivas complexas e interagir de forma humanizada.
   - **Voz Interativa**: Fala sintetizada para conversar com as pessoas ao redor.
   - **Interface Interativa (Face e Configurações)**: Mostra expressões faciais dinâmicas baseadas na emoção e ação do robô (`^___^` quando avança, `X___X` quando detecta colisão iminente, `*___*` ao capturar um objeto). Possui menu de terminal detalhado para alternar entre modo autônomo e controle manual direto.

---

## 🚀 Como Executar no Pydroid 3 (Android) ou Computador

### 1. Preparação no Android (Pydroid 3)
Abra o Pydroid 3 no tablet Android e instale as dependências de biblioteca acessando o menu lateral **Pip** ou executando no terminal interno:

```bash
pip install opencv-python google-generativeai
```
*(Opcional para síntese de voz nativa)*:
```bash
pip install pyttsx3
```

### 2. Conecte o Hardware
Conecte o Arduino Nano ao Tablet utilizando um adaptador ou cabo **USB OTG**.

### 3. Executando o Robô
Abra o arquivo `humanoid_robot.py` no Pydroid 3 e pressione o botão "Play" (executar).

Se você tiver a chave de API do Gemini para torná-lo ultracognitivo, defina a variável de ambiente `GEMINI_API_KEY` antes de rodar ou insira-a no ambiente. Caso execute offline ou sem a chave, o robô ativará automaticamente o **Modo Cognitivo Local de Segurança (Heurístico)** para continuar funcionando e respondendo interativamente.

---

## 🧪 Executando os Testes Unitários

Para validar todo o sistema de aprendizado por reforço, persistência e protocolo de simulação local, execute a suíte de testes unitários a partir da raiz do repositório:

```bash
PYTHONPATH=robot_project python3 -m unittest robot_project/test_humanoid.py
```
Todos os testes foram projetados de forma robusta e independente para passar sem depender do hardware físico estar plugado.
