# Dataset dummy sekitar UNS Kentingan

Dataset simulasi untuk mencoba GUI CVRP pada area sekitar kampus UNS Kentingan,
Surakarta. Dibuat untuk pembelajaran pada 2 Desember 2026.

## Cara memakai

1. Buka aplikasi melalui `Jalankan_GUI.bat` di folder utama proyek.
2. Klik **Buka folder data** dan pilih folder `data/uns_dummy` ini.
3. Klik **Jalankan optimasi** atau buka tab **Animasi algoritma**.

## Isi dan asal data

- Satu depot D0 dan 10 pelanggan C1–C10; semuanya lokasi simulasi.
- Koordinat dipilih pada node jalan OSM, mendekati 11 titik acuan persebaran
  sekitar UNS; bukan alamat pelanggan, bangunan, atau gerbang resmi UNS.
- Jarak garis lurus terdekat antar-titik sekitar 142 m; titik terjauh sekitar
  1.100 m dari depot. Area ini mencakup sekitar kampus, bukan batas resmi kampus.
- Demand simulasi 2–8 paket memakai `random.Random(44)`, total **49 paket**.
- Dua sepeda motor V1 dan V2 dengan kapasitas **30 paket per motor**.
- `road_network.graphml` disalin utuh dari snapshot OSM di dataset Surakarta
  proyek agar jalur tetap terhubung dan peta dapat digeser. Tidak ada unduhan baru.
- `distance_matrix.csv` dihitung ulang dengan Dijkstra pada graf berarah tersebut;
  angka jarak jalan bukan jarak simulasi atau jarak garis lurus.
- `locations_with_road_nodes.csv` memakai node pilihan yang sama; snap **0 m**
  karena titik dummy sengaja diletakkan di node jalan.
- `metadata.json` mencatat sumber graf, hash SHA-256, seed, dan ID node.

Acuan area kampus: [profil resmi UNS](https://uns.ac.id/en/about-uns/university-profile/)
dan [referensi pendidikan Kemendikdasmen](https://referensi.data.kemendikdasmen.go.id/pendidikan/npsn/001027).
Data jalan: © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).

## Hasil pemeriksaan

`reports/hasil_verifikasi.json` menyimpan hasil kedua algoritma dan verifikasi
seluruh **121 pasangan jarak** terhadap graf. Total optimal kedua motor adalah
**10.082,20 m**, muatan V1 **21 paket**, dan V2 **28 paket**.

Validator lama memberi 18 PASS, 5 WARN, dan 0 FAIL. WARN terkait sebaran yang
relatif sempit dan kelengkapan verifikasi OSM/wilayah yang sengaja belum diisi.
Jaringan `drive` tidak menjamin izin masuk atau akses sepeda motor di kampus.
Dataset ini tidak menggambarkan operasi kurir atau aturan akses kampus nyata.

## Membuat ulang

Jalankan dari folder utama, dengan folder output baru yang masih kosong:

```powershell
python tools/buat_dataset_dummy_uns.py --output data/uns_dummy_baru
```

Skrip memerlukan `osmnx` dan `networkx` serta snapshot graf sumber. Dataset
yang sudah ada tidak ditimpa.
