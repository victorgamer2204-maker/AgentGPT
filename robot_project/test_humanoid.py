"""
test_humanoid.py
Testes unitários para o controlador do Robô Humanoide Autônomo.
"""

import os
import unittest
import json
import tempfile
from humanoid_robot import HumanoidRobotController, QLearningBrain, SerialInterface, GeminiVoiceAssistant, ComputerVisionModule


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        # Utiliza arquivo temporário para não afetar q_table real nos testes
        self.temp_dir = tempfile.TemporaryDirectory()
        self.q_table_path = os.path.join(self.temp_dir.name, "test_q_table.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_serial_interface_simulation(self):
        serial_if = SerialInterface(simulation=True)
        self.assertTrue(serial_if.simulation)
        ping_resp = serial_if.send_command("PING")
        self.assertEqual(ping_resp, "DIST:45")
        look_resp = serial_if.send_command("LOOK:90,90")
        self.assertEqual(look_resp, "ACK:LOOK:90,90")

    def test_q_learning_brain_persistence(self):
        brain = QLearningBrain(filepath=self.q_table_path)
        self.assertEqual(brain.q_table, {})

        # Testar aprendizado e atualização de valor Q
        brain.learn("CLEAR_NO_TARGET", "MOVE_FORWARD", 10.0, "CLEAR_NO_TARGET")
        self.assertIn("CLEAR_NO_TARGET", brain.q_table)
        self.assertGreater(brain.q_table["CLEAR_NO_TARGET"]["MOVE_FORWARD"], 0.0)

        # Verificar persistência carregando um novo objeto apontando pro mesmo arquivo
        brain2 = QLearningBrain(filepath=self.q_table_path)
        self.assertIn("CLEAR_NO_TARGET", brain2.q_table)
        self.assertEqual(brain.q_table["CLEAR_NO_TARGET"]["MOVE_FORWARD"], brain2.q_table["CLEAR_NO_TARGET"]["MOVE_FORWARD"])

    def test_gemini_voice_assistant(self):
        assistant = GeminiVoiceAssistant(api_key="")
        response = assistant.chat("Olá")
        self.assertIn("[Gemini Simulação]", response)

    def test_computer_vision_module(self):
        vision = ComputerVisionModule()
        result = vision.process_frame()
        self.assertIn("target_detected", result)
        self.assertIn("message", result)
        vision.release()

    def test_humanoid_robot_controller_step(self):
        robot = HumanoidRobotController(simulation=True)
        robot.brain.filepath = self.q_table_path

        # Testar envio de comandos no robô
        look_res = robot.look(90, 45)
        self.assertEqual(look_res, "ACK:LOOK:90,45")

        grab_res = robot.grab(100)
        self.assertEqual(grab_res, "ACK:ARM:100")

        # Testar ciclo de um passo autônomo
        state, action, reward, next_state = robot.step()
        self.assertIsNotNone(state)
        self.assertIsNotNone(action)
        self.assertIsInstance(reward, float)
        self.assertIsNotNone(next_state)


if __name__ == '__main__':
    unittest.main()
