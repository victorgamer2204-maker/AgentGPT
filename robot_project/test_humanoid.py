"""
Testes Unitários do Robô Humanoide Autônomo
"""

import os
import json
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from humanoid_robot import QLearningAgent, SerialBridge, VisionSystem, GeminiVoiceBrain, HumanoidRobot


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.temp_file.close()
        self.actions = ["forward", "turn_left", "grab", "stop"]
        self.agent = QLearningAgent(actions=self.actions, filepath=self.temp_file.name)

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)

    def test_initialization_and_choose_action(self):
        action = self.agent.choose_action("CLEAR_NO_TARGET")
        self.assertIn(action, self.actions)

    def test_learning_updates_q_table_and_saves(self):
        state = "CLEAR_NO_TARGET"
        action = "forward"
        self.agent.learn(state, action, reward=10.0, next_state="CLEAR_TARGET_CENTER")

        q_vals = self.agent.get_q_values(state)
        self.assertGreater(q_vals[action], 0.0)

        # Verificar persistência
        new_agent = QLearningAgent(actions=self.actions, filepath=self.temp_file.name)
        new_q_vals = new_agent.get_q_values(state)
        self.assertEqual(new_q_vals[action], q_vals[action])


class TestSerialBridge(unittest.TestCase):
    def test_simulated_mode(self):
        bridge = SerialBridge(simulated=True)
        self.assertTrue(bridge.move_servo(0, 90))
        self.assertTrue(bridge.execute_action("grab"))
        telemetry = bridge.read_telemetry()
        self.assertIsNotNone(telemetry)
        self.assertTrue(telemetry.startswith("DIST:"))
        bridge.close()


class TestVisionSystem(unittest.TestCase):
    def test_simulated_vision(self):
        vision = VisionSystem(simulated=True)
        detected, cx, cy, shape = vision.detect_target()
        self.assertIsInstance(detected, bool)
        self.assertEqual(shape, (480, 640))
        vision.release()


class TestGeminiVoiceBrain(unittest.TestCase):
    def test_simulated_chat_without_api_key(self):
        brain = GeminiVoiceBrain(api_key="")
        res = brain.chat("Olá")
        self.assertIn("[Gemini Simulado]", res)

    @patch("urllib.request.urlopen")
    def test_gemini_api_call(self, mock_urlopen):
        mock_response = MagicMock()
        response_data = {
            "candidates": [{
                "content": {
                    "parts": [{"text": "Ola criador!"}]
                }
            }]
        }
        mock_response.read.return_value = json.dumps(response_data).encode('utf-8')
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        brain = GeminiVoiceBrain(api_key="FAKE_KEY")
        res = brain.chat("Ola")
        self.assertEqual(res, "Ola criador!")


class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.temp_file.close()

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)

    def test_robot_step_execution(self):
        robot = HumanoidRobot(simulated=True)
        robot.rl_agent.filepath = self.temp_file.name
        res = robot.step()

        self.assertIn("state", res)
        self.assertIn("action", res)
        self.assertIn("reward", res)
        self.assertIn("distance", res)

        robot.shutdown()


if __name__ == "__main__":
    unittest.main()
