"""
Validasi dataset VRP Surakarta. Bisa dijalankan OFFLINE (tanpa internet).
    python validasi_dataset.py
Jika distance_matrix.csv dan locations_with_road_nodes.csv ada, matriks ikut diperiksa.
Keluaran: PASS / WARN / FAIL per pemeriksaan. Kode keluar 1 jika ada FAIL.
WARN = perlu keputusan/verifikasi manusia (mis. koordinat belum dicocokkan ke OSM).
"""
import math, os, sys
from _paths import ROOT, use_dataset

DATA_DIR = use_dataset()

import pandas as pd

res = []
def check(status, msg):
    res.append(status)
    print(f"[{status}] {msg}")

def hav(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2-lat1)*p/2)**2 + math.cos(lat1*p)*math.cos(lat2*p)*math.sin((lon2-lon1)*p/2)**2
    return 2 * 6371000 * math.asin(math.sqrt(a))

loc = pd.read_csv("locations.csv", dtype={"ID": str})
cus = pd.read_csv("customers.csv", dtype={"ID": str})
dep = pd.read_csv("depot.csv", dtype={"ID": str})
veh = pd.read_csv("vehicles.csv")

# 1. Struktur dan ID
exp_ids = ["D0"] + [f"C{i}" for i in range(1, 11)]
check("PASS" if loc["ID"].tolist() == exp_ids else "FAIL", "ID lokasi = D0, C1..C10 (urut, tanpa duplikat)")
same = loc.loc[loc.ID != "D0", ["ID", "Latitude", "Longitude", "Demand_paket"]].reset_index(drop=True).equals(
       cus[["ID", "Latitude", "Longitude", "Demand_paket"]].reset_index(drop=True))
same = same and loc.loc[loc.ID == "D0", ["Latitude", "Longitude"]].reset_index(drop=True).equals(
       dep[["Latitude", "Longitude"]].reset_index(drop=True))
check("PASS" if same else "FAIL", "locations.csv konsisten dengan depot.csv dan customers.csv")

# 2. Koordinat
lat = pd.to_numeric(loc["Latitude"], errors="coerce"); lon = pd.to_numeric(loc["Longitude"], errors="coerce")
check("PASS" if lat.notna().all() and lon.notna().all() else "FAIL", "Semua koordinat numerik")
check("PASS" if lat.between(-8.0, -7.0).all() and lon.between(110.0, 111.0).all() else "FAIL",
      "Lat/lon di rentang kasar sekitar Surakarta (BUKAN cek batas administratif)")
check("PASS" if not loc.duplicated(["Latitude", "Longitude"]).any() else "FAIL", "Tidak ada koordinat duplikat")
mind = min(hav(lat[i], lon[i], lat[j], lon[j]) for i in range(len(loc)) for j in range(i+1, len(loc)))
check("PASS" if mind >= 50 else "WARN", f"Jarak garis lurus terdekat antar titik: {mind:.0f} m (WARN jika < 50 m)")
maxd = max(hav(lat[0], lon[0], lat[i], lon[i]) for i in range(1, len(loc)))
check("WARN" if maxd < 1500 else "PASS",
      f"Titik pelanggan terjauh dari depot: {maxd:.0f} m garis lurus (WARN jika < 1500 m: sebaran sempit, perbedaan algoritma bisa tidak terlihat)")

# 3. Demand dan kapasitas
dm = pd.to_numeric(cus["Demand_paket"], errors="coerce")
cap = pd.to_numeric(veh["Kapasitas_paket"], errors="coerce")
check("PASS" if dm.notna().all() and (dm >= 1).all() and (dm % 1 == 0).all() else "FAIL", "Demand pelanggan: bilangan bulat >= 1, tidak kosong")
check("PASS" if cap.notna().all() and (cap > 0).all() else "FAIL", "Kapasitas kendaraan terisi dan > 0")
if dm.notna().all() and cap.notna().all():
    tot, capmax, captot = dm.sum(), cap.max(), cap.sum()
    check("PASS" if dm.max() <= capmax else "FAIL", f"Demand terbesar ({dm.max():.0f}) <= kapasitas satu kendaraan ({capmax:.0f})")
    check("PASS" if tot > capmax else "FAIL", f"Total demand {tot:.0f} > kapasitas 1 kendaraan {capmax:.0f} (syarat agar perlu >1 rute / benar-benar CVRP)")
    check("PASS" if tot <= captot else "FAIL", f"Total demand {tot:.0f} <= total kapasitas {captot:.0f} (solusi layak); rasio {tot/captot:.0%}")

