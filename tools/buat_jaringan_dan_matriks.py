"""
Membuat jaringan jalan OSM dan matriks jarak terpendek untuk dataset VRP Surakarta.
Jalankan di Google Colab atau Python lokal dengan koneksi internet:
    pip install osmnx pandas networkx scikit-learn shapely
Input : locations.csv (kolom ID, Latitude, Longitude, ...)
Output: road_network.graphml, locations_with_road_nodes.csv, distance_matrix.csv, laporan_jaringan.txt

Catatan penting:
- network_type 'drive' = jaringan kendaraan bermotor umum, BUKAN jaminan jalan bisa dilalui sepeda motor.
  Tulis ini sebagai batasan di makalah.
- Jarak dihitung pada graf berarah (jalan satu arah), jadi jarak A->B boleh berbeda dari B->A.
- Nama fungsi OSMnx bisa berbeda antarversi (1.x vs 2.x). Skrip ini mencoba keduanya,
  tetapi tetap cek versi dengan: pip show osmnx
- Data OSM: (c) OpenStreetMap contributors, lisensi ODbL, https://www.openstreetmap.org/copyright
"""
import datetime
import math
from _paths import ROOT, use_dataset

DATA_DIR = use_dataset()

import pandas as pd
import osmnx as ox
ox.settings.cache_folder = str(ROOT / '.cache' / 'osmnx')
import networkx as nx

# ---- Parameter (ubah di sini, jangan di tengah kode) ----
LOCATIONS_CSV = "locations.csv"
PLACE = "Surakarta, Central Java, Indonesia"   # hanya dipakai jika by_osmid gagal
CITY_RELATION = "R9687063"   # relation OSM Kota Surakarta (admin_level 5), dari kandidat_wilayah.csv
RADIUS_MIN_M = 2000      # radius minimum unduhan graf dari depot
RADIUS_BUFFER_M = 1000   # tambahan di luar titik terjauh (agar jalur memutar ikut terunduh)
NETWORK_TYPE = "drive"
SNAP_WARN_M = 100        # peringatan jika titik > 100 m dari node jalan terdekat

def haversine_m(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2-lat1)*p/2)**2 + math.cos(lat1*p)*math.cos(lat2*p)*math.sin((lon2-lon1)*p/2)**2
    return 2 * 6371000 * math.asin(math.sqrt(a))

lap = []
def log(msg):
    print(msg)
    lap.append(msg)

def largest_strong_component(G):
    """Ambil komponen terhubung kuat terbesar agar semua titik saling terjangkau (kompatibel OSMnx 1.x/2.x)."""
    try:
        return ox.truncate.largest_component(G, strongly=True)        # OSMnx 2.x
    except AttributeError:
        return ox.utils_graph.get_largest_component(G, strongly=True)  # OSMnx 1.x

loc = pd.read_csv(LOCATIONS_CSV, dtype={"ID": str})
depot = loc.loc[loc["ID"] == "D0"].iloc[0]
log(f"Waktu proses: {datetime.datetime.now().isoformat(timespec='seconds')}")
log(f"Versi OSMnx: {ox.__version__}")
log(f"Jumlah titik: {len(loc)} (termasuk depot)")

# 1) Cek batas wilayah (perlu dicek manual: polygon hasil geocode harus benar-benar Kota Surakarta)
try:
    from shapely.geometry import Point
    try:
        gdf = ox.geocode_to_gdf(CITY_RELATION, by_osmid=True)   # pakai ID relation agar pasti polygon KOTA
    except Exception:
        gdf = ox.geocode_to_gdf(PLACE)
        log("PERINGATAN: geocode memakai nama; hasilnya mungkin bukan polygon kota")
    poly = gdf.geometry.iloc[0]
    log(f"Hasil geocode batas wilayah: {gdf['display_name'].iloc[0]}")
    for _, r in loc.iterrows():
        if not poly.contains(Point(float(r["Longitude"]), float(r["Latitude"]))):
            log(f"PERINGATAN: {r['ID']} berada di LUAR polygon batas yang dipakai")
except Exception as e:
    log(f"Cek batas wilayah dilewati (error: {e})")

# 2) Unduh graf jalan
dmax = max(haversine_m(float(depot["Latitude"]), float(depot["Longitude"]), float(r["Latitude"]), float(r["Longitude"])) for _, r in loc.iterrows())
RADIUS_M = int(max(RADIUS_MIN_M, dmax + RADIUS_BUFFER_M))
log(f"Titik terjauh dari depot: {dmax:.0f} m (garis lurus); radius unduhan graf: {RADIUS_M} m")
G = ox.graph_from_point((float(depot["Latitude"]), float(depot["Longitude"])),
                        dist=RADIUS_M, network_type=NETWORK_TYPE, simplify=True, retain_all=True)
n_awal = G.number_of_nodes()
G = largest_strong_component(G)
log(f"Graf: {n_awal} node diunduh, {G.number_of_nodes()} node di komponen terhubung kuat terbesar")
ox.save_graphml(G, "road_network.graphml")

# 3) Node jalan terdekat + jarak snap
X = loc["Longitude"].astype(float).tolist()
Y = loc["Latitude"].astype(float).tolist()
nodes, snap = ox.distance.nearest_nodes(G, X=X, Y=Y, return_dist=True)
loc["Nearest_Road_Node"] = list(nodes)
loc["Snap_Dist_m"] = [round(float(s), 1) for s in snap]
for _, r in loc.iterrows():
    if r["Snap_Dist_m"] > SNAP_WARN_M:
        log(f"PERINGATAN: {r['ID']} berjarak {r['Snap_Dist_m']} m dari node jalan terdekat (cek posisi titik)")
dup = loc[loc.duplicated("Nearest_Road_Node", keep=False)]
if len(dup):
    log("PERINGATAN: titik berikut memakai node jalan yang SAMA (jarak antar-titik akan 0):")
    for node, g in dup.groupby("Nearest_Road_Node"):
        log(f"  node {node}: {', '.join(g['ID'])}")
log(f"Jarak snap titik ke node jalan: rata-rata {loc['Snap_Dist_m'].mean():.1f} m, maksimum {loc['Snap_Dist_m'].max():.1f} m")
loc.to_csv("locations_with_road_nodes.csv", index=False)

# 4) Matriks jarak terpendek (meter), berbobot panjang jalan
ids = loc["ID"].tolist()
dist = pd.DataFrame(index=ids, columns=ids, dtype=float)
for i, s in enumerate(nodes):
    lengths = nx.single_source_dijkstra_path_length(G, s, weight="length")
    for j, t in enumerate(nodes):
        dist.iloc[i, j] = lengths.get(t, float("nan"))
dist.index.name = "Dari_Ke"
dist.to_csv("distance_matrix.csv", float_format="%.2f")

# 5) Pemeriksaan matriks
n_nan = int(dist.isna().sum().sum())
log(f"Nilai NaN pada matriks: {n_nan} (NaN = tidak ada jalur; harus 0)")
log(f"Diagonal semua nol: {bool((dist.values.diagonal() == 0).all())}")
asim = (dist - dist.T).abs().max().max()
log(f"Selisih terbesar |d(A,B) - d(B,A)|: {asim:.1f} m (>0 wajar karena jalan satu arah)")
(DATA_DIR / "reports").mkdir(exist_ok=True)
open(DATA_DIR / "reports" / "laporan_jaringan.txt", "w", encoding="utf-8").write("\n".join(lap))
print("Selesai. Jalankan dari folder proyek: python tools/validasi_dataset.py")
