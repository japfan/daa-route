"""Pemilihan folder dataset untuk skrip pemrosesan, terlepas dari cwd terminal."""
import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def use_dataset():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data' / 'surakarta',
                        help='Folder dataset; default: data/surakarta di proyek.')
    folder = parser.parse_args().data_dir.resolve()
    if not folder.is_dir():
        parser.error(f'Folder dataset tidak ditemukan: {folder}')
    os.chdir(folder)
    return folder
