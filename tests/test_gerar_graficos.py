"""Verifica a interpretação das métricas, sem executar otimização."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from gerar_graficos import rank_layers, indicators


class MetricsTests(unittest.TestCase):
    def test_layers_use_global_union_and_remove_duplicates(self):
        layers, count = rank_layers([(1, 3), (2, 2), (3, 1), (2, 3), (3, 2), (3, 3), (1, 3)])
        self.assertEqual(count, 3)
        self.assertEqual(layers, {(1, 3): 1, (2, 2): 1, (3, 1): 1,
                                  (2, 3): 2, (3, 2): 2, (3, 3): 3})

    def test_miranda_table_normalizes_by_front_size(self):
        points = [(i, 20-i) for i in range(9)]
        layers = {p: 1 if i < 8 else 2 for i, p in enumerate(points)}
        result = indicators(points, layers, 11, {'ideal': [0, 0], 'nadir': [20, 20]})
        self.assertAlmostEqual(result['z'], 98 / 9)

    def test_participation_denominator_is_first_layer(self):
        points = [(1, 3), (2, 2), (3, 1)]
        layers, count = rank_layers(points)
        result = indicators(points[:1], layers, count, {'ideal': [1, 1], 'nadir': [3, 3]})
        self.assertAlmostEqual(result['participacao'], 1 / 3)
        self.assertEqual(result['z'], 1)

    def test_empty_front_and_zero_hv_are_different(self):
        reference = {'ideal': [0, 0], 'nadir': [1, 1]}
        self.assertIsNone(indicators([], {}, 0, reference)['hv'])
        result = indicators([(2, 2)], {(2, 2): 1}, 1, reference)
        self.assertEqual(result['hv'], 0)
        self.assertEqual(result['z'], 1)


if __name__ == '__main__':
    unittest.main()
