"""Provider-independent regression tests for the shared route solver."""
import unittest
from copy import deepcopy
from itertools import permutations
from random import Random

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

    def test_asymmetric_routes_match_exhaustive_search(self):
        random = Random(20261228)
        for separate_return in (False, True):
            for count in range(7):
                size = count + (2 if separate_return else 1)
                end = size - 1 if separate_return else 0
                for sample in range(3):
                    matrix = [[0 if i == j else random.randrange(1, 100)
                               for j in range(size)] for i in range(size)]

                    def route_cost(order):
                        route = (0, *order, end)
                        return sum(matrix[a][b] for a, b in zip(route, route[1:]))

                    expected = min(permutations(range(1, count + 1)),
                                   key=lambda order: (route_cost(order), order))
                    with self.subTest(separate_return=separate_return, count=count, sample=sample):
                        self.assertEqual(optimal_order(matrix, separate_return=separate_return), list(expected))

    def test_exact_and_heuristic_boundary_preserves_all_stops(self):
        for count in (10, 11):
            for separate_return in (False, True):
                size = count + (2 if separate_return else 1)
                matrix = [[0 if i == j else 100 for j in range(size)] for i in range(size)]
                for i in range(count):
                    matrix[i][i + 1] = 1
                matrix[count][size - 1 if separate_return else 0] = 1
                with self.subTest(count=count, separate_return=separate_return):
                    self.assertEqual(optimal_order(matrix, separate_return=separate_return),
                                     list(range(1, count + 1)))

    def test_separate_return_matches_legacy_folded_matrix(self):
        random = Random(42)
        for count in (1, 6, 10, 11, 12):
            size = count + 2
            matrix = [[0 if i == j else random.randrange(1, 100)
                       for j in range(size)] for i in range(size)]
            folded = [row[:-1] for row in matrix[:-1]]
            for i in range(1, len(folded)):
                folded[i][0] = matrix[i][-1]
            with self.subTest(count=count):
                self.assertEqual(optimal_order(matrix, separate_return=True), optimal_order(folded))
