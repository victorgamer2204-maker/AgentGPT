import os
import unittest
import tempfile
import json
import numpy as np

from humanoid_robot import (
    RobotHardwareBridge,
    PersistentQLearningAgent,
    ComputerVisionSystem,
    GeminiVoiceController,
    AutonomousHumanoidRobot
)


class TestHardwareBridge(unittest.TestCase):
    def setUp(self):
        self.bridge = RobotHardwareBridge(mock=True)

    def test_servo_command(self):
        resp = self.bridge.set_servo(3, 120)
        self.assertEqual(resp, "ACK:SERVO:3=120")
        self.assertEqual(self.bridge.servo_positions['head_pan'], 120)

    def test_pose_command(self):
        resp = self.bridge.set_pose(90, 80, 70, 60, 50, 40)
        self.assertEqual(resp, "ACK:POS_UPDATED")
        self.assertEqual(self.bridge.servo_positions['head_tilt'], 80)
        self.assertEqual(self.bridge.servo_positions['grip_right'], 40)

    def test_distance_reading(self):
        self.bridge.last_distance_cm = 25.5
        dist = self.bridge.get_distance()
        self.assertEqual(dist, 25.5)


class TestPersistentQLearning(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.temp_file.close()
        self.actions = ["look_left", "look_right", "avoid_obstacle"]
        self.agent = PersistentQLearningAgent(
            actions=self.actions,
            storage_file=self.temp_file.name,
            epsilon=0.0 # Epsilon 0 para escolha determinística
        )

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)

    def test_q_table_persistence_and_learning(self):
        state = "dist_near_vision_no_object"
        action = "avoid_obstacle"
        reward = 10.0
        next_state = "dist_far_vision_no_object"

        self.agent.learn(state, action, reward, next_state)

        # Verifica se gravou no arquivo JSON
        with open(self.temp_file.name, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.assertIn(state, data)
        self.assertGreater(data[state][action], 0.0)

        # Recarrega novo agente usando o mesmo arquivo
        new_agent = PersistentQLearningAgent(actions=self.actions, storage_file=self.temp_file.name)
        self.assertEqual(new_agent.q_table[state][action], self.agent.q_table[state][action])


class TestComputerVision(unittest.TestCase):
    def setUp(self):
        self.vision = ComputerVisionSystem()

    def test_mock_frame_generation(self):
        frame = self.vision.capture_frame()
        self.assertIsNotNone(frame)
        self.assertEqual(frame.shape, (300, 300, 3))

    def test_target_detection_on_empty_frame(self):
        frame = np.zeros((300, 300, 3), dtype=np.uint8)
        found, cx, cy, obj_state = self.vision.detect_target_object(frame)
        self.assertFalse(found)
        self.assertEqual(obj_state, "no_object")


class TestGeminiController(unittest.TestCase):
    def test_fallback_response(self):
        controller = GeminiVoiceController(api_key="")
        resp = controller.generate_response("Olá robô")
        self.assertIn("Resposta Simulada", resp)


class TestAutonomousRobot(unittest.TestCase):
    def setUp(self):
        self.robot = AutonomousHumanoidRobot()

    def test_robot_autonomous_step(self):
        initial_q_size = len(self.robot.rl_agent.q_table)
        self.robot.run_autonomous_step()
        self.assertGreaterEqual(len(self.robot.rl_agent.q_table), initial_q_size)

    def test_draw_tablet_face(self):
        self.robot.current_expression = "HAPPY"
        face = self.robot.draw_tablet_face()
        self.assertEqual(face, " ( ^ _ ^ ) ")


if __name__ == "__main__":
    unittest.main()
