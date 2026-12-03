# Panduan implementasi sesuai Java

## Referensi

`reference/ACVRP_Solver.java` dan workbook penelitian adalah salinan byte-identik
berkas penelitian. `reference/provenance.json` mencatat lokasi dan SHA-256 sumber.
Algoritma Java dan benchmark lama tidak diedit. Source Java merupakan acuan urutan
kontrol; `src/acvrp_java.py` adalah translasi untuk GUI Python.

## Input dan presisi

Tombol **Excel penelitian** membaca sheet Kendaraan, Demand, dan Matriks Jarak.
Kapasitas diambil dari V1 untuk kedua motor, persis Java. Pelanggan diambil dari
baris Demand yang diawali C sampai baris pertama yang bukan pelanggan. Matriks
mengikuti urutan tersebut, tanpa dibulatkan. Lokasi hanya dipakai untuk peta.
Pembaca memeriksa kecocokan label agar input salah urutan tidak dipakai diam-diam.

CSV tetap didukung sebagai dataset umum. CSV Surakarta dua desimal tidak identik
dengan workbook penelitian satu desimal. Membuka CSV tidak dianggap sebagai
validasi benchmark Excel. Dataset dummy UNS dan laporan historisnya dipertahankan.

## Mesin rekursi

1. Reset bestDist menjadi infinity, rute terbaik kosong, nodesExplored nol.
2. Mulai vehicle=1, currNode=D0, currLoad=0, currDist=0, visitedCount=0.
3. Setiap pemanggilan rekursi menambah state satu, sebelum guard dan base case.
4. Mode pruning memeriksa currDist >= bestDist.
5. Jika semua pelanggan dikunjungi, tambahkan jarak kembali ke D0. Simpan solusi
   hanya jika totalDist < bestDist. Solusi lengkap pertama adalah patokan awal.
6. Loop nextNode=1..N, sesuai urutan Demand. Cek belum dikunjungi dan muatan cukup
   pada kedua metode. Tidak ada pengurutan berdasarkan jarak.
7. Pada pruning, periksa symmetry untuk pelanggan pertama V2, lalu newDist >= bestDist.
8. Tandai pelanggan, tambahkan ke rute kendaraan aktif, rekursi, kemudian undo list
   dan visited. Backtrack divisualisasikan dari undo aktual tersebut.
9. Setelah loop pelanggan selesai, jika V1 tidak kosong, coba opsi kembali ke D0
   dan beralih ke V2. Pada pruning, remDemand > CAPACITY menolak opsi ini; biaya
   kembali yang >= bestDist juga ditolak. Muatan V2 dimulai nol.

Semua perbandingan biaya mengikuti Java, tanpa epsilon. Tidak ada Nearest Neighbor,
lower bound outgoing-edge, memoization subset, atau pruning tambahan.

## Metrik

`states` sama dengan `nodesExplored`: satu per fungsi rekursi yang benar-benar
masuk. Penolakan kandidat sebelum rekursi tidak menambah state anak.

`pruned` adalah metrik tambahan berupa jumlah keputusan distance_entry,
distance_child, distance_return, symmetry, dan remaining_capacity. Counter ini
bukan selisih state antara dua metode. `capacity_rejections` terpisah karena
pemeriksaan kapasitas juga dilakukan Brute Force. `complete_routes` menghitung
solusi dua kendaraan yang mencapai base case setelah guard, bukan tur satu subset.

Seed, status, animasi kembali depot, pergantian, dan backtrack tidak menambah state.
Event dibuat hanya dalam mode demo. Mode lengkap memakai callback berkala dan
tidak menyimpan tree/event history. Pembatalan tidak menambahkan kondisi pruning.

## Demo dan dataset lengkap

Demo mengambil 1–4 pelanggan pertama beserta submatriks asli. Kapasitas demo adalah
minimum kapasitas identik yang memungkinkan suatu pembagian subset; ini ditandai
khusus dan tidak ditulis ke dataset. Jika jumlah pelanggan >=2 dengan demand
positif, contoh tersebut memerlukan dua motor. Total jaraknya bukan total penelitian.

