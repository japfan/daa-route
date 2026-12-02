# Panduan lengkap Rute Solo

Semua perintah dijalankan dari folder utama proyek. Dataset bawaan berada di `data/surakarta/`, laporan di `data/surakarta/reports/`, skrip pengolahan di `tools/`, dan cache OSM di `.cache/osmnx/`.
Untuk dataset lain, tambahkan `--data-dir "D:/folder/dataset"` pada perintah skrip tools. Validator lama dikhususkan untuk dataset Surakarta 10 pelanggan.

# Dataset VRP Surakarta (versi 3)

## Aplikasi GUI: Brute Force dan Backtracking with Pruning

Jalankan **`python app.py`** dari terminal, atau klik dua kali **`Jalankan_GUI.bat`**.
GUI hanya memerlukan Python dengan Tkinter (tersedia pada instalasi standar Python
Windows). Untuk preview peta yang ringan, gunakan **`python -m pip install -r requirements_gui.txt`**
(Pillow sudah tersedia pada komputer pengembangan). Tanpa Pillow, peta memakai
fallback vektor. Tidak perlu mengunduh ulang jalan.
File input dibaca dari `data/surakarta/` meskipun terminal dibuka dari folder lain.

1. Buka aplikasi dalam keadaan kosong, lalu klik **Buka folder data** dan pilih dataset.
2. Pilih **Bandingkan keduanya** atau satu algoritma, lalu **Jalankan optimasi**.
3. Lihat total jarak, waktu, simpul pencarian, dan cabang yang dipangkas.
4. Klik baris algoritma untuk melihat rute, muatan tiap motor, dan diagram arah.
5. **Simpan hasil JSON** untuk mengekspor hasil. **Buka folder data** untuk dataset lain
   dengan `locations.csv`, `vehicles.csv`, dan `distance_matrix.csv` yang sesuai.
6. Buka tab **Animasi algoritma** untuk demonstrasi pencarian berdampingan.

### Animasi untuk presentasi

Pada tab **Animasi algoritma**, tekan **Mulai**. Gunakan **Jeda**, **Langkah →**,
**Ulangi**, pengatur kecepatan, atau **Hasil akhir**. Pilih 3 pelanggan untuk pohon
yang lebih sederhana, atau 4 untuk lebih banyak cabang. Demo default memakai
C3, C4, C8, C9 dan jarak dari matriks asli. Ini memperlihatkan pencarian urutan
untuk satu kelompok; seluruh pembagian dua kendaraan tetap dijalankan lewat
**Jalankan optimasi** pada tab hasil.

Kuning menandai jalur aktif, biru muda simpul yang sudah diperiksa, merah bertanda
silang cabang yang dipangkas, merah pucat turunannya yang tidak dikunjungi, dan
hijau rute optimal. Pohon menunjukkan urutan pelanggan; sisi kembali ke depot
termasuk dalam perhitungan jarak dan dijelaskan saat rute lengkap.

Narasi tiap langkah menunjukkan biaya saat ini, patokan terbaik, dan batas bawah
yang menyebabkan pruning. Gerakan mundur ke percabangan dijelaskan saat pencarian
beralih ke pilihan berikutnya. Patokan awal greedy ditampilkan sebagai langkah
tersendiri. Kedua panel memainkan satu peristiwa per ketukan; durasi animasi
bukan pengukuran waktu algoritma. Panel yang selesai lebih dulu menunggu.

Jejak direkam langsung dari `search_route` di `cvrp_solver.py`, yaitu fungsi yang
juga dipakai optimasi CVRP utama. Tidak ada percabangan atau hasil yang dibuat-buat.
Pada contoh default, Brute Force mengunjungi 65 simpul dan menyelesaikan 24 urutan;
pruning mengunjungi 34 simpul, menyelesaikan 3 urutan, dan memangkas 16 cabang.
Keduanya menghasilkan 1.724,82 m untuk kelompok contoh ini (bukan total dua motor).

Pengujian: **`python -m unittest discover -s tests -p test_search_animation.py -v`**.

Implementasi terdapat di `src/cvrp_solver.py`, antarmuka di `src/app.py`, dan pembuka di `app.py`.
Model: tepat dua kendaraan, satu depot, pelanggan tidak dipecah, setiap pelanggan
dikunjungi tepat sekali, rute kembali ke depot, kapasitas dipenuhi, dan tujuan
meminimalkan total jarak. Kendaraan boleh tidak digunakan. Matriks berarah didukung.
Aplikasi menerima 1–11 pelanggan karena kompleksitas enumerasi bersifat faktorial.

**Brute Force** mengenumerasi semua urutan pada tiap subset pelanggan yang dapat
menjadi bagian dari pembagian layak. Rute terbaik tiap subset disimpan agar rute
yang sama tidak dihitung ulang untuk kendaraan lainnya. Semua pembagian pelanggan
ke dua kendaraan kemudian diperiksa. Ini dekomposisi eksak dengan enumerasi penuh
rute, bukan Held-Karp/dynamic programming.

