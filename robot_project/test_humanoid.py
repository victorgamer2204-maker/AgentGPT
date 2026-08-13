import unittest
import os
import json
import shutil
from humanoid_robot import QLearningAgent, ArduinoBridge, HumanoidVision, HumanoidGeminiVoice, AutonomousHumanoidRobot

class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        # Configuração de ambiente temporário de teste
        self.test_q_table_file = "test_q_table.json"
        if os.path.exists(self.test_q_table_file):
            os.remove(self.test_q_table_file)

    def tearDown(self):
        # Remoção dos arquivos temporários de teste
        if os.path.exists(self.test_q_table_file):
            os.remove(self.test_q_table_file)

    def test_q_learning_agent_initialization(self):
        """Testa se o agente de Q-learning é inicializado de forma correta e limpa."""
        agent = QLearningAgent(filename=self.test_q_table_file)
        self.assertEqual(len(agent.q_table), 0)
        self.assertEqual(agent.alpha, 0.1)
        self.assertEqual(agent.gamma, 0.9)
        self.assertEqual(agent.epsilon, 0.2)

    def test_q_learning_state_key(self):
        """Testa a geração discreta de chaves de estado de sensores e visão."""
        agent = QLearningAgent(filename=self.test_q_table_file)

        # Teste próximo com obstáculo, sem alvo na visão
        state_key1 = agent.get_state_key(distance=15, cx=0.0, cy=0.0, label=None)
        self.assertEqual(state_key1, "dist:PROXIMO_vis:NENHUM_tgt:none")

        # Teste médio com rosto à esquerda
        state_key2 = agent.get_state_key(distance=35, cx=-0.5, cy=0.1, label="face")
        self.assertEqual(state_key2, "dist:MEDIO_vis:ESQUERDA_tgt:face")

        # Teste longe com objeto à direita
        state_key3 = agent.get_state_key(distance=100, cx=0.6, cy=-0.2, label="object")
        self.assertEqual(state_key3, "dist:LONGE_vis:DIREITA_tgt:object")

    def test_q_learning_persistence(self):
        """Testa o salvamento e carregamento persistente da Q-Table em JSON."""
        agent = QLearningAgent(filename=self.test_q_table_file)
        state = "dist:PROXIMO_vis:NENHUM_tgt:none"

        # Faz uma escolha para inicializar o estado na tabela
        action = agent.choose_action(state)
        agent.learn(state, action, reward=10.0, next_state="dist:MEDIO_vis:NENHUM_tgt:none")

        # Salva o arquivo de Q-Table
        agent.save_q_table()
        self.assertTrue(os.path.exists(self.test_q_table_file))

        # Cria um novo agente carregando a tabela salva
        new_agent = QLearningAgent(filename=self.test_q_table_file)
        self.assertIn(state, new_agent.q_table)
        self.assertGreater(new_agent.q_table[state][action], 0.0)

    def test_arduino_bridge_mock(self):
        """Testa a ponte serial do Arduino em modo Mock/Emulado."""
        bridge = ArduinoBridge(mock=True)
        self.assertTrue(bridge.connect())
        self.assertTrue(bridge.send_command("L:90"))
        # Verifica se responde de forma simulada
        self.assertTrue(bridge.running)
        bridge.close()
        self.assertFalse(bridge.running)

    def test_humanoid_vision_mock(self):
        """Testa a detecção de visão em modo simulado/Mock."""
        vision = HumanoidVision()
        vision.mock_vision = True
        self.assertTrue(vision.initialize_vision())
        cx, cy, area, label = vision.detect_face_and_objects()
        self.assertIsInstance(cx, float)
        self.assertIsInstance(cy, float)
        self.assertIsInstance(area, float)
        self.assertIn(label, ["face", None])
        vision.release()

    def test_humanoid_gemini_voice_fallback(self):
        """Testa as respostas interativas locais em fallback."""
        voice = HumanoidGeminiVoice(api_key=None)
        voice.initialize()
        self.assertFalse(voice.initialized)

        # Teste resposta de fallback para 'Olá'
        response = voice.get_response("Olá robô")
        self.assertIn("Olá", response)

        # Teste resposta de fallback para 'quem é você'
        response = voice.get_response("Quem é você?")
        self.assertIn("robô humanoide", response)

    def test_reward_logic(self):
        """Testa se a função de recompensa do agente avalia corretamente as ações corretas/erradas."""
        robot = AutonomousHumanoidRobot()

        # Caso 1: Obstáculo próximo (< 20cm) e ação de desviar/recuar (4) -> Recompensa alta
        r1 = robot.calculate_reward(action=4, distance=15.0, cx=0.0, cy=0.0, label=None)
        self.assertEqual(r1, 20.0)

        # Caso 2: Obstáculo próximo e qualquer outra ação (ex: olhar esquerda 0) -> Penalidade
        r2 = robot.calculate_reward(action=0, distance=15.0, cx=0.0, cy=0.0, label=None)
        self.assertEqual(r2, -15.0)

        # Caso 3: Rosto na esquerda (cx < -0.3) e ação correta de olhar esquerda (0) -> Recompensa
        r3 = robot.calculate_reward(action=0, distance=60.0, cx=-0.5, cy=0.0, label="face")
        self.assertEqual(r3, 10.0)

if __name__ == '__main__':
    unittest.main()
