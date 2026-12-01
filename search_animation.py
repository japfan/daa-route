"""Playback jejak asli mesin pencarian untuk satu kelompok kecil pelanggan."""
import itertools
import math
import tkinter as tk
from tkinter import ttk
from cvrp_solver import search_route


def build_demo(data, count=4):
    count = int(count)
    if not 1 <= count <= min(4, len(data.ids)-1):
        raise ValueError('Pilih 1–4 pelanggan yang tersedia.')
    preferred = tuple(data.ids.index(i) for i in ('C3', 'C4', 'C8', 'C9') if i in data.ids)
    candidates = [preferred[:count]] if len(preferred) >= count else []
    candidates.extend(itertools.combinations(range(1, len(data.ids)), count))
    members = next((g for g in candidates if sum(data.demands[i] for i in g) <= max(data.capacities)), None)
    if members is None:
        raise ValueError('Kelompok ini tidak muat satu motor. Pilih lebih sedikit pelanggan.')
    traces, results = {}, {}
    for algorithm in ('brute_force', 'pruning'):
        events = []
        results[algorithm] = search_route(data, members, algorithm, trace=events.append)
        traces[algorithm] = events
    return members, traces, results


class SearchPane(ttk.Frame):
    def __init__(self, parent, algorithm):
        super().__init__(parent, padding=8)
        self.algorithm, self.data, self.events = algorithm, None, []
        self.index, self.members = 0, ()
        name = 'Brute Force' if algorithm == 'brute_force' else 'Backtracking + Pruning'
        ttk.Label(self, text=name, foreground='#2563eb' if algorithm == 'brute_force' else '#7c3aed', font=('Segoe UI', 14, 'bold')).pack(anchor='w')
        self.counters, self.best = tk.StringVar(), tk.StringVar()
        ttk.Label(self, textvariable=self.counters, font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(4, 0))
        ttk.Label(self, textvariable=self.best).pack(anchor='w', pady=3)
        self.canvas = tk.Canvas(self, bg='white', highlightthickness=1, highlightbackground='#dbe3ee', height=150)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<Configure>', lambda e: self.draw())
        self.path, self.reason = tk.StringVar(), tk.StringVar()
        self.path_label = ttk.Label(self, textvariable=self.path, font=('Segoe UI', 10, 'bold'), wraplength=475)
        self.path_label.pack(anchor='w', pady=(7, 3))
        self.reason_label = ttk.Label(self, textvariable=self.reason, wraplength=475, justify='left', font=('Segoe UI', 9))
        self.reason_label.pack(fill='x', anchor='w')
        self.operation = tk.Label(self, bg='#e2e8f0', fg='#334155', padx=6, pady=4, font=('Segoe UI', 9, 'bold'), anchor='w')
        self.operation.pack(fill='x', pady=(6, 0))
        self.bind('<Configure>', self.wrap)

    def wrap(self, event):
        if event.widget is self:
            for label in (self.reason_label, self.path_label):
                label.configure(wraplength=max(150, event.width-20))

    def set_trace(self, data, members, events):
        self.data, self.members, self.events = data, members, events
        self.positions = {}
        leaf = [0]
        def layout(prefix, remaining):
            if not remaining:
                x = leaf[0]
                leaf[0] += 1
            else:
                x = sum(layout(prefix+(j,), tuple(k for k in remaining if k != j)) for j in remaining)/len(remaining)
            self.positions[prefix] = (x, len(prefix)-1)
            return x
        layout((0,), tuple(members))
        self.leaves = leaf[0]
        self.show(0)

    def show(self, index):
        if not self.events:
            return
        self.index = min(index, len(self.events)-1)
        e = self.events[self.index]
        kind = e['kind']
        self.counters.set(f"Simpul: {e['states']}  |  Rute lengkap: {e['complete_routes']}  |  Pangkas: {e['pruned']}")
        value = 'belum ada' if not math.isfinite(e['best']) else f"{e['best']:,.2f} m"
        self.best.set('Jarak terbaik sementara: '+value)
        self.path.set(('Rute terbaik: ' if kind == 'done' else 'Cabang: ')+' → '.join(self.data.ids[i] for i in e['path']))
        if kind == 'start':
            text, badge = 'Mulai dari depot. Cari urutan terbaik untuk kelompok yang sama.', 'SIAP — tekan Mulai atau Langkah'
        elif kind == 'seed':
            text = f"Greedy memberi patokan awal {e['best']:,.2f} m. Ini belum dianggap optimal."
            badge = 'BUAT PATOKAN AWAL'
        elif kind == 'prune':
            text = f"Batas minimum total {e['bound']:,.2f} m > patokan {e['best']:,.2f} m. Cabang dan turunannya dilewati."
            badge = 'PANGKAS — berhenti di cabang ini'
        elif kind in ('complete', 'improve'):
            text = f"Rute lengkap + kembali ke depot = {e['cost']:,.2f} m. "
            text += 'Simpan sebagai patokan baru.' if kind == 'improve' else 'Patokan tetap.'
            badge = 'TERBAIK BARU' if kind == 'improve' else 'RUTE LENGKAP — coba urutan berikutnya'
        elif kind == 'done':
            text, badge = 'Rute optimal ditemukan. Panel ini selesai; tidak ada langkah tersisa.', 'SELESAI — hasil sama, usaha berbeda'
        elif self.algorithm == 'pruning':
            text = f"Biaya saat ini {e['cost']:,.2f} m. Batas minimum total {e['bound']:,.2f} m masih ≤ patokan. Lanjutkan."
            badge = 'PERLUAS — masih mungkin lebih baik'
        else:
            text = f"Biaya saat ini {e['cost']:,.2f} m. Teruskan sampai lengkap; tidak memakai pemangkasan biaya."
            badge = 'PERLUAS — periksa semua urutan'
        if kind == 'visit' and self.index:
            previous = self.events[self.index-1]
            old = previous['path']
            if previous['kind'] not in ('start', 'seed') and tuple(e['path'][:len(old)]) != old:
                text = 'Mundur ke percabangan, coba pilihan lain. '+text
        self.reason.set(text)
        self.operation.configure(text=badge, bg='#fee2e2' if kind == 'prune' else '#dcfce7' if kind == 'done' else '#fef3c7',
                                 fg='#991b1b' if kind == 'prune' else '#166534' if kind == 'done' else '#854d0e')
        self.draw()

    def draw(self):
        self.canvas.delete('all')
        if not self.events:
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        def point(prefix):
            x, depth = self.positions[prefix]
            return (18+(w-36)*(x+.5)/max(self.leaves, 1), 20+depth*max(h-40, 70)/max(len(self.members), 1))
        history = self.events[:self.index+1]
        visited = {e['path'] for e in history if e['kind'] in ('visit', 'complete', 'improve', 'prune')}
        pruned = {e['path'] for e in history if e['kind'] == 'prune'}
        event, path = history[-1], history[-1]['path']
        if event['kind'] in ('seed', 'done'):
            path = path[:-1]
        active = {tuple(path[:i]) for i in range(1, len(path)+1)}
        for prefix in sorted(self.positions, key=len):
            x, y = point(prefix)
            skipped = any(len(prefix) > len(p) and prefix[:len(p)] == p for p in pruned)
            color = '#f1f5f9' if prefix not in visited else '#dbeafe'
            if prefix in active:
                color = '#fde68a'
            if prefix in pruned:
                color = '#fca5a5'
            elif skipped:
                color = '#fee2e2'
            if event['kind'] == 'done' and prefix in active:
                color = '#86efac'
            if len(prefix) > 1:
                px, py = point(prefix[:-1])
                self.canvas.create_line(px, py, x, y, fill='#ef4444' if skipped or prefix in pruned else '#f59e0b' if prefix in active else '#cbd5e1', dash=(2, 2) if skipped else (), width=2 if prefix in active else 1)
            radius = 8 if self.leaves > 6 else 12
            self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill=color, outline='#cbd5e1')
            self.canvas.create_text(x, y, text=self.data.ids[prefix[-1]], fill='#a3a3a3' if skipped else '#172033', font=('Segoe UI', 7 if radius == 8 else 9, 'bold'))
            if prefix in pruned:
                self.canvas.create_line(x-6, y-6, x+6, y+6, fill='#b91c1c', width=2)
                self.canvas.create_line(x-6, y+6, x+6, y-6, fill='#b91c1c', width=2)