**Backtracking with Pruning** memakai dekomposisi yang sama. Untuk setiap subset,
rute greedy memberi batas atas awal. Batas bawah = biaya yang sudah ditempuh +
sisi termurah dari posisi sekarang ke pelanggan tersisa + jumlah sisi keluar
termurah tiap pelanggan tersisa ke pelanggan tersisa lain/depot. Batas ini
merupakan relaksasi sehingga aman pada matriks asimetris sekalipun tidak memenuhi
ketaksamaan segitiga. Cabang dipangkas jika batas bawah melebihi solusi terbaik.
Pemeriksaan kapasitas berlaku pada kedua metode sebelum enumerasi rute.

Simpul dihitung sebagai pemanggilan rekursi pencarian rute; cabang dipangkas
menghitung pemotongan berdasarkan batas biaya. Pembagian tidak layak kapasitas
tidak termasuk penghitung tersebut. Waktu mencakup perhitungan solver, tanpa
memuat CSV/menggambar GUI, dan merupakan satu eksekusi (bukan rata-rata benchmark).
Pruning mengurangi pencarian tetapi tidak dijamin selalu lebih cepat karena biaya
perhitungan batas bawah. Rute optimal bisa lebih dari satu.

GUI menampilkan **peta jalan OpenStreetMap offline** dengan nama jalan, tombol zoom,
scroll untuk zoom pada posisi kursor, geser untuk memindahkan peta, dan tombol
**Semua titik** untuk mengembalikan tampilan. Klik marker untuk detail pelanggan.
Rute biru/oranye mengikuti geometri jalan, bukan garis lurus antarpelanggan.
Panah putih dengan bingkai biru/oranye diulang sepanjang rute untuk menunjukkan
arah perjalanan motor setelah optimasi. Panah hanya ditampilkan pada rute motor
yang dipilih dan mengikuti zoom/pan bersama garis rute.
Pada ruas yang dilalui bersama, garis dan panah digambar berdampingan dengan
jarak visual 12 piksel antar-lajur. Arah pergi dan pulang pada ruas sama juga
dipisahkan. Tikungan mengikuti geometri jalan dengan offset dibatasi agar tidak
membentuk lonjakan panjang. Pergeseran hanya untuk visual; graf dan total jarak
tidak berubah. Pilih **Semua motor**, **V1**, atau **V2** pada kontrol peta untuk
menampilkan rute yang ingin diperiksa (ID mengikuti kendaraan pada dataset).

Peta memakai `road_network.graphml` dan `locations_with_road_nodes.csv` dari folder
dataset. Tidak memerlukan API key atau koneksi internet. Data peta
adalah snapshot graf OSM lokal, bukan citra satelit atau peta tile daring; gedung
dan jalan di luar area unduhan tidak ditampilkan. Jika berkas peta tidak ada atau
tidak cocok, optimasi tetap bisa berjalan; panel peta menjelaskan masalahnya.

Latar jalan dan nama jalan disimpan sebagai cache bitmap dengan area tambahan di
luar viewport. Pan memakai crop gambar; zoom menampilkan preview gambar sementara,
kemudian memperbarui detail setelah input berhenti 160 ms. Rute dan marker tetap
menjadi overlay terpisah. Jalan dua arah digambar sekali dan geometri yang lebih
kecil dari 1,5 piksel tidak digambar pada zoom tersebut. Perubahan ini hanya
mengurangi pekerjaan visual, tidak mengubah graf, jarak, maupun hasil optimasi.

`road_map.py` memuat graf berarah dan memakai Dijkstra untuk menggambar jalur di
antara node lokasi. Semua 121 jarak pasangan pada data bawaan diperiksa terhadap
matriks (toleransi pembulatan 0,021 m). Jika berbeda, peta rute tidak ditampilkan.
Garis putus-putus menandai akses dari koordinat pelanggan ke node jalan; jarak
akses tersebut tidak termasuk total optimasi. Data dan batasan verifikasi di
bawah tetap berlaku. Untuk menghitung matriks baru, ikuti petunjuk skrip OSM.

Verifikasi algoritma: **`python -m unittest discover -s tests -p test_cvrp.py -v`**. Pengujian membandingkan
kedua solver dengan oracle permutasi penuh dan semua pemisah rute pada instans
kecil acak asimetris, serta memeriksa kapasitas, cakupan pelanggan, pembatalan,
kasus tanpa solusi, dan kesamaan hasil dataset bawaan.

Uji peta dan interaksi: **`python -m unittest discover -s tests -p test_road_map.py -v`**.

Dataset kecil untuk Capacitated VRP: 1 depot, 10 pelanggan, 2 sepeda motor, Kota Surakarta.
**Status: matriks jarak sudah dihitung (laporan 2026-11-24) dan lolos validasi. Koordinat belum seluruhnya diverifikasi (status SEBAGIAN) dan kecamatan belum diisi.**

