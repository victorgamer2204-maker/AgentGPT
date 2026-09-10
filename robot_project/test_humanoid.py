"""
Testes Unitários Automatizados para o Robô Humanoide Autônomo.
Cobre:
 - Communication Bridge (Serial mock)
 - Vision System (OpenCV com frame sintético)
 - Reinforcement Learning Agent & Q-Table Persistence
 - Gemini Brain (Modo fallback/offline)
 - Humanoid Robot Controller Step Loop
"""

import unittest
import os
import json
import tempfile
import numpy as np

from humanoid_robot import (
    SerialBridge,
    VisionSystem,
    ReinforcementLearningAgent,
    GeminiBrain,
    HumanoidRobotController
)


class TestHumanoidRobot(unittest.TestCase):

    def setUp(self):
        # Cria arquivo temporário para teste de persistência da Q-table
        self.temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        self.temp_file.close()
        self.q_table_path = self.temp_file.name

    def tearDown(self):
        if os.path.exists(self.q_table_path):
            os.remove(self.q_table_path)

    def test_serial_bridge_simulation(self):
        bridge = SerialBridge(simulation_mode=True)
        response = bridge.send_command("LOOK:90,90")
        self.assertIn("LOOK", response)

        telemetry = bridge.read_telemetry()
        self.assertEqual(telemetry["telemetry"], "DISTANCE")
        self.assertIn("cm", telemetry)
        bridge.close()

    def test_vision_system_detection(self):
        vision = VisionSystem(camera_index=0)
        # Cria um quadro com um círculo verde bem definido no centro (HSV verde: ~60)
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # BGR (0, 255, 0) é verde puro
        frame[200:280, 280:360] = [0, 255, 0]

        result = vision.detect_target_object(frame=frame)
        self.assertTrue(result["found"])
        self.assertGreater(result["area"], 0)
        self.assertAlmostEqual(result["error_x"], 0.0, delta=0.2)
        vision.release()

    def test_reinforcement_learning_agent(self):
        agent = ReinforcementLearningAgent(storage_path=self.q_table_path, alpha=0.5, gamma=0.9, epsilon=0.0)

        # Teste de aprendizado e atualização da Q-table
        state = (10.0, False, 0.0)  # Estado crítico de obstáculo próximo
        action = "MOVE_BACKWARD"
        reward = 5.0
        next_state = (50.0, False, 0.0)

        agent.learn(state, action, reward, next_state)

        # Verifica se o arquivo JSON da Q-table foi criado e salvo com sucesso
        self.assertTrue(os.path.exists(self.q_table_path))
        with open(self.q_table_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            self.assertIn("STATE:CRITICAL_NO_OBJ", data)
            self.assertEqual(data["STATE:CRITICAL_NO_OBJ"]["MOVE_BACKWARD"], 2.5)

    def test_gemini_brain_fallback(self):
        brain = GeminiBrain(api_key=None)
        response = brain.process_user_input("Olá robô")
        self.assertIn("Olá", response)

    def test_humanoid_controller_step(self):
        controller = HumanoidRobotController(
            serial_port="/dev/ttyUSB0",
            camera_index=0,
            q_table_file=self.q_table_path
        )
        step_res = controller.step()
        self.assertIn("distance_cm", step_res)
        self.assertIn("action_taken", step_res)
        self.assertIn("reward", step_res)

        speech_res = controller.interact_speech("Olha para a esquerda e pega o objeto")
        self.assertIsNotNone(speech_res)
        controller.shutdown()


if __name__ == "__main__":
    unittest.main()
