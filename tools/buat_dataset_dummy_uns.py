"""Buat dataset simulasi sekitar UNS Kentingan dari snapshot graf OSM lokal."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import networkx as nx
import osmnx as ox

ROOT = Path(__file__).resolve().parents[1]
# Titik acuan persebaran simulasi, bukan alamat atau nama gedung kampus.
TARGETS = [(-7.5612, 110.8552), (-7.5588, 110.8544), (-7.5565, 110.8554),
           (-7.5540, 110.8568), (-7.5535, 110.8600), (-7.5560, 110.8618),
           (-7.5585, 110.8628), (-7.5612, 110.8620), (-7.5630, 110.8593),
           (-7.5632, 110.8545), (-7.5600, 110.8513)]


def distance(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2*6371000*math.asin(min(1, math.sqrt(h)))


def write_csv(path, rows, fields=None):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'data'/'uns_dummy')
    parser.add_argument('--graph', type=Path, default=ROOT/'data'/'surakarta'/'road_network.graphml')
    args = parser.parse_args()
    folder, source = args.output.resolve(), args.graph.resolve()
    if folder.exists() and any(folder.iterdir()):
        parser.error('Folder output harus kosong agar dataset yang ada tidak tertimpa.')
    print('Memuat snapshot graf OSM lokal…', flush=True)
    graph = ox.load_graphml(source)
    candidates = [(n, (float(a['y']), float(a['x']))) for n, a in graph.nodes(data=True)
                  if -7.565 <= float(a['y']) <= -7.551 and 110.849 <= float(a['x']) <= 110.865]
    chosen = []
    for target in TARGETS:
        options = sorted(candidates, key=lambda item: distance(target, item[1]))
        selected = next((item for item in options if all(distance(item[1], point) >= 80 for _, point in chosen)), None)
        if selected is None or distance(target, selected[1]) > 300:
            raise ValueError('Snapshot graf tidak cukup mencakup persebaran UNS yang direncanakan.')
        chosen.append(selected)
    rng = random.Random(44)
    locations = []
    for i, (node, (lat, lon)) in enumerate(chosen):
        locations.append({
            'ID': f'C{i}' if i else 'D0',
            'Nama': f'Pelanggan dummy UNS {i}' if i else 'Depot dummy sekitar UNS',
            'Jenis': 'Pelanggan' if i else 'Depot',
            'Latitude': lat, 'Longitude': lon,
            'Demand_paket': rng.randint(2, 8) if i else 0,
            'Sumber_koordinat': 'SIMULASI: dipilih pada node jalan snapshot OSM sekitar UNS Kentingan',
            'Osm_id': '', 'Kecamatan': '', 'Tanggal_ambil_osm': '',
            'Status_verifikasi': 'BELUM',
            'Sumber_demand': 'SIMULASI random.Random(44), 2–8 paket' if i else '-',
            'Catatan_osm': f'Node jaringan jalan {node}; bukan identitas bangunan/alamat pelanggan; akses lapangan belum diverifikasi',
        })
    ids = [r['ID'] for r in locations]
    matrix = []
    for (node, _), ident in zip(chosen, ids):
        lengths = nx.single_source_dijkstra_path_length(graph, node, weight='length')
        if any(target not in lengths for target, _ in chosen):
            raise ValueError('Ada pasangan lokasi yang tidak terjangkau pada graf berarah.')
        matrix.append({'Dari_Ke': ident, **{dest: f'{lengths[target]:.2f}' for dest, (target, _) in zip(ids, chosen)}})
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder/'locations.csv', locations)
    write_csv(folder/'customers.csv', locations[1:])
    write_csv(folder/'depot.csv', locations[:1])
    write_csv(folder/'vehicles.csv', [{'Vehicle_ID': v, 'Jenis': 'Sepeda motor', 'Kapasitas_paket': 30,
                                      'Sumber_kapasitas': 'SIMULASI', 'Catatan': 'Dua motor untuk contoh CVRP'} for v in ('V1', 'V2')])
    node_rows = [{**row, 'Nearest_Road_Node': node, 'Snap_Dist_m': 0.0} for row, (node, _) in zip(locations, chosen)]
    write_csv(folder/'locations_with_road_nodes.csv', node_rows)
    write_csv(folder/'distance_matrix.csv', matrix)
    shutil.copyfile(source, folder/'road_network.graphml')
    metadata = {
        'area': 'Sekitar UNS Kentingan, Surakarta; persebaran simulasi, bukan batas resmi kampus',
        'seed_demand': 44, 'total_demand': sum(r['Demand_paket'] for r in locations),
        'graph_source': str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else str(source),
        'graph_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
        'graph_created_date': graph.graph.get('created_date'),
        'graph_created_with': graph.graph.get('created_with'),
        'network_type': 'drive', 'fresh_download': False,
        'node_ids': {r['ID']: str(node) for r, (node, _) in zip(locations, chosen)},
        'campus_reference': 'https://uns.ac.id/en/about-uns/university-profile/',
        'coordinate_reference': 'https://referensi.data.kemendikdasmen.go.id/pendidikan/npsn/001027',
        'limitations': ['Koordinat pelanggan/depot dan demand adalah simulasi.',
                        'Jaringan drive tidak menjamin akses sepeda motor atau izin masuk kampus.',
                        'Lokasi berada pada node jalan sehingga snap 0 m; bukan alamat pelanggan nyata.',
                        'Graf disalin dari snapshot proyek, bukan unduhan OSM terbaru.'],
    }
    (folder/'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Selesai: {folder}\n10 pelanggan, {metadata["total_demand"]} paket, kapasitas motor 30 + 30.', flush=True)


if __name__ == '__main__':
    main()
