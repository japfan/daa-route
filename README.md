# Optimasi Rute Pengiriman

GUI light mode untuk membandingkan Brute Force dan Backtracking + Pruning pada
ACVRP dua kendaraan. Mesin pencarian Python mengikuti urutan kontrol
`reference/ACVRP_Solver.java`, termasuk definisi `nodesExplored`.

## Menjalankan

Klik `run.bat`, atau:

```powershell
python -m pip install -r requirements_gui.txt
python app.py
```

Aplikasi dimulai kosong. Ada dua jenis input:

- **Excel penelitian**: buka `reference/Dataset_VRP_Surakarta_v3.xlsx`. Angka
  matriks dibaca langsung tanpa pembulatan. Gunakan ini untuk validasi penelitian.
- **Buka folder data**: dataset CSV, misalnya `data/surakarta` atau `data/uns_dummy`.
  CSV Surakarta memiliki presisi berbeda dari workbook; hasilnya tidak disebut
  sebagai validasi benchmark Excel.

## Animasi

Buka tab **Animasi algoritma** setelah memilih input.

- **Demo kecil** merekam event untuk 1–4 pelanggan pertama sesuai urutan input.
  Kapasitas khusus demo dihitung agar pembagian dua kendaraan dapat diperlihatkan.
  Caption menampilkan kapasitas tersebut. Workbook penelitian tidak diubah.
  Gunakan Mulai, Jeda, Langkah, Ulangi, dan Hasil akhir. Pohon dapat digeser horizontal.
- **Dataset lengkap** menjalankan seluruh pelanggan dengan kapasitas asli tanpa
  merekam atau menggambar jutaan event. Tekan **Hitung lengkap**; dapat dibatalkan.
  Sumber Excel atau CSV ditandai jelas.

Kedua mode memakai mesin yang sama: bestDist = tak hingga; patokan pertama dari
solusi lengkap; DFS urutan indeks; kapasitas dicek pada kedua metode. Pruning
mengikuti Java: biaya state/anak/kembali depot, symmetry breaking, dan remaining
capacity pada transisi V1 ke V2. Tidak ada Greedy atau lower bound sisi keluar.

## Validasi terhadap Java

Memerlukan JDK 11+ yang mendukung source-file launch (`java` pada PATH):

```powershell
python -B tools/validate_java_equivalence.py
```

Tool menjalankan source Java dan Python pada workbook identik, lalu membandingkan
rute, muatan, kapasitas, state, dan jarak pada presisi keluaran Java satu desimal.
Angka hasil tidak di-hardcode. Laporan eksekusi baru tersimpan di
`reports/research_validation.json`; benchmark lama tidak ditimpa.

```powershell
python -B -m unittest discover -s tests -v
```

## Struktur

- `src/acvrp_java.py`: translasi mesin rekursi Java dan event tambahan.
- `src/cvrp_solver.py`: model dataset, pembaca CSV, dan pembuka mesin pencarian.
- `src/research_data.py`: pembaca workbook penelitian dengan standard library.
- `src/search_animation.py`: playback dua kendaraan dan worker mode lengkap.
- `src/app.py`, `src/theme.py`, `src/road_map.py`: GUI, tema, dan peta offline.
- `src/optimization_job.py`: proses hitung terpisah untuk menjaga respons halaman peta.
- `reference/`: salinan byte-identik Java/Excel beserta provenance dan hash.
- `data/`: dataset CSV dan graf OSM; tidak diubah oleh validasi penelitian.
- `tools/`: validasi Java serta pengolahan dataset.
- `tests/`: oracle kecil, jejak, metrik, input, peta, dan lifecycle GUI.
- `reports/`: hasil validasi baru.
- `docs/PANDUAN.md`: detail implementasi dan batasan.

Dua kendaraan harus berkapasitas sama, sesuai model Java. Untuk pembuatan ulang
peta, skrip OSM di `tools/` tetap menerima `--data-dir`. Paket tambahan OSM:
`osmnx pandas networkx scikit-learn shapely geopandas`.
