"""Provider-independent regression tests for the shared route solver."""
import unittest
from copy import deepcopy

from app.services.routing_optimizer import optimal_order


class RouteOrderingTests(unittest.TestCase):
    def test_closed_circuit(self):
        self.assertEqual(optimal_order([[0, 10, 1], [1, 0, 10], [1, 1, 0]]), [2, 1])

    def test_fixed_return_changes_optimal_sequence(self):
        matrix = [[0, 1, 1, 0], [1, 0, 1, 10], [10, 1, 0, 1], [0, 0, 0, 0]]
        snapshot = deepcopy(matrix)
        self.assertEqual(optimal_order(matrix, separate_return=True), [1, 2])
        self.assertEqual(matrix, snapshot)

    def test_return_is_not_a_visit_with_large_input(self):
        size = 14
        matrix = [[0 if i == j else 1 for j in range(size)] for i in range(size)]
        self.assertEqual(optimal_order(matrix, separate_return=True), list(range(1, 13)))

    def test_empty_and_single_stop(self):
        self.assertEqual(optimal_order([[0]]), [])
        self.assertEqual(optimal_order([[0, 1], [1, 0]], separate_return=True), [])
        self.assertEqual(optimal_order([[0, 1], [1, 0]]), [1])

    def test_invalid_matrix_is_rejected(self):
        for invalid in ([[0, 1]], [[0, -1], [1, 0]], [[0, float("nan")], [1, 0]]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                optimal_order(invalid)
