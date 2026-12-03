"""GUI CVRP Surakarta. Jalankan: python app.py (Python + Tkinter saja)."""
from pathlib import Path
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .cvrp_solver import load_dataset
from .road_map import RoadMap, RoadNetwork
from .search_animation import SearchAnimation
from .research_data import load_research_workbook, RESEARCH_WORKBOOK, MAP_ROUNDING_TOLERANCE
from .theme import apply_theme, BG, BORDER, MUTED
from .optimization_job import OptimizationJob

DATA_ROOT = Path(__file__).resolve().parents[1] / 'data'
LABELS = {"brute_force": "Brute Force", "pruning": "Backtracking with Pruning"}
COLORS = ("#2563eb", "#e87918")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Optimasi Rute Pengiriman")
        self.geometry("1240x880")
        self.minsize(980, 720)
        self.configure(bg="#f1f5f9")
        self.data = None
        self.results = {}
        self.busy = False
        self.optimization_job = None
        self.job_terminal_received = False
        self.job_dead_seen = False
        self.events = queue.Queue()
        self.folder = None
        self.map_generation = 0
        apply_theme(self)
        self.summary = tk.StringVar(value="Belum ada dataset")
        self.source = tk.StringVar(value="Pilih folder untuk memuat lokasi dan kendaraan")
        self.dataset_name = tk.StringVar(value="Dataset belum dipilih")
        self.metrics = {key: tk.StringVar(value='0') for key in ('customers', 'demand', 'vehicles', 'capacity')}

        header = ttk.Frame(self, padding=(24, 16))
        header.pack(fill='x')
        brand = ttk.Frame(header)
        brand.pack(side='left')
        ttk.Label(brand, text='Optimasi Rute Pengiriman', style='Title.TLabel').pack(anchor='w')
        ttk.Label(brand, text='Brute Force dan Backtracking with Pruning', style='Sub.TLabel').pack(anchor='w', pady=(1, 0))
        self.export_button = ttk.Button(header, text='Ekspor hasil', command=self.export, state='disabled')
        self.export_button.pack(side='right')
        self.load_button = ttk.Button(header, text='Buka folder data', command=self.choose_folder)
        self.load_button.pack(side='right', padx=(0, 8))
        self.research_button = ttk.Button(header, text='Excel penelitian', command=self.choose_research)
        self.research_button.pack(side='right', padx=(0, 8))
        ttk.Separator(self).pack(fill='x')

        outer = ttk.Frame(self, style='Page.TFrame', padding=(24, 14, 24, 12))
        outer.pack(fill='both', expand=True)
        context = ttk.Frame(outer, style='Page.TFrame')
        context.pack(fill='x', pady=(0, 10))
        ttk.Label(context, textvariable=self.dataset_name, background=BG, font=('Segoe UI', 11, 'bold')).pack(side='left')
        self.source_label = ttk.Label(context, textvariable=self.source, background=BG, style='Sub.TLabel')
        self.source_label.pack(side='right')
        stats = ttk.Frame(outer, style='Border.TFrame', padding=(18, 12))
        stats.pack(fill='x', pady=(0, 14))
        for column, (key, label) in enumerate((('customers', 'Pelanggan'), ('demand', 'Total paket'), ('vehicles', 'Kendaraan'), ('capacity', 'Kapasitas per motor'))):
            stats.columnconfigure(column, weight=1, uniform='metrics')
            cell = ttk.Frame(stats, padding=(12, 0))
            cell.grid(row=0, column=column, sticky='ew')
            ttk.Label(cell, textvariable=self.metrics[key], style='Metric.TLabel').pack(anchor='w')
            ttk.Label(cell, text=label, style='Sub.TLabel').pack(anchor='w', pady=(1, 0))

        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill='both', expand=True)
        result_tab, data_tab = ttk.Frame(self.notebook, padding=16), ttk.Frame(self.notebook, padding=16)
        self.notebook.add(result_tab, text='Peta & hasil')
        self.notebook.add(data_tab, text='Pelanggan')
        self.animation = SearchAnimation(self.notebook)
        self.notebook.add(self.animation, text='Animasi algoritma')
        self.notebook.tab(self.animation, state='disabled')
        self.notebook.bind('<<NotebookTabChanged>>', self.tab_changed)

        toolbar = ttk.Frame(result_tab)
        toolbar.pack(fill='x', pady=(0, 12))
        ttk.Label(toolbar, text='Algoritma', style='Sub.TLabel').pack(side='left', padx=(0, 10))
        self.mode = tk.StringVar(value='Bandingkan keduanya')
        self.selector = ttk.Combobox(toolbar, textvariable=self.mode, state='disabled', width=29,
                                     values=('Bandingkan keduanya', *LABELS.values()))
        self.selector.pack(side='left')
        self.run_button = ttk.Button(toolbar, text='Jalankan optimasi', style='Primary.TButton', command=self.start, state='disabled')
        self.run_button.pack(side='left', padx=(10, 8))
        self.stop_button = ttk.Button(toolbar, text='Batalkan', command=self.cancel_optimization, state='disabled')
        self.stop_button.pack(side='left')
        ttk.Label(toolbar, text='Jarak dalam meter', style='Sub.TLabel').pack(side='right')

        self.canvas = RoadMap(result_tab)
        self.canvas.configure(height=170)
        self.canvas.pack(fill='both', expand=True)
        legend = ttk.Frame(result_tab)
        legend.pack(fill='x', pady=(8, 10))
        for color, label in zip(COLORS, ('Motor 1', 'Motor 2')):
            dot = tk.Canvas(legend, width=10, height=10, bg='white', highlightthickness=0)
            dot.create_oval(1, 1, 9, 9, fill=color, outline='')
            dot.pack(side='left', padx=(0, 5))
            ttk.Label(legend, text=label, style='Sub.TLabel').pack(side='left', padx=(0, 16))
        ttk.Label(legend, text='Panah mengikuti arah perjalanan', style='Sub.TLabel').pack(side='left')
        ttk.Label(legend, text='OpenStreetMap · Offline', style='Sub.TLabel').pack(side='right')

        self.comparison = ttk.Treeview(result_tab, columns=('algorithm', 'distance', 'time', 'states', 'pruned'), show='headings', height=2)
        for key, title, width in [('algorithm', 'Algoritma', 245), ('distance', 'Total jarak', 130),
                                  ('time', 'Waktu', 105), ('states', 'Simpul diperiksa', 145), ('pruned', 'Cabang dipangkas', 145)]:
            self.comparison.heading(key, text=title, anchor='w')
            self.comparison.column(key, width=width, minwidth=85, anchor='w')
        self.comparison.pack(fill='x')
        self.comparison.bind('<<TreeviewSelect>>', self.select_result)
        self.route_text = tk.StringVar(value='Pilih folder dataset melalui tombol Buka folder data.')
        self.route_label = ttk.Label(result_tab, textvariable=self.route_text, justify='left', style='Sub.TLabel', wraplength=1000)
        self.route_label.pack(anchor='w', pady=(8, 0))
        result_tab.bind('<Configure>', lambda e: self.route_label.configure(wraplength=max(300, e.width-32)))

        data_header = ttk.Frame(data_tab)
        data_header.pack(fill='x', pady=(0, 12))
        ttk.Label(data_header, text='Lokasi dan permintaan', style='Heading.TLabel').pack(side='left')
        ttk.Label(data_header, textvariable=self.summary, style='Sub.TLabel').pack(side='right')
        table_frame = ttk.Frame(data_tab)
        table_frame.pack(fill='both', expand=True)
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.table = ttk.Treeview(table_frame, columns=('id', 'name', 'demand', 'lat', 'lon'), show='headings', height=12)
        for key, label, width in [('id', 'ID', 65), ('name', 'Lokasi', 260), ('demand', 'Paket', 100), ('lat', 'Latitude', 165), ('lon', 'Longitude', 165)]:
            self.table.heading(key, text=label, anchor='w')
            self.table.column(key, width=width, minwidth=60)
        self.table.tag_configure('alternate', background='#fafbfc')
        self.table.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(table_frame, orient='vertical', command=self.table.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.table.configure(yscrollcommand=scroll.set)
        ttk.Label(data_tab, text='D0 adalah depot. Paket menunjukkan jumlah permintaan tiap pelanggan.', style='Sub.TLabel').pack(anchor='w', pady=(10, 0))

        footer = ttk.Frame(outer, style='Page.TFrame')
        footer.pack(side='bottom', fill='x', before=self.notebook)
        progress_track = ttk.Frame(footer, style='Page.TFrame', height=3)
        progress_track.pack(fill='x', pady=(10, 0))
        progress_track.pack_propagate(False)
        self.progress = ttk.Progressbar(progress_track, mode='determinate')
        self.progress.pack(fill='both', expand=True)
        self.status = tk.StringVar(value='Pilih dataset untuk memulai.')
        self.status_label = ttk.Label(footer, textvariable=self.status, style='Sub.TLabel', background=BG, wraplength=1080)
        self.status_label.pack(anchor='w', pady=(7, 0))
        outer.bind('<Configure>', lambda e: self.status_label.configure(wraplength=max(300, e.width-48)))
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
        self.accept_dataset(data, Path(folder))

    def choose_research(self):
        path = filedialog.askopenfilename(initialdir=RESEARCH_WORKBOOK.parent,
                                          initialfile=RESEARCH_WORKBOOK.name,
                                          title='Pilih workbook yang dipakai ACVRP_Solver.java',
                                          filetypes=[('Excel workbook', '*.xlsx')])
        if path:
            self.load_research(path)

    def load_research(self, path):
        try:
            data = load_research_workbook(path)
        except Exception as exc:
            messagebox.showerror('Workbook gagal dimuat', str(exc))
            return
        self.accept_dataset(data, Path(path).parent)
        self.notebook.select(self.animation)

    def accept_dataset(self, data, folder):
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
            self.table.insert("", "end", values=(ident, data.names[i], data.demands[i], *[f"{v:.7f}" for v in data.coordinates[i]]), tags=("alternate",) if i % 2 else ())
        self.summary.set(f"{len(data.ids)-1} pelanggan   •   {sum(data.demands)} paket   •   2 motor   •   Kapasitas: {' + '.join(map(str, data.capacities))} paket")
        self.dataset_name.set('Dataset: ' + Path(folder).name)
        self.source.set(str(folder))
        if data.source_kind == 'xlsx':
            self.dataset_name.set('Penelitian: '+Path(data.source_path).name)
            self.source.set('Excel asli tanpa pembulatan ulang')
        self.metrics['customers'].set(str(len(data.ids)-1))
        self.metrics['demand'].set(str(sum(data.demands)))
        self.metrics['vehicles'].set(str(len(data.vehicles)))
        self.metrics['capacity'].set(' / '.join(str(c) for c in data.capacities))
        self.route_text.set("Klik Jalankan optimasi untuk menghitung rute terbaik.")
        self.export_button.configure(state="disabled")
        self.status.set("Dataset siap. Pilih algoritma, lalu jalankan optimasi.")
        self.progress["value"] = 0
        self.canvas.set_data(data, None)
        self.map_generation += 1
        generation = self.map_generation
        def load_map():
            try:
                if data.source_kind == 'xlsx':
                    # Peta memakai geometri snapshot yang sama. Toleransi hanya
                    # untuk pencocokan visual matriks 1 desimal; solver tetap
                    # memakai angka Excel persis, tidak memakai jarak graf.
                    network = RoadNetwork(DATA_ROOT/'surakarta', data, matrix_tolerance=MAP_ROUNDING_TOLERANCE)
                else:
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
        self.results.clear()
        self.selected = None
        self.comparison.delete(*self.comparison.get_children())
        self.route_text.set("Menghitung… hasil tiap algoritma akan muncul setelah selesai.")
        self.draw()
        for button in (self.run_button, self.load_button, self.research_button, self.export_button):
            button.configure(state="disabled")
        self.selector.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.progress.configure(mode='indeterminate')
        self.progress.start(20)
        algorithms = ['pruning','brute_force'] if self.mode.get() == "Bandingkan keduanya" else [k for k, v in LABELS.items() if v == self.mode.get()]
        if self.optimization_job is not None:
            self.optimization_job.close()
        self.job_terminal_received = False
        self.job_dead_seen = False
        self.optimization_job = OptimizationJob(self.data, algorithms)
        try:
            self.optimization_job.start()
        except Exception as exc:
            self.events.put(('error',str(exc)))

    def cancel_optimization(self):
        if self.optimization_job is not None:
            self.optimization_job.cancel.set()

    def drain_optimization(self):
        job = self.optimization_job
        if job is None or job.closed:return
        try:
            while True:
                event = job.events.get_nowait()
                if event[0] in ('done','cancelled','error'):
                    self.job_terminal_received = True
                self.events.put(event)
        except queue.Empty:
            pass
        if job.process.pid is not None and job.process.exitcode is not None and not self.job_terminal_received:
            if self.job_dead_seen:
                self.job_terminal_received = True
                self.events.put(('error',f'Proses optimasi berhenti sebelum selesai (kode {job.process.exitcode}).'))
            else:
                self.job_dead_seen = True

    def poll(self):
        self.drain_optimization()
        latest_progress = None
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
                    latest_progress = value[0]
                elif event == "result":
                    key = value["algorithm"]
                    self.results[key] = value
                    self.comparison.insert("", "end", iid=key, values=(LABELS[key], f"{value['total_distance_m']:,.2f} m", f"{value['elapsed_s']:.4f} s", f"{value['states']:,}", f"{value['pruned']:,}"))
                    self.comparison.selection_set(key)
                    self.show_result(key)
                elif event in ("done", "cancelled", "error"):
                    if self.optimization_job is not None:
                        self.optimization_job.close()
                        self.optimization_job = None
                    self.busy = False
                    self.run_button.configure(state="normal")
                    self.load_button.configure(state="normal")
                    self.research_button.configure(state='normal')
                    self.progress.stop()
                    self.progress.configure(mode='determinate', value=0)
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
                            self.status.set("Selesai. Jarak optimal kedua algoritma sama. Waktu berdasarkan satu kali eksekusi.")
        except queue.Empty:
            pass
        if self.busy and latest_progress is not None:
            self.status.set(f'{latest_progress:,} state diproses. Menjalankan algoritma sesuai Java.')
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
        self.canvas.schedule()

    def export(self):
        path = filedialog.asksaveasfilename(title="Simpan hasil optimasi", defaultextension=".json", initialfile="hasil_cvrp.json", filetypes=[("JSON", "*.json")])
        if path:
            try:
                Path(path).write_text(json.dumps({"dataset_folder": str(self.folder), "distance_unit": "meter", "results": self.results}, indent=2, ensure_ascii=False), encoding="utf-8")
                self.status.set("Hasil tersimpan: " + path)
            except OSError as exc:
                messagebox.showerror("Gagal menyimpan", str(exc))

    def close(self):
        if self.optimization_job is not None:
            self.optimization_job.close()
        self.after_cancel(self.poll_timer)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
