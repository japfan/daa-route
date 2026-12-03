"""Pembuka GUI. Jalankan python app.py dari folder mana pun."""
from src.app import App


if __name__ == '__main__':
    from multiprocessing import freeze_support
    freeze_support()
    App().mainloop()
