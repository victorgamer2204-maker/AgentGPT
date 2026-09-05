import os
import json
import unittest
import tempfile
from humanoid_robot import (
    SerialController,
    QLearningAgent,
    ComputerVisionSystem,
    GeminiVoiceAssistant,
    TabletInterface,
    HumanoidRobotController
)

class TestHumanoidRobot(unittest.TestCase):

    def test_serial_controller_mock(self):
        serial = SerialController(mock=True)
        self.assertTrue(serial.move("FORWARD"))
        self.assertTrue(serial.grab("CLOSE"))
        self.assertTrue(serial.set_head(90, 90))
        telemetry = serial.read_telemetry()
        self.assertIsNotNone(telemetry)
        self.assertTrue(telemetry.startswith("DIST:"))

    def test_q_learning_agent_persistence(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            agent = QLearningAgent(actions=["FORWARD", "LEFT", "RIGHT"], filepath=tmp_path)
            state = "SAFE_NO_OBJ"
            action = agent.choose_action(state)
            self.assertIn(action, ["FORWARD", "LEFT", "RIGHT"])

            # Aprenziagem
            agent.learn(state, "FORWARD", 10.0, "SAFE_NO_OBJ")
            self.assertIn(state, agent.q_table)
            self.assertAlmostEqual(agent.q_table[state]["FORWARD"], 1.0) # alpha=0.1 * 10 = 1.0

            # Carregar nova instancia da mesma tabela Q
            agent2 = QLearningAgent(actions=["FORWARD", "LEFT", "RIGHT"], filepath=tmp_path)
            self.assertIn(state, agent2.q_table)
            self.assertAlmostEqual(agent2.q_table[state]["FORWARD"], 1.0)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_computer_vision_system_simulated(self):
        vision = ComputerVisionSystem()
        res = vision.process_frame()
        self.assertIn("object_detected", res)
        self.assertIn("center_x", res)

    def test_gemini_voice_assistant_fallback(self):
        voice = GeminiVoiceAssistant(api_key="")
        response = voice.generate_response("Olá robô")
        self.assertIn("Robô Simulado", response)

    def test_tablet_interface(self):
        display = TabletInterface()
        display.set_expression("HAPPY", "Testando")
        self.assertEqual(display.expression, "HAPPY")
        face = display.render_ascii_face()
        self.assertIn("(^ - ^)", face)

    def test_humanoid_controller_step(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            robot = HumanoidRobotController(mock_hardware=True)
            robot.rl_agent.filepath = tmp_path

            res = robot.step()
            self.assertIn("state", res)
            self.assertIn("action", res)
            self.assertIn("reward", res)

            response = robot.interact_with_user("pega o objeto")
            self.assertIsNotNone(response)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
