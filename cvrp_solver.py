"""Exact CVRP untuk dua kendaraan: enumerasi rute, lalu semua partisi pelanggan.

Brute Force mengunjungi semua urutan pada setiap subset yang muat. Backtracking
with Pruning menelusuri pohon yang sama dengan incumbent dan batas bawah biaya.
Tidak ada dynamic programming / Held-Karp yang menggantikan enumerasi rute.
"""
from dataclasses import dataclass
from pathlib import Path
import csv
import math
import time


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
                   [r["Vehicle_ID"] for r in vehicles], capacities, distances)


def search_route(data, members, algorithm="brute_force", cancel=None, stats=None, trace=None):
    """Cari tur satu kelompok. trace merekam peristiwa nyata untuk playback edukasi."""
    if algorithm not in ("brute_force", "pruning"):
        raise ValueError("Algoritma tidak dikenal.")
    members = tuple(members)
    if len(set(members)) != len(members) or any(i <= 0 or i >= len(data.ids) for i in members):
        raise ValueError("Anggota rute harus indeks pelanggan unik.")
    d = data.distances
    if stats is None:
        stats = {"states": 0, "pruned": 0, "complete_routes": 0}
    def checkpoint():
        if cancel is not None and cancel.is_set():
            raise Cancelled()
    def emit(kind, path, remaining=(), cost=0.0, bound=None):
        if trace is not None:
            trace({"kind": kind, "path": tuple(path), "remaining": tuple(remaining),
                   "cost": cost, "bound": bound, "best": best,
                   "best_path": tuple(best_route or ()),
                   "states": stats["states"], "pruned": stats["pruned"],
                   "complete_routes": stats["complete_routes"]})
    checkpoint()
    best, best_route = math.inf, None
    emit("start", [0], members)
    if algorithm == "pruning":
        remaining, route, last, cost = list(members), [0], 0, 0.0
        while remaining:
            nxt = min(remaining, key=lambda j: d[last][j])
            cost += d[last][nxt]
            route.append(nxt)
            remaining.remove(nxt)
            last = nxt
        best, best_route = cost + d[last][0], route + [0]
        emit("seed", best_route, cost=best)

    def visit(last, remaining, cost, path):
        nonlocal best, best_route
        stats["states"] += 1
        if stats["states"] % 2048 == 0:
            checkpoint()
        if not remaining:
            stats["complete_routes"] += 1
            total = cost + d[last][0]
            improved = total < best
            if improved:
                best, best_route = total, path + [0]
            emit("improve" if improved else "complete", path, cost=total)
            return
        bound = None
        if algorithm == "pruning":
            # Batas bawah relaksasi sisi keluar, aman juga untuk graf berarah.
            bound = cost + min(d[last][j] for j in remaining)
            for j in remaining:
                bound += min([d[j][0]] + [d[j][k] for k in remaining if k != j])
            if bound > best + 1e-9:
                stats["pruned"] += 1
                emit("prune", path, remaining, cost, bound)
                return
        emit("visit", path, remaining, cost, bound)
        candidates = sorted(remaining, key=lambda j: d[last][j]) if algorithm == "pruning" else remaining
        for nxt in candidates:
            visit(nxt, tuple(j for j in remaining if j != nxt),
                  cost + d[last][nxt], path + [nxt])

    visit(0, members, 0.0, [0])
    emit("done", best_route, cost=best)
    return best, best_route


def solve(data, algorithm="brute_force", cancel=None, progress=None):
    if algorithm not in ("brute_force", "pruning"):
        raise ValueError("Algoritma tidak dikenal.")
    started = time.perf_counter()
    n = len(data.ids) - 1
    full = (1 << n) - 1
    stats = {"states": 0, "pruned": 0, "complete_routes": 0, "partitions": 0}
    def checkpoint():
        if cancel is not None and cancel.is_set():
            raise Cancelled()
    loads = [0] * (full + 1)
    for mask in range(1, full + 1):
        bit = mask & -mask
        loads[mask] = loads[mask ^ bit] + data.demands[bit.bit_length()]
    # Enumerasi semua pembagian ke kendaraan berlabel, termasuk kendaraan kosong.
    partitions = [(m, full ^ m) for m in range(full + 1)
                  if loads[m] <= data.capacities[0] and loads[full ^ m] <= data.capacities[1]]
    if not partitions:
        raise ValueError("Tidak ada pembagian pelanggan yang memenuhi kapasitas kedua kendaraan.")
    needed = sorted({m for pair in partitions for m in pair})
    routes = {0: (0.0, [0, 0])}
    for index, mask in enumerate(needed):
        checkpoint()
        if progress:
            progress(index, len(needed))
        if not mask:
            continue
        members = tuple(i + 1 for i in range(n) if mask & (1 << i))
        best, best_route = search_route(data, members, algorithm, cancel, stats)
        routes[mask] = (best, best_route)
    best_total, best_pair = math.inf, None
    for pair in partitions:
        checkpoint()
        stats["partitions"] += 1
        total = sum(routes[m][0] for m in pair)
        if total < best_total:
            best_total, best_pair = total, pair
    result = {"algorithm": algorithm, "total_distance_m": best_total,
              "elapsed_s": time.perf_counter() - started, **stats,
              "routes": [{"vehicle": data.vehicles[i], "capacity": data.capacities[i],
                          "load": loads[m], "distance_m": routes[m][0],
                          "stops": [data.ids[j] for j in routes[m][1]]}
                         for i, m in enumerate(best_pair)]}
    if progress:
        progress(len(needed), len(needed))
    return result
