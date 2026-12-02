"""GUI CVRP Surakarta. Jalankan: python app.py (Python + Tkinter saja)."""
from pathlib import Path
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .cvrp_solver import load_dataset, solve, Cancelled
from .road_map import RoadMap, RoadNetwork
from .search_animation import SearchAnimation

DATA_ROOT = Path(__file__).resolve().parents[1] / 'data'
LABELS = {"brute_force": "Brute Force", "pruning": "Backtracking with Pruning"}
COLORS = ("#2563eb", "#e87918")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Rute Solo • Peta Jalan & Optimasi CVRP")
        self.geometry("1180x820")
        self.minsize(980, 720)
        self.configure(bg="#f1f5f9")
        self.data = None
        self.results = {}
        self.busy = False
        self.cancel = threading.Event()
        self.events = queue.Queue()
        self.folder = None
        self.map_generation = 0
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f1f5f9")
        style.configure("TLabel", background="#f1f5f9", foreground="#172033", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"))
        style.configure("Sub.TLabel", foreground="#64748b")
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=27)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Rute Solo", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Distribusi paket Surakarta  /  Capacitated Vehicle Routing Problem", style="Sub.TLabel").pack(anchor="w", pady=(0, 14))
        bar = ttk.Frame(outer)
        bar.pack(fill="x")
        self.load_button = ttk.Button(bar, text="Buka folder data", command=self.choose_folder)
        self.load_button.pack(side="left")
        self.mode = tk.StringVar(value="Bandingkan keduanya")
        self.selector = ttk.Combobox(bar, textvariable=self.mode, state="disabled", width=30,
                                     values=("Bandingkan keduanya", *LABELS.values()))
        self.selector.pack(side="left", padx=10)
        self.run_button = ttk.Button(bar, text="Jalankan optimasi", command=self.start, state="disabled")
        self.run_button.pack(side="left")
        self.stop_button = ttk.Button(bar, text="Batalkan", command=self.cancel.set, state="disabled")
        self.stop_button.pack(side="left", padx=10)
        self.export_button = ttk.Button(bar, text="Simpan hasil JSON", command=self.export, state="disabled")
        self.export_button.pack(side="right")
        self.summary = tk.StringVar(value="Belum ada dataset")
        ttk.Label(outer, textvariable=self.summary, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(16, 4))
        self.source = tk.StringVar()
        ttk.Label(outer, textvariable=self.source, style="Sub.TLabel").pack(anchor="w")
        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill="both", expand=True, pady=(12, 8))
        result_tab, data_tab = ttk.Frame(self.notebook, padding=12), ttk.Frame(self.notebook, padding=12)
        self.notebook.add(result_tab, text=" Hasil & visualisasi ")
        self.notebook.add(data_tab, text=" Data pelanggan ")
        self.animation = SearchAnimation(self.notebook)
        self.notebook.add(self.animation, text=" Animasi algoritma ")
        self.notebook.tab(self.animation, state='disabled')
        self.notebook.bind('<<NotebookTabChanged>>', self.tab_changed)
        self.comparison = ttk.Treeview(result_tab, columns=("algorithm", "distance", "time", "states", "pruned"), show="headings", height=2)
        for key, title, width in [("algorithm", "Algoritma", 235), ("distance", "Total jarak", 120),
                                  ("time", "Waktu", 100), ("states", "Simpul dikunjungi", 145), ("pruned", "Cabang dipangkas", 145)]:
            self.comparison.heading(key, text=title)
            self.comparison.column(key, width=width, anchor="w")
        self.comparison.pack(fill="x")
        self.comparison.bind("<<TreeviewSelect>>", self.select_result)
        self.route_text = tk.StringVar(value="Pilih folder dataset melalui tombol Buka folder data.")
        ttk.Label(result_tab, textvariable=self.route_text, justify="left", font=("Segoe UI", 10), wraplength=1000).pack(anchor="w", pady=10)
        self.canvas = RoadMap(result_tab)
        self.canvas.pack(fill="both", expand=True)
        ttk.Label(result_tab, text="Biru: motor 1  •  Oranye: motor 2  •  Panah putih berbingkai warna: arah perjalanan motor\nGaris putus-putus: akses titik ke node jalan. Peta OpenStreetMap offline mengikuti graf yang sama dengan matriks jarak.", style="Sub.TLabel", wraplength=1060).pack(anchor="w", pady=(8, 0))
        self.table = ttk.Treeview(data_tab, columns=("id", "name", "demand", "lat", "lon"), show="headings", height=12)
        for key, label, width in [("id", "ID", 60), ("name", "Lokasi", 180), ("demand", "Paket", 90), ("lat", "Latitude", 180), ("lon", "Longitude", 180)]:
            self.table.heading(key, text=label)
            self.table.column(key, width=width)
        self.table.pack(fill="both", expand=True)
        ttk.Label(data_tab, text="Input: locations.csv, vehicles.csv, distance_matrix.csv.\nDemand simulasi; verifikasi lokasi pada dataset awal masih sebagian.", style="Sub.TLabel").pack(anchor="w", pady=12)
        self.progress = ttk.Progressbar(outer, mode="determinate")
        self.progress.pack(fill="x")
        self.status = tk.StringVar(value="Pilih dataset untuk memulai.")
        ttk.Label(outer, textvariable=self.status, style="Sub.TLabel", wraplength=1080).pack(anchor="w", pady=(6, 0))
        self.selected = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas.schedule()
        self.poll_timer = self.after(100, self.poll)

    def tab_changed(self, event=None):
        if self.notebook.select() != str(self.animation):
            self.animation.pause()

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.folder or DATA_ROOT, title="Pilih folder berisi tiga CSV input")
        if folder:
            self.load(Path(folder))

    def load(self, folder):
        try:
            data = load_dataset(folder)
        except Exception as exc:
            messagebox.showerror("Data gagal dimuat", str(exc))
            return
        self.folder, self.data = folder, data
        self.animation.set_data(data)
        self.notebook.tab(self.animation, state='normal')
        self.run_button.configure(state='normal')
        self.selector.configure(state='readonly')
        self.results.clear()
        self.selected = None
        self.comparison.delete(*self.comparison.get_children())
        self.table.delete(*self.table.get_children())
        for i, ident in enumerate(data.ids):
            self.table.insert("", "end", values=(ident, data.names[i], data.demands[i], *[f"{v:.7f}" for v in data.coordinates[i]]))
        self.summary.set(f"{len(data.ids)-1} pelanggan   •   {sum(data.demands)} paket   •   2 motor   •   Kapasitas: {' + '.join(map(str, data.capacities))} paket")
        self.source.set(str(folder))
        self.route_text.set("Klik Jalankan optimasi untuk menghitung rute terbaik.")
        self.export_button.configure(state="disabled")
        self.status.set("Data siap. Optimasi berjalan offline; kedua algoritma mencari solusi eksak.")
        self.progress["value"] = 0
        self.canvas.set_data(data, None)
        self.map_generation += 1
        generation = self.map_generation
        def load_map():
            try:
                network = RoadNetwork(folder, data)
                self.events.put(("map_loaded", (generation, network, None)))
            except Exception as exc:
                self.events.put(("map_loaded", (generation, None, str(exc))))
        self.canvas.tooltip.set("Memuat peta jalan lokal…")
        threading.Thread(target=load_map, daemon=True).start()

    def start(self):
        if self.busy or self.data is None:
            return
        self.busy = True
        self.cancel.clear()
        self.results.clear()
        self.selected = None
        self.comparison.delete(*self.comparison.get_children())
        self.route_text.set("Menghitung… hasil tiap algoritma akan muncul setelah selesai.")
        self.draw()
        for button in (self.run_button, self.load_button, self.export_button):
            button.configure(state="disabled")
        self.selector.configure(state="disabled")
        self.stop_button.configure(state="normal")
        algorithms = list(LABELS) if self.mode.get() == "Bandingkan keduanya" else [k for k, v in LABELS.items() if v == self.mode.get()]
        data = self.data
        def worker():
            try:
                for algorithm in algorithms:
                    self.events.put(("status", f"Menghitung {LABELS[algorithm]}…"))
                    result = solve(data, algorithm, self.cancel,
                                   lambda a, b: self.events.put(("progress", (a, b))))
                    self.events.put(("result", result))
                self.events.put(("done", None))
            except Cancelled:
                self.events.put(("cancelled", None))
            except Exception as exc:
                self.events.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "map_loaded":
                    generation, network, error = value
                    if generation == self.map_generation:
                        self.canvas.set_data(self.data, network)
                        self.draw()
                        if error:
                            self.canvas.tooltip.set("Peta tidak tersedia: " + error)
                elif event == "status":
                    self.status.set(value)
                elif event == "progress":
                    self.progress["maximum"] = value[1]
                    self.progress["value"] = value[0]
                elif event == "result":
                    key = value["algorithm"]
                    self.results[key] = value
                    self.comparison.insert("", "end", iid=key, values=(LABELS[key], f"{value['total_distance_m']:,.2f} m", f"{value['elapsed_s']:.4f} s", f"{value['states']:,}", f"{value['pruned']:,}"))
                    self.comparison.selection_set(key)
                    self.show_result(key)
                elif event in ("done", "cancelled", "error"):
                    self.busy = False
                    self.run_button.configure(state="normal")
                    self.load_button.configure(state="normal")
                    self.selector.configure(state="readonly")
                    self.stop_button.configure(state="disabled")
                    self.export_button.configure(state="normal" if self.results else "disabled")
                    self.status.set("Selesai. Pilih baris algoritma untuk melihat rutenya." if event == "done" else "Perhitungan dibatalkan; hasil yang sudah selesai tetap tersedia.")
                    if event == "error":
                        self.status.set("Perhitungan gagal: " + value)
                        messagebox.showerror("Perhitungan gagal", value)
                    if event == "done" and len(self.results) == 2:
                        a, b = self.results.values()
                        if abs(a["total_distance_m"] - b["total_distance_m"]) > 0.01:
                            self.status.set("Hasil kedua algoritma berbeda; perlu pemeriksaan.")
                        else:
                            self.status.set("Selesai. Kedua algoritma menghasilkan jarak optimal yang sama. Waktu adalah satu kali eksekusi, bukan rata-rata benchmark.")
        except queue.Empty:
            pass
        self.poll_timer = self.after(100, self.poll)

    def select_result(self, event=None):
        selection = self.comparison.selection()
        if selection:
            self.show_result(selection[0])

    def show_result(self, key):
        self.selected = key
        r = self.results[key]
        self.route_text.set("\n".join(f"{v['vehicle']}  |  {' → '.join(v['stops'])}  |  {v['load']}/{v['capacity']} paket  |  {v['distance_m']:,.2f} m" for v in r["routes"]))
        self.draw()

    def draw(self):
        self.canvas.result = self.results.get(self.selected)
        self.canvas.fit()

    def export(self):
        path = filedialog.asksaveasfilename(title="Simpan hasil optimasi", defaultextension=".json", initialfile="hasil_cvrp.json", filetypes=[("JSON", "*.json")])
        if path:
            try:
                Path(path).write_text(json.dumps({"dataset_folder": str(self.folder), "distance_unit": "meter", "results": self.results}, indent=2, ensure_ascii=False), encoding="utf-8")
                self.status.set("Hasil tersimpan: " + path)
            except OSError as exc:
                messagebox.showerror("Gagal menyimpan", str(exc))

    def close(self):
        self.cancel.set()
        self.after_cancel(self.poll_timer)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
