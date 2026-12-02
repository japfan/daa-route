import itertools
import math
from pathlib import Path
import tkinter as tk
import unittest
from src.cvrp_solver import load_dataset, search_route
from src.search_animation import build_demo, SearchAnimation


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_dataset(Path(__file__).resolve().parents[1] / 'data' / 'surakarta')

    def test_demo_matches_exhaustive_oracle_and_skipped_subtrees(self):
        data = self.data
        members, traces, results = build_demo(data)
        def cost(order):
            p = (0,)+tuple(order)+(0,)
            return sum(data.distances[a][b] for a, b in zip(p, p[1:]))
        optimum = min(cost(p) for p in itertools.permutations(members))
        for algorithm, events in traces.items():
            self.assertAlmostEqual(results[algorithm][0], optimum)
            self.assertEqual(results[algorithm], search_route(data, members, algorithm))
            self.assertEqual(events[0]['kind'], 'start')
            self.assertEqual(events[-1]['kind'], 'done')
            self.assertEqual(events[-1]['states'], sum(e['kind'] in ('visit', 'prune', 'complete', 'improve') for e in events))
            finite = [e['best'] for e in events if math.isfinite(e['best'])]
            self.assertEqual(finite, sorted(finite, reverse=True))
            for index, event in enumerate(events):
                if event['kind'] != 'prune':
                    continue
                self.assertGreater(event['bound'], event['best'])
                # Bahkan completion termurah dalam cabang ini tidak lebih baik.
                suffix_costs = []
                for suffix in itertools.permutations(event['remaining']):
                    path = event['path']+suffix+(0,)
                    suffix_costs.append(sum(data.distances[a][b] for a, b in zip(path, path[1:])))
                self.assertLessEqual(event['bound'], min(suffix_costs)+1e-8)
                for later in events[index+1:]:
                    if later['kind'] in ('visit', 'prune', 'complete', 'improve'):
                        self.assertNotEqual(later['path'][:len(event['path'])], event['path'])
        self.assertEqual(traces['brute_force'][-1]['complete_routes'], math.factorial(len(members)))
        self.assertLess(traces['pruning'][-1]['states'], traces['brute_force'][-1]['states'])
        self.assertGreater(traces['pruning'][-1]['pruned'], 0)

    def test_invalid_demo_size(self):
        for count in (0, 5):
            with self.assertRaises(ValueError):
                build_demo(self.data, count)

    def test_play_pause_step_reset_finish_and_change_dataset(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry('1160x600')
        view = SearchAnimation(root)
        view.pack(fill='both', expand=True)
        view.set_data(self.data)
        root.update()
        view.single_step()
        self.assertEqual(view.cursor, 1)
        view.toggle()
        self.assertTrue(view.running)
        self.assertIsNotNone(view.timer)
        view.pause()
        self.assertFalse(view.running)
        self.assertIsNone(view.timer)
        view.finish()
        self.assertEqual(view.cursor, view.limit())
        self.assertTrue(view.summary.get().startswith('Selesai:'))
        for pane in view.panes.values():
            self.assertEqual(pane.events[pane.index]['kind'], 'done')
        view.reset()
        self.assertEqual(view.cursor, 0)
        view.count.set('3')
        view.prepare()
        self.assertEqual(len(view.panes['brute_force'].members), 3)
        view.toggle()
        view.set_data(self.data)
        self.assertFalse(view.running)
        self.assertIsNone(view.timer)
        self.assertEqual(view.cursor, 0)


if __name__ == '__main__':
    unittest.main()
