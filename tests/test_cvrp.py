"""Verifikasi terhadap oracle independen: permutasi penuh + semua titik pemisah."""
from dataclasses import replace
import itertools
import math
from pathlib import Path
import random
import threading
import unittest
from src.cvrp_solver import Dataset, load_dataset, solve, Cancelled


def oracle(data):
    best = math.inf
    n = len(data.ids)-1
    for order in itertools.permutations(range(1, n+1)):
        for cut in range(n+1):
            parts = (order[:cut], order[cut:])
            if any(sum(data.demands[j] for j in part) > cap for part, cap in zip(parts, data.capacities)):
                continue
            total = 0
            for part in parts:
                route = (0,) + part + (0,)
                total += sum(data.distances[a][b] for a, b in zip(route, route[1:]))
            best = min(best, total)
    return best


class SolverTests(unittest.TestCase):
    def verify(self, data, result):
        visited = []
        distance = 0
        for route in result['routes']:
            self.assertEqual(route['stops'][0], data.ids[0])
            self.assertEqual(route['stops'][-1], data.ids[0])
            visited.extend(route['stops'][1:-1])
            indices = [data.ids.index(i) for i in route['stops']]
            self.assertEqual(route['load'], sum(data.demands[i] for i in indices))
            self.assertLessEqual(route['load'], route['capacity'])
            cost = sum(data.distances[a][b] for a, b in zip(indices, indices[1:]))
            self.assertAlmostEqual(cost, route['distance_m'])
            distance += cost
        self.assertCountEqual(visited, data.ids[1:])
        self.assertAlmostEqual(distance, result['total_distance_m'])

    def test_asymmetric_random_instances_against_full_permutation_oracle(self):
        rng = random.Random(44)
        for n in range(1, 8):
            for trial in range(3):
                data = Dataset([f'N{i}' for i in range(n+1)], [], [],
                               [0]+[rng.randint(1, 4) for _ in range(n)],
                               ['V1', 'V2'], [n+3, n+3],
                               [[rng.randint(0, 100) if i != j else 0 for j in range(n+1)] for i in range(n+1)])
                expected = oracle(data)
                for algorithm in ('brute_force', 'pruning'):
                    with self.subTest(n=n, trial=trial, algorithm=algorithm):
                        if math.isinf(expected):
                            self.assertTrue(math.isinf(solve(data, algorithm)['total_distance_m']))
                        else:
                            result = solve(data, algorithm)
                            self.assertAlmostEqual(result['total_distance_m'], expected)
                            self.verify(data, result)

    def test_loaded_dataset_subset_agreement(self):
        data = load_dataset(Path(__file__).resolve().parents[1] / 'data' / 'surakarta')
        # Validasi dataset lengkap dilakukan lewat tools/validate_java_equivalence.py.
        data = replace(data, ids=data.ids[:7], names=data.names[:7], coordinates=data.coordinates[:7],
                       demands=data.demands[:7], distances=[row[:7] for row in data.distances[:7]])
        a, b = [solve(data, key) for key in ('brute_force', 'pruning')]
        for result in (a, b):
            self.verify(data, result)
        self.assertAlmostEqual(a['total_distance_m'], b['total_distance_m'])
        self.assertLess(b['states'], a['states'])
        self.assertGreater(b['pruned'], 0)

    def test_cancel(self):
        event = threading.Event()
        event.set()
        with self.assertRaises(Cancelled):
            solve(load_dataset(Path(__file__).resolve().parents[1] / 'data' / 'surakarta'), cancel=event)

    def test_infeasible_indivisible_demand(self):
        data = Dataset(['D', 'A', 'B', 'C'], [], [], [0, 4, 4, 4], ['V1', 'V2'], [6, 6],
                       [[0 if i == j else 1 for j in range(4)] for i in range(4)])
        for algorithm in ('brute_force', 'pruning'):
            self.assertTrue(math.isinf(solve(data, algorithm)['total_distance_m']))


if __name__ == '__main__':
    unittest.main()
