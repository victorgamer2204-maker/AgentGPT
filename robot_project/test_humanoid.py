"""
Suíte de Testes Unitários para o Robô Humanoide
================================================
Testa a ponte de comunicação Arduino, visão computacional,
agente Q-Learning com persistência em JSON, e integração Gemini.
"""

import json
import os
import tempfile
import unittest

from humanoid_robot import (
    ArduinoBridge,
    VisionSystem,
    QLearningAgent,
    GeminiVoiceAgent,
    HumanoidRobot
)


class TestArduinoBridge(unittest.TestCase):
    """Testes para a interface Serial do Arduino Nano."""

    def test_mock_bridge_commands(self):
        bridge = ArduinoBridge(mock=True)
        res = bridge.send_command("PING")
        self.assertIn("MOCK_ACK", res)

        set_joint_res = bridge.set_joint_angles(90, 90, 45, 135, 10, 10)
        self.assertTrue(set_joint_res)

        servo_res = bridge.set_single_servo(0, 120)
        self.assertTrue(servo_res)

        dist = bridge.read_distance()
        self.assertIsInstance(dist, float)
        bridge.close()


class TestVisionSystem(unittest.TestCase):
    """Testes para o módulo de visão computacional."""

    def test_capture_and_detect(self):
        vision = VisionSystem(camera_index=0)
        ret, frame = vision.capture_frame()
        self.assertTrue(ret)

        # Processamento de detecção de cores em frame simulado
        target = vision.detect_target_object(frame)
        # Em frame totalmente preto sintético, nenhum objeto vermelho deve ser encontrado
        self.assertIsNone(target)
        vision.release()


class TestQLearningAgent(unittest.TestCase):
    """Testes para Aprendizado por Reforço e Persistência JSON."""

    def setUp(self):
        self.tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.tmp_file.close()

    def tearDown(self):
        if os.path.exists(self.tmp_file.name):
            os.remove(self.tmp_file.name)

    def test_q_table_persistence(self):
        agent = QLearningAgent(storage_filepath=self.tmp_file.name, epsilon=0.0)

        state = "CLOSE|TARGET_CENTER|REACHABLE"
        action = "GRAB_OBJECT"

        # Tabela deve iniciar vazia
        self.assertEqual(len(agent.q_table), 0)

        # Atualiza valor Q
        agent.update(state, action, reward=10.0, next_state="MEDIUM|TARGET_CENTER|REACHABLE")
        self.assertIn(state, agent.q_table)
        self.assertGreater(agent.q_table[state][action], 0.0)

        # Recarrega a partir do arquivo JSON salvo
        agent2 = QLearningAgent(storage_filepath=self.tmp_file.name, epsilon=0.0)
        self.assertIn(state, agent2.q_table)
        self.assertEqual(agent2.q_table[state][action], agent.q_table[state][action])

    def test_choose_action(self):
        agent = QLearningAgent(storage_filepath=self.tmp_file.name, epsilon=0.0)
        state = "FAR|NO_TARGET|NO_AREA"
        action = agent.choose_action(state)
        self.assertIn(action, QLearningAgent.ACTIONS)


class TestGeminiVoiceAgent(unittest.TestCase):
    """Testes para o agente conversacional Gemini."""

    def test_offline_fallback(self):
        agent = GeminiVoiceAgent(api_key="")
        response = agent.chat("Olá robô")
        self.assertIn("Recebi sua mensagem", response)


class TestHumanoidRobotIntegration(unittest.TestCase):
    """Testes de integração completa do robô humanoide."""

    def test_autonomous_cycle(self):
        robot = HumanoidRobot(mock_serial=True)
        try:
            res = robot.step_autonomous_cycle()
            self.assertIn("state", res)
            self.assertIn("action", res)
            self.assertIn("reward", res)
            self.assertIn(res["action"], QLearningAgent.ACTIONS)
        finally:
            robot.shutdown()


if __name__ == "__main__":
    unittest.main()
