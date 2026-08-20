import os
import unittest
import tempfile
from humanoid_robot import (
    ArduinoBridge,
    QLearningAgent,
    VisionModule,
    GeminiVoiceModule,
    HumanoidRobotController
)


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_table_file = os.path.join(self.temp_dir.name, "test_q_table.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_arduino_bridge_mock(self):
        bridge = ArduinoBridge(mock=True)
        self.assertEqual(bridge.send_command("PING"), "OK:PING")
        self.assertEqual(bridge.get_distance(), 100.0)
        self.assertTrue(bridge.set_head_angles(90, 45))
        bridge.close()

    def test_q_learning_agent_persistence(self):
        actions = ["FORWARD", "BACKWARD", "LEFT", "RIGHT"]
        agent1 = QLearningAgent(actions=actions, filepath=self.q_table_file)

        state = ("CLEAR", True)
        action = agent1.choose_action(state)
        self.assertIn(action, actions)

        agent1.learn(state, "FORWARD", 10.0, ("VERY_CLOSE", False))
        self.assertTrue(os.path.exists(self.q_table_file))

        # Carregar em novo agente e testar persistência
        agent2 = QLearningAgent(actions=actions, filepath=self.q_table_file)
        state_key = str(state)
        self.assertIn(state_key, agent2.q_table)
        self.assertAlmostEqual(agent2.q_table[state_key]["FORWARD"], 1.0)

    def test_vision_module_mock(self):
        vision = VisionModule(mock=True)
        res = vision.detect_target()
        self.assertIn("object_detected", res)
        self.assertIn("center_offset_x", res)
        vision.close()

    def test_gemini_voice_module_offline(self):
        voice = GeminiVoiceModule(api_key=None)
        res = voice.respond("Olá robô")
        self.assertIn("Offline", res)

    def test_humanoid_controller_step(self):
        controller = HumanoidRobotController(mock_hardware=True, q_table_path=self.q_table_file)
        step_result = controller.step()

        self.assertIn("state", step_result)
        self.assertIn("action", step_result)
        self.assertIn("reward", step_result)
        self.assertIn("next_state", step_result)

        voice_res = controller.interact_voice("Tudo bem?")
        self.assertIsInstance(voice_res, str)

        controller.close()


if __name__ == "__main__":
    unittest.main()
