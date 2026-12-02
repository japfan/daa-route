from pathlib import Path
import unittest
from unittest.mock import patch
from src.app import App, DATA_ROOT


class StartupTests(unittest.TestCase):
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
