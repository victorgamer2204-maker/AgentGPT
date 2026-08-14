import unittest
import os
import json
import shutil
from humanoid_robot import QLearningController, RobotSerialInterface, HumanoidRobot

class TestQLearningController(unittest.TestCase):
    def setUp(self):
        self.test_q_table_path = "test_q_table.json"
        self.actions = ['FRENTE', 'RE', 'OLHAR_ESQ', 'OLHAR_DIR', 'PE_ESQ', 'PE_DIR']
        # Remove arquivo de teste se sobrou de execuções anteriores
        if os.path.exists(self.test_q_table_path):
            os.remove(self.test_q_table_path)

    def tearDown(self):
        if os.path.exists(self.test_q_table_path):
            os.remove(self.test_q_table_path)

    def test_initialization_and_saving(self):
        controller = QLearningController(actions=self.actions, q_table_path=self.test_q_table_path)
        self.assertEqual(controller.q_table, {})

        # Faz uma escolha de ação, o que deve inicializar os valores Q para o estado
        action = controller.choose_action('LONGE', 'NAO')
        self.assertIn(action, self.actions)

        state_key = controller._get_state_key('LONGE', 'NAO')
        q_vals = controller.get_q_values(state_key)
        self.assertEqual(len(q_vals), len(self.actions))

        # Aprende algo e testa a persistência do JSON
        controller.learn('LONGE', 'NAO', 'FRENTE', 10.0, 'LONGE', 'CENTRO')
        self.assertTrue(os.path.exists(self.test_q_table_path))

        # Carrega uma nova instância e verifica se os dados persistiram
        new_controller = QLearningController(actions=self.actions, q_table_path=self.test_q_table_path)
        self.assertIn(state_key, new_controller.q_table)
        self.assertGreater(new_controller.q_table[state_key]['FRENTE'], 0)


class TestRobotSerialInterface(unittest.TestCase):
    def test_mock_serial_get_distance(self):
        serial_iface = RobotSerialInterface(mock=True)
        serial_iface.connect()
        # No modo simulado, get_distance deve retornar inteiros válidos
        dist = serial_iface.get_distance()
        self.assertIsInstance(dist, int)
        self.assertTrue(0 <= dist <= 999)
        serial_iface.close()


class TestHumanoidRobot(unittest.TestCase):
    def setUp(self):
        self.test_q_table_path = "test_q_table_humanoid.json"
        if os.path.exists(self.test_q_table_path):
            os.remove(self.test_q_table_path)

    def tearDown(self):
        if os.path.exists(self.test_q_table_path):
            os.remove(self.test_q_table_path)

    def test_reward_mechanics(self):
        robot = HumanoidRobot(mock_serial=True)
        robot.rl.q_table_path = self.test_q_table_path

        # Recompensa alta por sair de MUITO_PERTO para LONGE/PERTO ao desviar
        reward_avoid = robot.calculate_reward('RE', 'MUITO_PERTO', 'PERTO', 'NAO', 'NAO')
        self.assertEqual(reward_avoid, 20)

        # Penalização por colisão
        reward_collision = robot.calculate_reward('FRENTE', 'PERTO', 'MUITO_PERTO', 'NAO', 'NAO')
        self.assertEqual(reward_collision, -15)

        # Recompensa por encontrar face centralizada
        reward_face = robot.calculate_reward('OLHAR_ESQ', 'LONGE', 'LONGE', 'ESQUERDA', 'CENTRO')
        self.assertEqual(reward_face, 27) # 12 (por ser centro) + 15 (por alinhar) + 5 (por andar/frente longe, mas aqui acao foi OLHAR_ESQ) => 27

    def test_full_iteration_step(self):
        robot = HumanoidRobot(mock_serial=True)
        robot.rl.q_table_path = self.test_q_table_path
        robot.initialize()

        # Executa um ciclo completo e verifica se a Q-table salvou a nova experiência
        robot.run_one_iteration()
        self.assertTrue(len(robot.rl.q_table) > 0)
        robot.shutdown()


if __name__ == "__main__":
    unittest.main()
