"""Dataset GUI dan pembuka solver ACVRP yang mengikuti implementasi Java."""
from dataclasses import dataclass
from pathlib import Path
import csv
import math


class Cancelled(Exception):
    pass


@dataclass
class Dataset:
    ids: list
    names: list
    coordinates: list
    demands: list
    vehicles: list
    capacities: list
    distances: list
    source_kind: str = "csv"
    source_path: str = ""


def load_dataset(folder):
    folder = Path(folder)
    def read(name):
        with (folder / name).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    locations, vehicles = read("locations.csv"), read("vehicles.csv")
    if len(vehicles) != 2:
        raise ValueError("Aplikasi ini membutuhkan tepat 2 kendaraan pada vehicles.csv.")
    depots = [r for r in locations if r["Jenis"].lower() == "depot"]
    if len(depots) != 1:
        raise ValueError("locations.csv harus memiliki tepat satu Depot.")
    locations = depots + [r for r in locations if r is not depots[0]]
    ids = [r["ID"] for r in locations]
    if len(ids) != len(set(ids)) or not 2 <= len(ids) <= 12:
        raise ValueError("Gunakan ID unik dan 1–11 pelanggan (enumerasi eksak).")
    demands = [int(r["Demand_paket"]) for r in locations]
    capacities = [int(r["Kapasitas_paket"]) for r in vehicles]
    if demands[0] != 0 or any(d <= 0 for d in demands[1:]) or min(capacities) <= 0:
        raise ValueError("Demand depot harus 0; demand pelanggan dan kapasitas harus positif.")
    matrix_rows = read("distance_matrix.csv")
    if len(matrix_rows) != len(ids):
        raise ValueError("Ukuran matriks tidak cocok dengan lokasi.")
    lookup = {r["Dari_Ke"]: r for r in matrix_rows}
    if set(lookup) != set(ids) or set(matrix_rows[0]) != {"Dari_Ke", *ids}:
        raise ValueError("Label baris/kolom matriks harus sama dengan ID lokasi.")
    distances = [[float(lookup[a][b]) for b in ids] for a in ids]
    if any(not math.isfinite(x) or x < 0 for row in distances for x in row):
        raise ValueError("Matriks harus berisi jarak numerik, terhingga, dan tidak negatif.")
    if any(distances[i][i] != 0 for i in range(len(ids))):
        raise ValueError("Diagonal matriks harus 0.")
    coordinates = [(float(r["Latitude"]), float(r["Longitude"])) for r in locations]
    if any(not math.isfinite(a) or not math.isfinite(b) or not -90 <= a <= 90 or not -180 <= b <= 180 for a, b in coordinates):
        raise ValueError("Koordinat tidak valid.")
    return Dataset(ids, [r["Nama"] for r in locations], coordinates, demands,
                   [r["Vehicle_ID"] for r in vehicles], capacities, distances, source_path=str(folder.resolve()))


def solve(data, algorithm="brute_force", cancel=None, progress=None, trace=None):
    """Pencarian dua kendaraan sesuai reference/ACVRP_Solver.java."""
    from .acvrp_java import solve as solve_java
    return solve_java(data, algorithm, cancel, progress, trace)
