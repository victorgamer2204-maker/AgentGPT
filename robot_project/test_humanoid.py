import unittest
import os
import json
import shutil
import tempfile
import numpy as np

from humanoid_robot import (
    QLearningAgent,
    SerialCommunicator,
    ComputerVisionModule,
    GeminiVoiceAssistant,
    HumanoidRobotController
)


class TestQLearningAgent(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.storage_file = os.path.join(self.test_dir, "test_q_table.json")
        self.agent = QLearningAgent(actions=[0, 1, 2, 3], storage_file=self.storage_file)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_initial_q_values(self):
        state = "CLEAR"
        chosen_action = self.agent.choose_action(state)
        self.assertIn(chosen_action, [0, 1, 2, 3])
        self.assertIn(state, self.agent.q_table)

    def test_learn_and_persistence(self):
        state = "OBSTACLE_NEAR"
        action = 1
        reward = 10.0
        next_state = "CLEAR"

        self.agent.learn(state, action, reward, next_state)
        self.agent.save_q_table()

        self.assertTrue(os.path.exists(self.storage_file))

        # Carrega em novo agente
        new_agent = QLearningAgent(actions=[0, 1, 2, 3], storage_file=self.storage_file)
        self.assertIn(state, new_agent.q_table)
        self.assertGreater(new_agent.q_table[state][str(action)], 0.0)


class TestSerialCommunicator(unittest.TestCase):
    def test_simulation_fallback(self):
        serial_comm = SerialCommunicator(port="/dev/non_existent_port")
        self.assertIsNone(serial_comm.serial_conn)
        self.assertTrue(serial_comm.send_servo_command(3, 90))
        self.assertEqual(serial_comm.read_sensor_data(), 999.0)


class TestComputerVisionModule(unittest.TestCase):
    def setUp(self):
        self.vision = ComputerVisionModule()

    def test_detect_target_object(self):
        # Cria imagem preta sintética com um quadrado verde no centro
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # BGR: Verde é (0, 255, 0)
        frame[200:280, 300:380] = [0, 255, 0]

        target = self.vision.detect_target_object(frame)
        self.assertIsNotNone(target)
        cx, cy, area = target
        self.assertTrue(320 <= cx <= 360)
        self.assertTrue(220 <= cy <= 260)
        self.assertGreater(area, 300)


class TestHumanoidRobotController(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.storage_file = os.path.join(self.test_dir, "test_q_table.json")
        self.controller = HumanoidRobotController(serial_port="/dev/non_existent_port")
        self.controller.rl_agent.storage_file = self.storage_file

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_get_state(self):
        state_obstacle = self.controller.get_state(distance=15.0, vision_target=None)
        self.assertEqual(state_obstacle, "OBSTACLE_NEAR")

        state_target_left = self.controller.get_state(distance=50.0, vision_target=(150, 200, 1000))
        self.assertEqual(state_target_left, "TARGET_LEFT")

        state_target_center = self.controller.get_state(distance=50.0, vision_target=(320, 200, 1000))
        self.assertEqual(state_target_center, "TARGET_CENTER")

        state_clear = self.controller.get_state(distance=50.0, vision_target=None)
        self.assertEqual(state_clear, "CLEAR")

    def test_run_step(self):
        result = self.controller.run_step()
        self.assertIn("state", result)
        self.assertIn("action", result)
        self.assertIn("reward", result)


if __name__ == "__main__":
    unittest.main()
