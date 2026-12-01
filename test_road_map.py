from dataclasses import replace
from pathlib import Path
import unittest
import tkinter as tk
from types import SimpleNamespace
from cvrp_solver import load_dataset
from road_map import RoadNetwork, RoadMap, Image


class MapTests(unittest.TestCase):
    def test_all_directed_paths_match_matrix_and_endpoints(self):
        folder = Path(__file__).parent
        data = load_dataset(folder)
        network = RoadNetwork(folder, data)
        self.assertTrue(network.roads)
        self.assertEqual(len(network.paths), len(data.ids)**2)
        for a in data.ids:
            for b in data.ids:
                path = network.paths[a, b]
                for actual, expected in [(path[0], network.nodes[network.stops[a]]),
                                         (path[-1], network.nodes[network.stops[b]])]:
                    self.assertAlmostEqual(actual[0], expected[0], places=3)
                    self.assertAlmostEqual(actual[1], expected[1], places=3)

    def test_mismatched_matrix_rejected(self):
        folder = Path(__file__).parent
        data = load_dataset(folder)
        matrix = [row[:] for row in data.distances]
        matrix[0][1] += 10
        with self.assertRaisesRegex(ValueError, 'Matriks jarak berbeda'):
            RoadNetwork(folder, replace(data, distances=matrix))

    def test_pan_zoom_keep_world_positions_and_defer_detail_redraw(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.geometry('1100x500')
        canvas = RoadMap(root)
        canvas.pack(fill='both', expand=True)
        root.update()
        folder = Path(__file__).parent
        data = load_dataset(folder)
        canvas.set_data(data, RoadNetwork(folder, data))
        if canvas.pending:
            canvas.after_cancel(canvas.pending)
        canvas.redraw()
        overlay = canvas.coords(canvas.find_withtag('controls')[0])
        marker = canvas.find_withtag('marker_C1')[0]
        before = canvas.coords(marker)
        items = canvas.find_all()
        canvas.begin_drag(SimpleNamespace(x=300, y=200))
        canvas.drag(SimpleNamespace(x=340, y=220))
        self.assertEqual(canvas.find_all(), items)  # Tidak membangun ulang scene.
        self.assertEqual(canvas.coords(marker), [c+(40 if i%2 == 0 else 20) for i, c in enumerate(before)])
        pending_pan = canvas.pending
        x, y = 500, 250
        world = (canvas.center[0]+(x-canvas.viewport[0]/2)/canvas.scale,
                 canvas.center[1]+(y-canvas.viewport[1]/2)/canvas.scale)
        canvas.zoom(1.35, x, y)
        self.assertNotEqual(pending_pan, canvas.pending)
        self.assertAlmostEqual(canvas.screen(world)[0], x)
        self.assertAlmostEqual(canvas.screen(world)[1], y)
        self.assertEqual(canvas.coords(canvas.find_withtag('controls')[0]), overlay)
        self.assertEqual(canvas.find_all(), items)
        if Image is not None:
            self.assertIsNotNone(canvas.bitmap)
            self.assertLess(len(items), 150)  # Jalan berada dalam satu bitmap.
        canvas.end_drag(SimpleNamespace())
        canvas.after_cancel(canvas.pending)
        canvas.redraw()
        self.assertAlmostEqual(canvas.screen(world)[0], x)
        self.assertAlmostEqual(canvas.screen(world)[1], y)


if __name__ == '__main__':
    unittest.main()