# 4. Verifikasi OSM (pencocokan ke OSM tidak bisa dilakukan offline; ini memeriksa kelengkapan isian)
n_osm = int((loc["Osm_id"].isna() | (loc["Osm_id"] == "")).sum())
check("WARN" if n_osm else "PASS", f"Osm_id belum diisi pada {n_osm} titik (isi ID elemen OSM atau 'tidak ada')")
n_tgl = int((loc["Tanggal_ambil_osm"].isna() | (loc["Tanggal_ambil_osm"] == "")).sum())
check("WARN" if n_tgl else "PASS", f"Tanggal_ambil_osm belum diisi pada {n_tgl} titik")
n_kec = int((loc["Kecamatan"].isna() | (loc["Kecamatan"] == "")).sum())
check("WARN" if n_kec else "PASS", f"Kecamatan belum diisi pada {n_kec} titik (isi dari sumber resmi)")
n_ok = int((loc["Status_verifikasi"] == "SUDAH").sum())
check("WARN" if n_ok < len(loc) else "PASS", f"{n_ok} dari {len(loc)} titik berstatus SUDAH (BELUM / SEBAGIAN / SUDAH)")
n_dalam = int(loc["Osm_id"].astype(str).str.startswith("way/").sum())
print(f"[INFO] Titik dengan Osm_id bangunan: {n_dalam}; berstatus 'tidak ada': {int((loc['Osm_id'] == 'tidak ada').sum())}")

# 5. Matriks jarak (jika sudah ada)
if os.path.exists("distance_matrix.csv"):
    m = pd.read_csv("distance_matrix.csv", index_col=0)
    check("PASS" if m.shape == (11, 11) and list(m.index) == exp_ids and list(m.columns) == exp_ids else "FAIL", "Matriks 11x11 dengan label sesuai")
    check("PASS" if not m.isna().any().any() else "FAIL", f"Tidak ada NaN pada matriks ({int(m.isna().sum().sum())} NaN)")
    check("PASS" if (m.values.diagonal() == 0).all() else "FAIL", "Diagonal matriks = 0")
    check("PASS" if (m.fillna(0).values >= 0).all() else "FAIL", "Semua jarak >= 0")
    if os.path.exists("locations_with_road_nodes.csv"):
        ln = pd.read_csv("locations_with_road_nodes.csv", dtype={"ID": str})
        snap = ln["Snap_Dist_m"].tolist()
        bad = [(exp_ids[i], exp_ids[j]) for i in range(11) for j in range(11) if i != j
               and m.iloc[i, j] + snap[i] + snap[j] + 1 < hav(lat[i], lon[i], lat[j], lon[j])]
        check("PASS" if not bad else "FAIL", "Jarak jalan >= jarak garis lurus (dikurangi toleransi snap)" + (f"; pelanggar: {bad[:5]}" if bad else ""))
        check("WARN" if (snap and max(snap) > 100) else "PASS", f"Jarak snap terbesar ke node jalan: {max(snap):.0f} m (WARN jika > 100 m)")
        same_node = ln["Nearest_Road_Node"].duplicated(keep=False).any()
        check("WARN" if same_node else "PASS", "Ada titik yang memakai node jalan yang sama" if same_node else "Setiap titik memiliki node jalan berbeda")
    asym = (m - m.T).abs().max().max()
    print(f"[INFO] Selisih asimetri terbesar: {asym:.1f} m (wajar jika ada jalan satu arah)")
else:
    print("[INFO] distance_matrix.csv belum ada: jalankan buat_jaringan_dan_matriks.py (butuh internet), lalu jalankan skrip ini lagi.")

print(f"\nRingkasan: PASS={res.count('PASS')} WARN={res.count('WARN')} FAIL={res.count('FAIL')}")
sys.exit(1 if "FAIL" in res else 0)
