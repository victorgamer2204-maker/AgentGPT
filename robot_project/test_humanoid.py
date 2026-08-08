import unittest
import os
import json
import shutil
from humanoid_robot import RobotSerial, RobotQLearning, RobotVision

class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        # Configura caminho temporário para a tabela Q de teste
        self.test_q_table_path = "test_q_table.json"

    def tearDown(self):
        # Remove arquivos gerados por teste
        if os.path.exists(self.test_q_table_path):
            os.remove(self.test_q_table_path)

    def test_serial_simulation_connection(self):
        """Verifica se o gerenciador Serial inicia em modo simulação sem travar."""
        serial_mgr = RobotSerial(use_simulation=True)
        connected = serial_mgr.connect()
        self.assertTrue(connected)
        self.assertTrue(serial_mgr.is_connected)
        self.assertTrue(serial_mgr.running)

        # Testando envio de comandos simulados
        serial_mgr.send_servo_command(0, 90)
        self.assertEqual(serial_mgr.servo_angles[0], 90)

        serial_mgr.disconnect()
        self.assertFalse(serial_mgr.is_connected)

    def test_q_learning_behavior(self):
        """Verifica se o algoritmo de Q-Learning carrega, atualiza e persiste dados corretamente."""
        q_learn = RobotQLearning(filepath=self.test_q_table_path)

        # Estado inicial limpo
        state = q_learn.get_state(15) # Menor que 30cm -> "perto"
        self.assertEqual(state, "perto")

        # Escolha de ação (deve escolher uma ação válida [0, 1, 2])
        action = q_learn.choose_action(state)
        self.assertIn(action, [0, 1, 2])

        # Execução de aprendizado (Q-value de "perto" para a ação deve ser atualizado)
        q_learn.learn("perto", action, 10, "medio")
        self.assertNotEqual(q_learn.q_table["perto"][str(action)], 0.0)

        # Verifica se o arquivo JSON foi persistido
        self.assertTrue(os.path.exists(self.test_q_table_path))

        # Verifica carregamento a partir do arquivo persistido
        q_learn_loaded = RobotQLearning(filepath=self.test_q_table_path)
        self.assertEqual(q_learn_loaded.q_table["perto"][str(action)], q_learn.q_table["perto"][str(action)])

    def test_vision_initialization(self):
        """Verifica se a classe RobotVision inicializa sem erros estruturais."""
        vision = RobotVision()
        self.assertEqual(vision.camera_index, 0)
        self.assertFalse(vision.running)

if __name__ == "__main__":
    unittest.main()
