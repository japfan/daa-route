"""
Mencari KANDIDAT elemen OSM (bangunan, tempat bernama) di sekitar tiap titik dan KANDIDAT wilayah administratif.
Skrip ini TIDAK mengisi Osm_id otomatis: kamu yang memilih kandidat yang benar-benar cocok.

    pip install osmnx geopandas shapely pandas
    python cari_osm_id.py

Input : locations.csv
Output: kandidat_osm.csv (elemen di sekitar titik, urut dari yang paling dekat/mengandung titik)
        kandidat_wilayah.csv (batas administratif yang memuat titik; cek admin_level dan nama ke sumber resmi)
Catatan: nama fungsi OSMnx berbeda antarversi; skrip mencoba keduanya. Cek versi: pip show osmnx
Data OSM: (c) OpenStreetMap contributors, ODbL.
"""
import datetime
import math
from _paths import ROOT, use_dataset

DATA_DIR = use_dataset()

import pandas as pd
import geopandas as gpd
import osmnx as ox
ox.settings.cache_folder = str(ROOT / '.cache' / 'osmnx')
from shapely.geometry import Point

RADIUS_M = 60          # cari elemen sampai 60 m dari titik
TOP_N = 8              # simpan N kandidat terbaik per titik
BOUNDARY_BUFFER_M = 3000   # tambahan radius untuk mengambil batas wilayah (garis batas jauh dari titik)
TAGS = {"building": True, "amenity": True, "shop": True, "name": True}

def feats_from_point(center, tags, dist):
    try:
        return ox.features_from_point(center, tags=tags, dist=dist)        # OSMnx >= 1.3
    except AttributeError:
        return ox.geometries_from_point(center, tags=tags, dist=dist)      # OSMnx lama

def haversine_m(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2-lat1)*p/2)**2 + math.cos(lat1*p)*math.cos(lat2*p)*math.sin((lon2-lon1)*p/2)**2
    return 2 * 6371000 * math.asin(math.sqrt(a))

loc = pd.read_csv("locations.csv", dtype={"ID": str})
today = datetime.date.today().isoformat()
rows, wil = [], []

# Batas administratif diambil SEKALI dengan radius besar (garis batas kecamatan/kelurahan jauh dari titik)
dep = loc[loc["ID"] == "D0"].iloc[0]
dlat, dlon = float(dep["Latitude"]), float(dep["Longitude"])
dmax = max(haversine_m(dlat, dlon, float(a), float(b)) for a, b in zip(loc["Latitude"], loc["Longitude"]))
bounds = None
try:
    bounds = feats_from_point((dlat, dlon), {"boundary": "administrative"}, int(dmax + BOUNDARY_BUFFER_M)).reset_index()
    bounds = bounds[bounds.geom_type.isin(["Polygon", "MultiPolygon"])]
    print(f"Batas administratif yang terunduh: {len(bounds)} polygon")
except Exception as e:
    print(f"Batas wilayah gagal diunduh ({e})")
for _, r in loc.iterrows():
    lat, lon = float(r["Latitude"]), float(r["Longitude"])
    try:
        g = feats_from_point((lat, lon), TAGS, RADIUS_M)
    except Exception as e:                      # biasanya: tidak ada elemen di sekitar titik
        print(f"{r['ID']}: tidak ada elemen ditemukan atau error ({e})")
        g = gpd.GeoDataFrame()
    if len(g):
        g = g.reset_index()
        el_col, id_col = g.columns[0], g.columns[1]       # (jenis elemen, ID) di index asli
        if "highway" in g.columns:                        # buang jalan
            g = g[g["highway"].isna()]
        if len(g):
            utm = g.estimate_utm_crs()
            gu = g.to_crs(utm)
            pt = gpd.GeoSeries([Point(lon, lat)], crs="EPSG:4326").to_crs(utm).iloc[0]
            g["jarak_m"] = gu.geometry.distance(pt).round(1).values
            g["titik_di_dalam"] = gu.geometry.contains(pt).values
            g["osm_id"] = g[el_col].astype(str) + "/" + g[id_col].astype(str)
            keep = [c for c in ["osm_id", "name", "building", "amenity", "shop", "jarak_m", "titik_di_dalam"] if c in g.columns]
            g = g.sort_values(["titik_di_dalam", "jarak_m"], ascending=[False, True]).head(TOP_N)[keep]
            g.insert(0, "ID", r["ID"])
            rows.append(g)
    # kandidat wilayah administratif yang memuat titik
    if bounds is not None and len(bounds):
        b = bounds[bounds.geometry.contains(Point(lon, lat))].copy()
        if len(b):
            b["osm_id"] = b[b.columns[0]].astype(str) + "/" + b[b.columns[1]].astype(str)
            keep = [c for c in ["osm_id", "name", "admin_level"] if c in b.columns]
            b = b[keep]; b.insert(0, "ID", r["ID"]); wil.append(b)
        else:
            print(f"{r['ID']}: tidak ada polygon batas yang memuat titik ini")

pd.concat(rows).to_csv("kandidat_osm.csv", index=False) if rows else print("Tidak ada kandidat elemen.")
pd.concat(wil).to_csv("kandidat_wilayah.csv", index=False) if wil else print("Tidak ada kandidat wilayah.")
print(f"Selesai ({today}). Buka kandidat_osm.csv: pilih SATU elemen yang benar-benar tempat pelanggan,")
print("isi Osm_id (contoh: way/123456), Tanggal_ambil_osm, lalu cocokkan kecamatan ke sumber resmi.")