class SearchAnimation(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.viewport = tk.Canvas(self, bg='#f1f5f9', highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient='vertical', command=self.viewport.yview)
        scrollbar.pack(side='right', fill='y')
        self.viewport.configure(yscrollcommand=scrollbar.set)
        self.viewport.pack(side='left', fill='both', expand=True)
        body = self.body = ttk.Frame(self.viewport, padding=8)
        window = self.viewport.create_window(0, 0, window=body, anchor='nw')
        self.viewport.bind('<Configure>', lambda e: self.viewport.itemconfigure(window, width=e.width))
        body.bind('<Configure>', lambda e: self.viewport.configure(scrollregion=self.viewport.bbox('all')))
        self.data, self.timer, self.cursor, self.traces, self.running = None, None, 0, {}, False
        ttk.Label(body, text='Lihat prosesnya, bukan hanya rute akhirnya', font=('Segoe UI', 13, 'bold')).pack(anchor='w')
        ttk.Label(body, text='Mulai di D0. Turun satu tingkat = pilih satu pelanggan berikutnya. Ikuti jalur kuning, lalu baca alasan di bawah panel.', style='Sub.TLabel', wraplength=1060).pack(anchor='w')
        self.description = tk.StringVar(value='Data belum dimuat.')
        ttk.Label(body, textvariable=self.description, wraplength=1060).pack(anchor='w', pady=(2, 5))
        controls = ttk.Frame(body)
        controls.pack(fill='x')
        self.count = tk.StringVar(value='4')
        ttk.Label(controls, text='Jumlah pelanggan:').pack(side='left')
        self.example = ttk.Combobox(controls, textvariable=self.count, values=('3', '4'), width=3, state='readonly')
        self.example.pack(side='left', padx=(5, 8))
        self.example.bind('<<ComboboxSelected>>', lambda e: self.prepare())
        self.play_button = ttk.Button(controls, text='Mulai', command=self.toggle)
        self.play_button.pack(side='left')
        ttk.Button(controls, text='Langkah →', command=self.single_step).pack(side='left', padx=5)
        ttk.Button(controls, text='Ulangi', command=self.reset).pack(side='left')
        self.speed = tk.DoubleVar(value=3)
        ttk.Label(controls, text='Kecepatan:').pack(side='left', padx=(10, 3))
        ttk.Scale(controls, from_=1, to=12, variable=self.speed, length=95).pack(side='left')
        ttk.Button(controls, text='Hasil akhir', command=self.finish).pack(side='right')
        ttk.Label(body, text='Kuning: jalur aktif  •  Biru muda: diperiksa  •  Merah / ×: dipangkas  •  Merah pucat: dilewati  •  Hijau: solusi akhir', style='Sub.TLabel', wraplength=1060).pack(anchor='w', pady=5)
        row = ttk.Frame(body)
        row.pack(fill='both', expand=True)
        row.columnconfigure(0, weight=1, uniform='panes')
        row.columnconfigure(1, weight=1, uniform='panes')
        row.rowconfigure(0, weight=1)
        self.panes = {a: SearchPane(row, a) for a in ('brute_force', 'pruning')}
        for col, pane in enumerate(self.panes.values()):
            pane.grid(row=0, column=col, sticky='nsew')
        self.summary = tk.StringVar()
        ttk.Label(body, textvariable=self.summary, wraplength=1060, font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(5, 2))
        ttk.Label(body, text='Demo satu kelompok pelanggan, bukan seluruh pembagian 2 motor. Jejak memakai fungsi pencarian asli.\nSatu ketukan = satu peristiwa. Durasi playback bukan waktu eksekusi algoritma.', style='Sub.TLabel', wraplength=1060).pack(anchor='w')

        def bind_scroll(widget):
            widget.bind('<MouseWheel>', self.scroll, add='+')
            for child in widget.winfo_children():
                bind_scroll(child)
        bind_scroll(body)

    def scroll(self, event):
        bounds = self.viewport.bbox('all')
        if bounds and bounds[3] > self.viewport.winfo_height():
            self.viewport.yview_scroll(-1 if event.delta > 0 else 1, 'units')
            return 'break'

    def set_data(self, data):
        self.pause()
        self.data = data
        counts = tuple(str(i) for i in range(1, min(4, len(data.ids)-1)+1))
        self.example.configure(values=counts)
        self.count.set(counts[-1])
        self.prepare()

    def prepare(self):
        self.pause()
        self.traces = {}
        if self.data is None:
            return
        try:
            members, self.traces, _ = build_demo(self.data, int(self.count.get()))
        except ValueError as exc:
            self.description.set(str(exc))
            self.play_button.configure(state='disabled')
            for pane in self.panes.values():
                pane.events = []
                pane.canvas.delete('all')
                for var in (pane.counters, pane.best, pane.path, pane.reason):
                    var.set('')
                pane.operation.configure(text='Pilih contoh yang muat satu motor')
            self.summary.set('Demo tidak tersedia untuk ukuran kelompok ini.')
            return
        self.play_button.configure(state='normal')
        self.description.set(f"Data asli: {', '.join(self.data.ids[i] for i in members)} · {sum(self.data.demands[i] for i in members)} paket. Kedua panel mencari urutan terbaik untuk kelompok yang sama.")
        for a, pane in self.panes.items():
            pane.set_trace(self.data, members, self.traces[a])
        self.reset()

    def pause(self):
        self.running = False
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None
        self.play_button.configure(text='Mulai' if self.cursor == 0 else 'Lanjutkan')

    def toggle(self):
        if self.running:
            self.pause()
        elif self.traces:
            if self.cursor >= self.limit():
                self.reset()
            self.running = True
            self.play_button.configure(text='Jeda')
            self.tick()

    def limit(self):
        return max((len(v)-1 for v in self.traces.values()), default=0)

    def tick(self):
        self.timer = None
        if not self.running:
            return
        self.advance()
        if self.cursor >= self.limit():
            self.pause()
            self.play_button.configure(text='Putar lagi')
        else:
            self.timer = self.after(round(1000/max(1, self.speed.get())), self.tick)

    def single_step(self):
        self.pause()
        self.advance()

    def advance(self):
        if self.traces:
            self.cursor = min(self.cursor+1, self.limit())
            self.render()

    def render(self):
        for pane in self.panes.values():
            pane.show(self.cursor)
        if self.cursor >= self.limit() and self.traces:
            a, b = [self.traces[k][-1] for k in ('brute_force', 'pruning')]
            self.summary.set(f"Selesai: jarak keduanya {a['best']:,.2f} m. Brute Force {a['states']} simpul; pruning {b['states']} simpul, {b['pruned']} cabang dipangkas. Hasil sama, usaha berbeda.")
        else:
            self.summary.set(f"Ketukan {self.cursor}/{self.limit()} · Panel yang selesai lebih dulu menunggu. Gunakan Jeda dan Langkah untuk menjelaskan tiap cabang.")

    def reset(self):
        self.pause()
        self.cursor = 0
        self.play_button.configure(text='Mulai')
        self.render()

    def finish(self):
        self.pause()
        self.cursor = self.limit()
        self.render()

    def destroy(self):
        self.pause()
        super().destroy()
