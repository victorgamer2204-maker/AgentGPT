import json
import os
import tempfile
import unittest
import numpy as np

from robot_project.humanoid_robot import (
    ArduinoController,
    GeminiVoiceInterface,
    HumanoidRobot,
    QLearningAgent,
    VisionSystem,
)


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_table_file = os.path.join(self.temp_dir.name, "test_q_table.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_arduino_mock_controller(self):
        controller = ArduinoController(use_mock=True)
        self.assertTrue(controller.ping())
        dist = controller.get_distance()
        self.assertEqual(dist, 35.0)
        pose_ok = controller.set_pose(90, 90, 90, 90, 0)
        self.assertTrue(pose_ok)
        controller.close()

    def test_q_learning_agent_persistence(self):
        agent = QLearningAgent(q_table_path=self.q_table_file, epsilon=0.0)
        state = "LIVRE_LONGE_SEM_ALVO"
        action = "OLHAR_FRENTE"

        agent.learn(state, action, reward=5.0, next_state="LIVRE_LONGE_ALVO_CENTRO")

        self.assertTrue(os.path.exists(self.q_table_file))

        # Carregar novo agente apontando para o mesmo arquivo
        agent2 = QLearningAgent(q_table_path=self.q_table_file, epsilon=0.0)
        q_vals = agent2.get_q_values(state)
        self.assertGreater(q_vals[action], 0.0)

    def test_vision_system(self):
        vision = VisionSystem()
        # Testar frame nulo
        res_null = vision.process_frame(None)
        self.assertFalse(res_null["target_found"])

        # Testar frame preto (sem objeto)
        black_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        res_black = vision.process_frame(black_frame)
        self.assertFalse(res_black["target_found"])

    def test_gemini_voice_interface(self):
        gemini = GeminiVoiceInterface(api_key="TEST_KEY")
        resp = gemini.process_user_speech("olha e pega")
        self.assertIn("visão", resp)
        payload = gemini.format_gemini_request("olha e pega")
        self.assertIn("contents", payload)
        self.assertEqual(payload["contents"][-1]["parts"][0]["text"], "olha e pega")

    def test_humanoid_robot_step(self):
        robot = HumanoidRobot(use_mock_arduino=True)
        robot.q_agent.q_table_path = self.q_table_file

        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        result = robot.run_step(frame)

        self.assertIn("state", result)
        self.assertIn("action", result)
        self.assertIn("reward", result)
        self.assertIn("distance", result)


if __name__ == "__main__":
    unittest.main()
