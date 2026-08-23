"""
Suíte de Testes Unitários para o Robô Humanoide Autônomo.
"""

import os
import json
import unittest
from humanoid_robot import (
    ArduinoCommunicator,
    QLearningAgent,
    VisionSystem,
    GeminiVoiceAssistant,
    HumanoidRobotController
)


class TestArduinoCommunicator(unittest.TestCase):
    def setUp(self):
        self.arduino = ArduinoCommunicator(mock=True)

    def test_ping_mock(self):
        res = self.arduino.send_command("PING")
        data = json.loads(res)
        self.assertIn("dist_cm", data)
        self.assertIsInstance(data["dist_cm"], (int, float))

    def test_get_distance(self):
        dist = self.arduino.get_distance()
        self.assertGreaterEqual(dist, 0)

    def test_servo_command_mock(self):
        res = self.arduino.send_command("PAN:120")
        data = json.loads(res)
        self.assertEqual(data.get("servo"), "PAN")
        self.assertEqual(data.get("angle"), 120)

    def test_pick_command_mock(self):
        res = self.arduino.send_command("PICK")
        data = json.loads(res)
        self.assertEqual(data.get("action"), "PICK")
        self.assertEqual(data.get("status"), "COMPLETED")


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.test_q_file = "test_q_table.json"
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)
        self.agent = QLearningAgent(
            actions=["WALK", "AVOID_LEFT", "AVOID_RIGHT", "PICK"],
            q_table_file=self.test_q_file,
            epsilon=0.0  # Para escolhas determinísticas
        )

    def tearDown(self):
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)

    def test_state_key_generation(self):
        key1 = self.agent.get_state_key(10.0, True)
        self.assertEqual(key1, "VERY_CLOSE_TARGET_VISIBLE")

        key2 = self.agent.get_state_key(50.0, False)
        self.assertEqual(key2, "MEDIUM_NO_TARGET")

    def test_q_table_update_and_persistence(self):
        state = "CLOSE_TARGET_VISIBLE"
        action = "PICK"
        reward = 10.0
        next_state = "FAR_NO_TARGET"

        self.agent.update(state, action, reward, next_state)
        self.assertIn(state, self.agent.q_table)
        self.assertEqual(self.agent.q_table[state][action], 1.0)  # alpha=0.1 * 10 = 1.0

        # Testar persistência
        new_agent = QLearningAgent(
            actions=["WALK", "AVOID_LEFT", "AVOID_RIGHT", "PICK"],
            q_table_file=self.test_q_file
        )
        self.assertIn(state, new_agent.q_table)
        self.assertEqual(new_agent.q_table[state][action], 1.0)


class TestVisionSystem(unittest.TestCase):
    def setUp(self):
        self.vision = VisionSystem()

    def test_detect_target(self):
        found, coords = self.vision.detect_target_object()
        self.assertIsInstance(found, bool)
        if found:
            self.assertIsInstance(coords, tuple)
            self.assertEqual(len(coords), 2)


class TestGeminiVoiceAssistant(unittest.TestCase):
    def setUp(self):
        self.assistant = GeminiVoiceAssistant(api_key="")

    def test_offline_fallback(self):
        res = self.assistant.ask_gemini("Olá Robô")
        self.assertIn("Modo Offline", res)


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.controller = HumanoidRobotController()

    def test_autonomous_step(self):
        # Executa um ciclo autônomo e garante que não há exceções
        self.controller.autonomous_step()
        self.assertGreater(len(self.controller.rl_agent.q_table), 0)


if __name__ == "__main__":
    unittest.main()
