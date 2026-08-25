"""
test_humanoid.py - Suíte de Testes Unitários para o Robô Humanoide Autônomo
"""

import json
import os
import unittest
from humanoid_robot import SerialBridge, QLearningAgent, ComputerVisionModule, GeminiVoiceInteractive, HumanoidRobot


class TestSerialBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = SerialBridge(mock=True)

    def test_mock_commands(self):
        self.assertEqual(self.bridge.send_command("PING"), "DIST:45")
        self.assertEqual(self.bridge.send_command("GRAB"), "OK:GRAB")
        self.assertEqual(self.bridge.get_distance(), 45.0)

    def test_move_head(self):
        res = self.bridge.move_head(90, 45)
        self.assertEqual(res, "OK:SERVO:3,90;OK:SERVO:5,45")


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.test_file = "test_q_table.json"
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        self.agent = QLearningAgent(storage_file=self.test_file, epsilon=0.0) # 0.0 epsilon para ações determinísticas

    def tearDown(self):
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_choose_action_and_learn(self):
        state = "CLEAR_NO_OBJ"
        action = self.agent.choose_action(state)
        self.assertIn(action, self.agent.actions)

        # Atualizar aprendizado
        self.agent.learn(state, "WALK_FORWARD", 10.0, "CLEAR_NO_OBJ")
        self.assertGreater(self.agent.q_table[state]["WALK_FORWARD"], 0.0)

        # Testar persistência em JSON
        self.agent.save_memory()
        self.assertTrue(os.path.exists(self.test_file))

        # Carregar em novo agente
        new_agent = QLearningAgent(storage_file=self.test_file)
        self.assertEqual(new_agent.q_table[state]["WALK_FORWARD"], self.agent.q_table[state]["WALK_FORWARD"])


class TestComputerVisionModule(unittest.TestCase):
    def setUp(self):
        self.vision = ComputerVisionModule()

    def test_get_frame_and_detect(self):
        frame = self.vision.get_frame()
        self.assertIsNotNone(frame)
        self.assertEqual(len(frame.shape), 3)

        info = self.vision.detect_object(frame)
        self.assertIn("detected", info)
        self.assertIn("offset", info)


class TestGeminiVoiceInteractive(unittest.TestCase):
    def test_without_api_key(self):
        voice = GeminiVoiceInteractive(api_key="")
        response = voice.speak_and_think("Olá robô")
        self.assertIn("Modo Sem Chave Gemini", response)


class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.test_q_file = "test_robot_q.json"
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)
        self.robot = HumanoidRobot(mock_serial=True)
        self.robot.agent.storage_file = self.test_q_file

    def tearDown(self):
        self.robot.shutdown()
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)

    def test_step_execution(self):
        res = self.robot.step()
        self.assertIn("state", res)
        self.assertIn("action", res)
        self.assertIn("reward", res)
        self.assertIn("next_state", res)

    def test_calculate_reward(self):
        # Recompensa por desviar de obstáculo
        r1 = self.robot.calculate_reward("OBSTACLE_NO_OBJ", "AVOID_LEFT", "CLEAR_NO_OBJ")
        self.assertEqual(r1, 10.0)

        # Penalidade por colidir
        r2 = self.robot.calculate_reward("OBSTACLE_NO_OBJ", "WALK_FORWARD", "OBSTACLE_NO_OBJ")
        self.assertEqual(r2, -15.0)


if __name__ == "__main__":
    unittest.main()
