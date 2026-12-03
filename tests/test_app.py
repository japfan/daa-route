from pathlib import Path
import unittest
from unittest.mock import patch
from src.app import App, DATA_ROOT


class StartupTests(unittest.TestCase):
    def test_map_optimization_process_keeps_tk_callbacks_running(self):
        from src.research_data import load_research_workbook
        from src.search_animation import build_demo
        data,_,_=build_demo(load_research_workbook(),4)
        app=App();ticks=[]
        try:
            with patch('src.app.RoadNetwork',side_effect=ValueError('No map needed')):
                app.accept_dataset(data,DATA_ROOT)
            app.start()
            self.assertIsNotNone(app.optimization_job)
            deadline=app.after(8000,app.quit)
            def heartbeat():
                ticks.append(1)
                if app.busy:app.after(20,heartbeat)
                else:app.quit()
            app.after(20,heartbeat);app.mainloop();app.after_cancel(deadline)
            self.assertFalse(app.busy)
            self.assertEqual(set(app.results),{'brute_force','pruning'})
            self.assertIsNone(app.optimization_job)
            self.assertTrue(ticks)
        finally:app.close()

    def test_research_button_loads_excel_precision_and_selects_animation(self):
        from src.research_data import RESEARCH_WORKBOOK
        app=App()
        try:
            with patch('src.app.RoadNetwork',side_effect=ValueError('Map not needed in this UI test')):
                app.load_research(RESEARCH_WORKBOOK)
            self.assertEqual(app.data.source_kind,'xlsx')
            self.assertEqual(app.data.distances[4][8],329.9)
            self.assertEqual(app.notebook.select(),str(app.animation))
            self.assertIn('DEMO',app.animation.description.get())
            self.assertEqual(app.data.capacities,[30,30])
        finally:app.close()

    def test_startup_is_blank_and_cancel_leaves_it_blank(self):
        with patch('src.app.load_dataset') as loader, patch('src.app.RoadNetwork') as network:
            app = App()
            try:
                app.update()
                loader.assert_not_called()
                network.assert_not_called()
                self.assertIsNone(app.data)
                self.assertIsNone(app.folder)
                self.assertFalse(app.table.get_children())
                self.assertFalse(app.comparison.get_children())
                self.assertEqual(str(app.run_button['state']), 'disabled')
                self.assertEqual(str(app.selector['state']), 'disabled')
                self.assertEqual(app.notebook.tab(app.animation, 'state'), 'disabled')
                app.canvas.redraw()
                self.assertEqual(app.canvas.itemcget(app.canvas.find_withtag('controls')[0], 'state'), 'hidden')
                with patch('src.app.filedialog.askdirectory', return_value='') as dialog:
                    app.choose_folder()
                self.assertEqual(dialog.call_args.kwargs['initialdir'], DATA_ROOT)
                self.assertIsNone(app.data)
                loader.assert_not_called()
            finally:
                app.close()

    def test_selecting_dataset_enables_actions_and_failed_load_keeps_data(self):
        app = App()
        try:
            folder = Path(__file__).resolve().parents[1]/'data'/'surakarta'
            with patch('src.app.RoadNetwork', side_effect=ValueError('Pasangan file peta belum tersedia')):
                app.load(folder)
            self.assertEqual(app.folder, folder)
            self.assertEqual(len(app.table.get_children()), 11)
            self.assertEqual(str(app.run_button['state']), 'normal')
            self.assertEqual(str(app.selector['state']), 'readonly')
            self.assertEqual(app.notebook.tab(app.animation, 'state'), 'normal')
            app.canvas.redraw()
            self.assertEqual(app.canvas.itemcget(app.canvas.find_withtag('controls')[0], 'state'), 'normal')
            data = app.data
            with patch('src.app.messagebox.showerror') as error:
                app.load(folder/'does-not-exist')
                error.assert_called_once()
            self.assertIs(app.data, data)
            self.assertEqual(app.folder, folder)
        finally:
            app.close()


if __name__ == '__main__':
    unittest.main()