## Isi
| File | Keterangan |
|---|---|
| `locations.csv` | Depot + 10 pelanggan (skema lengkap, dipakai skrip) |
| `depot.csv`, `customers.csv` | Bagian dari `locations.csv` |
| `vehicles.csv` | 2 sepeda motor, kapasitas 30 paket (ditetapkan pengguna) |
| `buat_jaringan_dan_matriks.py` | Unduh graf OSM, hitung matriks jarak (butuh internet) |
| `cari_osm_id.py` | Cari KANDIDAT `Osm_id` dan wilayah di sekitar tiap titik (butuh internet; kamu yang memilih) |
| `validasi_dataset.py` | Pemeriksaan konsistensi; bisa offline |
| `road_network.graphml`, `locations_with_road_nodes.csv`, `distance_matrix.csv`, `laporan_jaringan.txt` | Hasil `buat_jaringan_dan_matriks.py` dari komputer pengguna |
| `validasi_offline.txt` | Hasil validasi offline saat berkas ini dibuat |
| `kandidat_osm.csv`, `kandidat_wilayah.csv` | Hasil mentah `cari_osm_id.py` (bukti pencocokan) |

## Asal data (jujur)
- **Osm_id** (aturan ketat): diisi hanya bila titik berada di dalam bangunan OSM (D0, C5, C9, C10, semuanya bangunan tanpa nama). Titik lain diisi `tidak ada`; bangunan terdekatnya dicatat di `Catatan_osm` dengan jaraknya. Sumber: `cari_osm_id.py` (hasil: `kandidat_osm.csv`, `kandidat_wilayah.csv`), tanggal 2026-11-23 (dikonfirmasi pengguna).
- **Wilayah**: semua titik berada di dalam polygon OSM `relation/9687063` Surakarta (admin_level 5). Kecamatan sengaja DIKOSONGKAN di semua file (tidak ada sumber di dataset; isi dari sumber resmi).
- **Status_verifikasi**: BELUM / SEBAGIAN (Osm_id terisi, kecamatan dan cek visual belum) / SUDAH (semua selesai). Saat ini semua titik berstatus SEBAGIAN.
- **Koordinat** (depot dan 10 pelanggan): diberikan pengguna, titik simulasi (bukan alamat pelanggan nyata); C1 diganti pengguna dari titik awal. Belum dicocokkan secara visual ke OSM; `Osm_id` terisi untuk titik di dalam bangunan, `Status_verifikasi = SEBAGIAN`.
- **Demand**: SIMULASI, bilangan bulat 2-8 paket, `random.Random(seed=44)`. Total 49 paket.
- **Kapasitas**: 30 paket per motor, ditetapkan pengguna. Total kapasitas 60; total demand 49 (82%) sehingga butuh lebih dari satu motor tetapi masih layak. Jika diganti, jalankan ulang `validasi_dataset.py`.
- **Jaringan jalan dan jarak**: dari OpenStreetMap, diunduh saat skrip dijalankan.

## Cara menjalankan
1. `pip show osmnx` (catat versi), lalu `pip install osmnx pandas networkx scikit-learn shapely`
2. `python tools/buat_jaringan_dan_matriks.py` (butuh internet). Hasil: `road_network.graphml`, `locations_with_road_nodes.csv`, `distance_matrix.csv`, `laporan_jaringan.txt`.
3. Baca `laporan_jaringan.txt`: periksa peringatan di luar batas wilayah, jarak snap, node yang sama, dan NaN.
4. `python tools/validasi_dataset.py` lagi, kini ikut memeriksa matriks.
5. Jalankan `python tools/cari_osm_id.py`, buka `kandidat_osm.csv` dan `kandidat_wilayah.csv`, lalu pilih kandidat yang benar-benar cocok. Verifikasi tiap titik di openstreetmap.org (mode baca, bukan mode edit), isi `Osm_id`, `Kecamatan`, `Tanggal_ambil_osm`, dan ubah `Status_verifikasi` menjadi `SUDAH`.

## Batasan yang perlu ditulis di makalah
- `network_type="drive"` tidak menjamin jalan bisa dilalui sepeda motor.
- Demand bersifat simulasi (seed 44) dan kapasitas ditetapkan pengguna; hasil tidak menggambarkan operasi kurir nyata.
- Sebaran titik masih relatif sempit: C2-C10 berada dalam sekitar 650 m dari depot (garis lurus), sedangkan C1 (koordinat diganti pengguna) jauh lebih ke barat. Radius unduhan graf dihitung otomatis dari titik terjauh.
- Jarak snap titik ke node jalan (rata-rata 30,0 m, maks 68,4 m) tidak termasuk dalam matriks.
- Jarak antar-titik memakai graf berarah, sehingga A→B bisa berbeda dari B→A.

- Instans kecil (10 pelanggan) dengan C1 sebagai outlier (sekitar 2,6 km dari depot): rute banyak ditentukan C1, dan algoritma berbeda mungkin menghasilkan solusi sama.
- Jarak jalan depot-C3 (254,7 m) sekitar 2x garis lurus (sekitar 126 m); belum dicek di peta OSM.

## Atribusi
Data jaringan jalan: © OpenStreetMap contributors, lisensi ODbL, https://www.openstreetmap.org/copyright