Kedua panel memakai satu kerangka dari jejak Brute Force, sehingga bentuk, posisi
simpul, dan urutan cabangnya sama. Identitas visual memakai kendaraan dan urutan
dua rute, bukan nomor state yang berbeda antar-algoritma. Jejak pruning dipetakan
ke posisi yang sama; turunan yang tidak dieksplorasi tetap digambar samar dengan
garis putus-putus. Simpul samar tidak menambah counter. Scroll kedua panel
tersinkron dan fokus playback mengikuti posisi Brute Force agar panel tetap sejajar.

Border biru/oranye menunjukkan kendaraan. Node merah dapat merupakan kandidat
yang ditolak sebelum rekursi, sehingga tidak selalu menambah nodesExplored.
Remaining Capacity dan Distance Return menandai cabang transisi V2 di D0 yang
ditolak, bukan semua anak V1 yang sudah selesai ditelusuri. Panah/garis pohon
bukan geometri jalan. Kerangka visual tidak mengubah event atau urutan eksekusi.

Mode lengkap menjalankan pruning terlebih dahulu lalu Brute Force, seperti main()
Java. Panel memperbarui state berkala dan menampilkan rute lengkap setelah selesai.
Sumber XLSX/CSV selalu dijelaskan. Timing playback tidak dipakai sebagai benchmark.

## Peta

Halaman **Peta & hasil** menjalankan solver pada proses `spawn` terpisah melalui
`src/optimization_job.py`, sehingga hitungan Python tidak berebut GIL dengan Tk.
Event status/hasil diteruskan ke GUI; pembatalan dan penutupan aplikasi membersihkan
worker. Algoritma, counter, input dan perhitungan waktu solver tidak berubah.
Hasil baru hanya menggambar ulang overlay rute/marker bila viewport tetap sama;
latar bitmap digunakan kembali. Pembaruan hasil tidak mereset zoom atau pan.
Gunakan `tools/check_map_responsiveness.py` untuk mengukur heartbeat GUI saat
pencarian berjalan. Laporannya bukan benchmark waktu penyelesaian algoritma.

Graf lama tetap dipakai. Untuk CSV, pemeriksaan jarak graf tetap memakai toleransi
0,021 m. Untuk workbook penelitian satu desimal, pencocokan visual memakai
0,05 + 0,005 + epsilon meter: toleransi dua tahap pembulatan graf ke CSV dua desimal
lalu Excel satu desimal. Selisih terbesar yang terukur 0,0544277 m. Hal ini hanya
memengaruhi validasi geometri peta, bukan
angka input ataupun perhitungan solver. Perbedaan lokasi/graf yang lebih besar
membuat peta tidak tersedia, sementara pencarian tetap dapat berjalan.

Rute bersama digambar berdampingan dan panah hanya ada pada rute motor. Akses dari
koordinat ke node jalan ditandai garis putus-putus; tidak ditambahkan ke jarak
matriks. Akses kendaraan dan verifikasi alamat tetap merupakan batasan dataset.

## Validasi

Jalankan `python -B tools/validate_java_equivalence.py`. Java dieksekusi dari source,
bukan class lama. Bahasa/negara output Java diatur agar parsing konsisten; algoritma
Java tidak diedit. Hasil jarak dibandingkan pada presisi satu desimal yang dicetak
main() Java. Rute, muatan, kapasitas dan state dibandingkan tepat. Report menyimpan
stdout Java, hasil Python, pemeriksaan, dan hash input sebelum/sesudah.

Hasil benchmark historis tetap terpisah dari laporan eksekusi baru. Perbandingan
waktu Python dan Java tidak disamakan, dan satu kali eksekusi tidak dianggap
benchmark statistik. Untuk bukti hasil terbaru, gunakan laporan JSON eksekusi.
