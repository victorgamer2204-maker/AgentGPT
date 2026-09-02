import os
import json
import unittest
from humanoid_robot import (
    HardwareBridge,
    ComputerVisionSystem,
    VoiceAndAIModule,
    QLearningAgent,
    HumanoidRobotController,
    MockSerial
)

class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.test_q_file = "test_q_table.json"
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)

    def tearDown(self):
        if os.path.exists(self.test_q_file):
            os.remove(self.test_q_file)

    def test_mock_serial_and_hardware_bridge(self):
        bridge = HardwareBridge(mock=True)
        self.assertIsInstance(bridge.conn, MockSerial)

        # Test PING
        resp = bridge.send_command("PING")
        self.assertEqual(resp, "PONG")

        # Test Distance
        dist = bridge.get_distance()
        self.assertGreaterEqual(dist, 0)

        # Test Movement Command
        move_resp = bridge.move("FORWARD")
        self.assertEqual(move_resp, "OK")

        # Test Servo Command
        servo_resp = bridge.set_servo(0, 90)
        self.assertEqual(servo_resp, "OK")

    def test_computer_vision_mock(self):
        cv_sys = ComputerVisionSystem(mock=True)
        frame_info = cv_sys.process_frame()
        self.assertIn("detected_object", frame_info)
        self.assertIn("center_x", frame_info)
        self.assertIn("center_y", frame_info)

    def test_q_learning_agent_persistence(self):
        actions = ["FORWARD", "BACKWARD", "LEFT"]
        agent = QLearningAgent(actions=actions, q_table_file=self.test_q_file)

        state = "DIST_PERTO_OBJ_obstaculo"
        action = agent.choose_action(state)
        self.assertIn(action, actions)

        # Atualiza a Q-table
        agent.learn(state, "BACKWARD", 10.0, "DIST_LIVRE_OBJ_none")
        self.assertGreater(agent.get_q_value(state, "BACKWARD"), 0.0)

        # Verifica a gravação em disco
        self.assertTrue(os.path.exists(self.test_q_file))

        # Carrega um novo agente e verifica se a memória persistente foi recuperada
        agent2 = QLearningAgent(actions=actions, q_table_file=self.test_q_file)
        self.assertEqual(agent2.get_q_value(state, "BACKWARD"), agent.get_q_value(state, "BACKWARD"))

    def test_voice_and_ai_module(self):
        voice = VoiceAndAIModule(api_key=None)
        res = voice.query_gemini("Olá robô")
        self.assertIn("IA local", res)

    def test_robot_controller_autonomous_step(self):
        controller = HumanoidRobotController(mock_hardware=True)
        controller.agent.q_table_file = self.test_q_file

        action, reward = controller.autonomous_step()
        self.assertIn(action, controller.ACTIONS)
        self.assertIsInstance(reward, float)


if __name__ == "__main__":
    unittest.main()
