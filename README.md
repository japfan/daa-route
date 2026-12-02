# Rute Solo

Aplikasi GUI untuk membandingkan **Brute Force** dan **Backtracking with Pruning**
pada pengiriman paket dengan dua motor. Dilengkapi peta jalan offline dan animasi
proses pencarian.

## Menjalankan

Klik dua kali **Jalankan_GUI.bat**, atau jalankan dari folder proyek:

```powershell
python -m pip install -r requirements_gui.txt
python app.py
```

Aplikasi dibuka dalam keadaan kosong. Klik **Buka folder data** dan pilih dataset,
misalnya `data/surakarta/` atau `data/uns_dummy/`. Optimasi dan tab animasi aktif
setelah dataset berhasil dimuat. Pilihan dataset tidak disimpan saat aplikasi ditutup.

Dataset tambahan siap pakai: **`data/uns_dummy/`**, berisi 10 pelanggan dummy
sekitar UNS Kentingan, 49 paket, dua motor, matriks jarak jalan, dan peta offline.
Pilih folder tersebut lewat **Buka folder data**. Lihat [catatan dataset UNS](data/uns_dummy/README.md).

## Struktur folder

```text
daa-route/
├── app.py                     # Pembuka aplikasi
├── Jalankan_GUI.bat            # Pembuka untuk Windows
├── requirements_gui.txt
├── src/                       # Kode aplikasi
│   ├── app.py                 # GUI utama
│   ├── cvrp_solver.py         # Algoritma optimasi
│   ├── road_map.py            # Peta, rute, dan panah
│   └── search_animation.py    # Animasi algoritma
├── data/
│   └── surakarta/             # CSV, graf jalan, dan bukti OSM
│       └── reports/           # Laporan jaringan dan validasi
├── tools/                     # Pembuatan dan pemeriksaan dataset
│   ├── buat_jaringan_dan_matriks.py
│   ├── cari_osm_id.py
│   └── validasi_dataset.py
├── tests/                     # Pengujian algoritma, peta, dan animasi
├── docs/
│   └── PANDUAN.md             # Penjelasan lengkap dan asal data
└── .cache/                    # Cache OSM dan arsip bytecode lama
```

## Pengujian

```powershell
python -B -m unittest discover -s tests -v
```

## Pengolahan dataset

```powershell
# Pemeriksaan offline dataset bawaan (khusus format Surakarta 10 pelanggan)
python tools/validasi_dataset.py

# Memperbarui graf jalan dan matriks; memerlukan internet dan paket OSM
python tools/buat_jaringan_dan_matriks.py

# Mencari kandidat bangunan/wilayah OSM; memerlukan internet
python tools/cari_osm_id.py
```

Untuk skrip OSM, pasang `osmnx pandas networkx scikit-learn shapely geopandas`.
Gunakan `--data-dir "D:/folder/dataset"` untuk mengarahkan skrip ke dataset lain.
CSV dan graf disimpan dalam folder dataset tersebut; laporan jaringan disimpan
di subfolder `reports/`. Cache unduhan berada di `.cache/osmnx/`.

Folder dataset GUI minimal berisi `locations.csv`, `vehicles.csv`, dan
`distance_matrix.csv`. Peta memerlukan tambahan `road_network.graphml` serta
`locations_with_road_nodes.csv` yang cocok. Simpan setiap dataset baru di subfolder
sendiri, misalnya `data/dummy/`.

Lihat [panduan lengkap](docs/PANDUAN.md) untuk format, algoritma, animasi,
asal data, dan batasan penelitian.
