import unittest
import os
import json
import shutil
import tempfile
from humanoid_robot import QLearningAgent, HumanoidRobotController, SerialBridge

class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.memory_file = os.path.join(self.test_dir, "test_q_table.json")
        self.actions = ["FORWARD", "BACKWARD", "LEFT", "RIGHT", "STOP", "GRAB", "RELEASE", "LOOK_CENTER", "LOOK_LEFT", "LOOK_RIGHT"]

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_q_learning_initialization(self):
        agent = QLearningAgent(actions=self.actions, memory_file=self.memory_file)
        self.assertEqual(agent.q_table, {})

    def test_q_learning_persistence(self):
        agent = QLearningAgent(actions=self.actions, memory_file=self.memory_file)
        state = "dist:NEAR|target:True|pos:CENTER"
        action = "FORWARD"
        agent.learn(state, action, reward=10.0, next_state="dist:GRAB_ZONE|target:True|pos:CENTER")

        self.assertTrue(os.path.exists(self.memory_file))

        # Carrega em novo agente
        new_agent = QLearningAgent(actions=self.actions, memory_file=self.memory_file)
        self.assertIn(state, new_agent.q_table)
        self.assertGreater(new_agent.q_table[state][action], 0.0)

    def test_distance_zones(self):
        robot = HumanoidRobotController()
        self.assertEqual(robot.get_distance_zone(10.0), "DANGER_CLOSE")
        self.assertEqual(robot.get_distance_zone(25.0), "GRAB_ZONE")
        self.assertEqual(robot.get_distance_zone(50.0), "NEAR")
        self.assertEqual(robot.get_distance_zone(120.0), "FAR")

    def test_reward_calculation(self):
        robot = HumanoidRobotController()
        # Testar recompensa ao evitar desvio em zona de perigo
        reward_avoid = robot.calculate_reward(10.0, 15.0, "BACKWARD", False, "DANGER_CLOSE")
        reward_collide = robot.calculate_reward(10.0, 5.0, "FORWARD", False, "DANGER_CLOSE")
        self.assertGreater(reward_avoid, reward_collide)

        # Testar recompensa de pega
        reward_grab = robot.calculate_reward(25.0, 25.0, "GRAB", True, "GRAB_ZONE")
        self.assertGreater(reward_grab, 0.0)

    def test_robot_step_cycle(self):
        robot = HumanoidRobotController()
        robot.agent.memory_file = self.memory_file
        result = robot.step()
        self.assertIn("state", result)
        self.assertIn("action", result)
        self.assertIn("reward", result)
        self.assertIn("distance", result)
        self.assertIn(result["action"], self.actions)

if __name__ == "__main__":
    unittest.main()
