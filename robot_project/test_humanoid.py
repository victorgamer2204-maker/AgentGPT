import os
import json
import unittest
import tempfile
from unittest.mock import MagicMock, patch

from humanoid_robot import (
    RobotSerialInterface,
    QLearningAgent,
    VisionSystem,
    GeminiInteractiveAgent,
    HumanoidRobotDisplay,
    HumanoidRobotController
)


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_table_path = os.path.join(self.temp_dir.name, "test_q_table.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_serial_interface_mock(self):
        serial_if = RobotSerialInterface(mock=True)
        self.assertTrue(serial_if.send_servo(0, 90))
        self.assertEqual(serial_if.servo_angles[0], 90)

        # Clamp angle between 0 and 180
        serial_if.send_servo(0, 200)
        self.assertEqual(serial_if.servo_angles[0], 180)

        dist = serial_if.request_ping()
        self.assertEqual(dist, 999.0)
        serial_if.close()

    def test_q_learning_agent_persistence(self):
        agent = QLearningAgent(filename=self.q_table_path, epsilon=0.0)
        state = "dist:NEAR|target:NONE|grabbed:False"
        next_state = "dist:FAR|target:NONE|grabbed:False"

        # Initial Q-value
        self.assertEqual(agent.get_q_value(state, "AVOID_OBSTACLE"), 0.0)

        # Update Q-value
        agent.update(state, "AVOID_OBSTACLE", 10.0, next_state)
        self.assertGreater(agent.get_q_value(state, "AVOID_OBSTACLE"), 0.0)

        # Save and reload
        agent.save()
        self.assertTrue(os.path.exists(self.q_table_path))

        agent2 = QLearningAgent(filename=self.q_table_path, epsilon=0.0)
        self.assertAlmostEqual(
            agent.get_q_value(state, "AVOID_OBSTACLE"),
            agent2.get_q_value(state, "AVOID_OBSTACLE")
        )

    def test_vision_system_mock_frame(self):
        vision = VisionSystem()
        result = vision.process_frame(mock_frame=("CENTER", (100, 100)))
        self.assertEqual(result, ("CENTER", (100, 100)))

    def test_gemini_interactive_agent_fallback(self):
        agent = GeminiInteractiveAgent(api_key="")
        resp = agent.generate_response("Olá!", "Dist: 50cm")
        self.assertIn("Gemini offline", resp)

    def test_controller_distance_state_and_rewards(self):
        controller = HumanoidRobotController(mock=True)
        controller.rl_agent.filename = self.q_table_path

        self.assertEqual(controller.get_distance_state(10.0), "NEAR")
        self.assertEqual(controller.get_distance_state(30.0), "MEDIUM")
        self.assertEqual(controller.get_distance_state(100.0), "FAR")

        # Reward calculation check
        penalty = controller.compute_reward("NEAR", "MOVE_FORWARD", "NEAR", "NONE")
        self.assertLess(penalty, 0)

        reward_avoid = controller.compute_reward("NEAR", "AVOID_OBSTACLE", "MEDIUM", "NONE")
        self.assertGreater(reward_avoid, 0)

        # Execute single step
        controller.step()
        controller.shutdown()


if __name__ == "__main__":
    unittest.main()
