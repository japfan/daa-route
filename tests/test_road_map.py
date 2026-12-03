from dataclasses import replace
from pathlib import Path
import unittest
import tkinter as tk
from types import SimpleNamespace
from src.cvrp_solver import load_dataset, solve
from src.road_map import RoadNetwork, RoadMap, Image, direction_arrows, separate_route_paths, offset_polyline


class MapTests(unittest.TestCase):
    def test_shared_roads_separate_in_same_and_opposite_directions(self):
        road = [(0, 0), (100, 0)]
        for second in (road, road[::-1]):
            result = separate_route_paths([[[road]], [[second]]])
            first, other = result[0][0], result[1][0]
            self.assertAlmostEqual(abs(first[0][1]-other[0][1]), 12)
            self.assertEqual(first[-1][0] > first[0][0], True)
            self.assertEqual(other[-1][0] > other[0][0], second[-1][0] > second[0][0])
        self.assertEqual(road, [(0, 0), (100, 0)])
        # Perjalanan pulang di ruas sama pada motor yang sama juga terpisah.
        result = separate_route_paths([[[road], [road[::-1]]]])
        self.assertNotEqual(result[0][0][0][1], result[0][1][0][1])
        # Ruas yang tidak dipakai bersama tetap pada geometri aslinya.
        self.assertEqual(separate_route_paths([[[road]]]), [[road]])

    def test_offset_bends_stay_bounded(self):
        road = [(0, 0), (0, 0), (100, 0), (0.01, 0.001)]
        shifted = offset_polyline(road, 6)
        original = [road[0], road[2], road[3]]
        import math
        for a, b in zip(shifted, original):
            self.assertTrue(all(math.isfinite(x) for x in a))
            self.assertLessEqual(math.dist(a, b), 12.000001)

    def test_arrow_orientation_spacing_and_duplicate_vertices(self):
        for points, axis, sign in [([(0, 0), (300, 0)], 0, 1),
                                   ([(300, 0), (0, 0)], 0, -1),
                                   ([(0, 0), (0, 0), (0, 300)], 1, 1)]:
            arrows = list(direction_arrows(points))
            self.assertGreater(len(arrows), 2)
            for tip, left, right in arrows:
                base = (left[axis]+right[axis])/2
                self.assertGreater((tip[axis]-base)*sign, 0)
        self.assertEqual(list(direction_arrows([(0, 0), (0, 0)])), [])
        self.assertEqual(list(direction_arrows([(0, 0), (5, 0)])), [])

    def test_all_directed_paths_match_matrix_and_endpoints(self):
        folder = Path(__file__).resolve().parents[1] / 'data' / 'surakarta'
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
        folder = Path(__file__).resolve().parents[1] / 'data' / 'surakarta'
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
        folder = Path(__file__).resolve().parents[1] / 'data' / 'surakarta'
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
        canvas.result = solve(data, 'pruning')
        cached_bitmap = canvas.bitmap
        center,scale=canvas.center,canvas.scale
        canvas.redraw()
        if Image is not None:
            self.assertIs(canvas.bitmap,cached_bitmap)
        self.assertEqual((canvas.center,canvas.scale),(center,scale))
        arrows = canvas.find_withtag('route_arrow')
        self.assertGreater(len(arrows), 10)
        for arrow in arrows:
            self.assertIn('world', canvas.gettags(arrow))
            self.assertIn(canvas.itemcget(arrow, 'outline'), ('#2563eb', '#e87918'))
        canvas.route_filter.set('V1')
        canvas.redraw()
        if Image is not None:
            self.assertIs(canvas.bitmap,cached_bitmap)
        self.assertTrue(canvas.find_withtag('vehicle_V1'))
        self.assertFalse(canvas.find_withtag('vehicle_V2'))
        for arrow in canvas.find_withtag('route_arrow'):
            self.assertEqual(canvas.itemcget(arrow, 'outline'), '#2563eb')


if __name__ == '__main__':
    unittest.main()
