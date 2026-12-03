"""Animasi jejak rekursi dua kendaraan sesuai ACVRP_Solver.java."""
from dataclasses import replace
import math
import queue
import threading
import tkinter as tk
from tkinter import ttk
from .cvrp_solver import solve, Cancelled


def build_demo(data, count=4):
    count = int(count)
    if not 1 <= count <= min(4, len(data.ids)-1):
        raise ValueError('Pilih 1 sampai 4 pelanggan yang tersedia.')
    indices = list(range(count+1))  # urutan sheet/CSV dipertahankan
    demand = [data.demands[i] for i in indices]
    # Kapasitas khusus DEMO: minimum equal capacity yang memungkinkan pembagian.
    # Tidak mengubah workbook atau kapasitas mode penelitian lengkap.
    total = sum(demand)
    capacity = min(max(sum(demand[i] for i in range(1,count+1) if mask & (1<<(i-1))),
                       total-sum(demand[i] for i in range(1,count+1) if mask & (1<<(i-1))))
                   for mask in range(1<<count))
    demo = replace(data, ids=[data.ids[i] for i in indices], names=[data.names[i] for i in indices],
                   coordinates=[data.coordinates[i] for i in indices], demands=demand,
                   capacities=[capacity,capacity],
                   distances=[[data.distances[i][j] for j in indices] for i in indices], source_kind='demo')
    traces, results = {}, {}
    for method in ('pruning','brute_force'):
        events = []
        results[method] = solve(demo, method, trace=events.append)
        traces[method] = events
    return demo, traces, results


def fmt(value):
    return '∞' if math.isinf(value) else f'{value:,.2f} m'


def event_tree_key(event):
    """Identitas posisi cabang, independen dari nomor state tiap algoritma."""
    route1,route2 = event['best_routes'] if event['kind']=='done' else event['routes']
    vehicle=event['vehicle']
    if event['kind']=='prune' and event['reason'] in ('remaining_capacity','distance_return'):
        # Guard Java ini hanya menolak opsi transisi V1→V2, bukan semua
        # anak V1 yang telah selesai dieksplorasi sebelum guard tersebut.
        return (2,tuple(route1),())
    if event['kind'] in ('prune','capacity') and event['candidate'] is not None:
        if vehicle==1:route1=tuple(route1)+(event['candidate'],)
        else:route2=tuple(route2)+(event['candidate'],)
    return (vehicle,tuple(route1),tuple(route2))


def build_shared_tree(data,events):
    """Kerangka dari jejak Brute Force; tidak menambahkan state ke solver."""
    records={}
    for event in events:
        if event['kind'] not in ('visit','prune','capacity'):continue
        key=event_tree_key(event)
        if key in records:continue
        vehicle,route1,route2=key
        route=route1 if vehicle==1 else route2
        if vehicle==2 and not route2:parent=(1,route1,())
        elif vehicle==2:parent=(2,route1,route2[:-1])
        elif route1:parent=(1,route1[:-1],())
        else:parent=None
        records[key]=dict(parent=parent,depth=len(route1)+len(route2)+(vehicle==2),
                          label=data.ids[route[-1]] if route else data.ids[0],vehicle=vehicle)
    children={key:[] for key in records};roots=[]
    for key,node in records.items():
        if node['parent'] in children:children[node['parent']].append(key)
        else:roots.append(key)
    positions={};leaf=[0]
    def layout(key):
        if children[key]:x=sum(layout(c) for c in children[key])/len(children[key])
        else:x=leaf[0];leaf[0]+=1
        positions[key]=(x,records[key]['depth'])
        return x
    for key in roots:layout(key)
    return dict(records=records,positions=positions,leaves=max(1,leaf[0]))


class SearchPane(ttk.Frame):
    def __init__(self, parent, algorithm):
        super().__init__(parent, padding=14, style='Border.TFrame')
        self.algorithm, self.data, self.events = algorithm, None, []
        self.index, self.members, self.records, self.positions = 0, (), {}, {}
        self.full_result = None
        self.on_tree_scroll = None
        name = 'Brute Force' if algorithm=='brute_force' else 'Backtracking + Pruning'
        ttk.Label(self, text=name, style='Heading.TLabel').pack(anchor='w')
        self.counters, self.best, self.active, self.remaining = [tk.StringVar() for _ in range(4)]
        ttk.Label(self, textvariable=self.counters, font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(5,2))
        ttk.Label(self, textvariable=self.best).pack(anchor='w')
        ttk.Label(self, textvariable=self.active, style='Sub.TLabel').pack(anchor='w',pady=3)
        ttk.Label(self, textvariable=self.remaining, style='Sub.TLabel',wraplength=460).pack(anchor='w')
        self.canvas = tk.Canvas(self,bg='white',highlightthickness=1,highlightbackground='#e1e5eb',height=180)
        self.canvas.pack(fill='both',expand=True,pady=(7,0))
        xscroll = ttk.Scrollbar(self,orient='horizontal',command=self.scroll_tree)
        xscroll.pack(fill='x')
        self.canvas.configure(xscrollcommand=xscroll.set)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.path,self.reason = tk.StringVar(),tk.StringVar()
        self.path_label = ttk.Label(self,textvariable=self.path,font=('Segoe UI',9,'bold'),wraplength=460)
        self.path_label.pack(anchor='w',pady=(7,3))
        self.reason_label = ttk.Label(self,textvariable=self.reason,wraplength=460,font=('Segoe UI',9))
        self.reason_label.pack(fill='x')
        self.operation = tk.Label(self,bg='#edf2f7',fg='#334155',padx=6,pady=4,anchor='w',font=('Segoe UI',9,'bold'))
        self.operation.pack(fill='x',pady=(5,0))
        self.bind('<Configure>',self.wrap)

    def wrap(self,event):
        if event.widget is self:
            for label in (self.path_label,self.reason_label):
                label.configure(wraplength=max(160,event.width-28))

    def clear(self,data,message):
        self.data,self.events,self.full_result = data,[],None
        self.records,self.positions = {},{}
        self.counters.set('State: 0 | Pangkas: 0 | Tolak kapasitas: 0')
        self.best.set('bestDist: ∞')
        self.active.set('V1 di D0 | Muatan: 0/'+str(data.capacities[0]))
        self.remaining.set('Belum dikunjungi: '+', '.join(data.ids[1:]))
        self.path.set('V1: D0\nV2: D0')
        self.reason.set(message)
        self.operation.configure(text='Siap',bg='#edf2f7',fg='#334155')
        self.canvas.delete('all')
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        self.canvas.configure(scrollregion=(0,0,w,h))
        self.canvas.xview_moveto(0)
        self.canvas.create_text(w/2,h/2,text='Pohon ditampilkan dalam mode Demo kecil.',fill='#667085')

    def scroll_tree(self,*args):
        if self.on_tree_scroll is not None:self.on_tree_scroll(*args)
        else:self.canvas.xview(*args)

    def set_trace(self,data,events,tree=None):
        self.clear(data,'')
        self.members = tuple(range(1,len(data.ids)))
        self.events = events
        if tree is None:tree=build_shared_tree(data,events)
        self.records,self.positions,self.leaves=tree['records'],tree['positions'],tree['leaves']
        self.show(0)

    def tree_state(self):
        history=self.events[:self.index+1]
        visited={event_tree_key(e) for e in history if e['kind']=='visit'}
        rejected={event_tree_key(e) for e in history if e['kind'] in ('prune','capacity')}
        skipped=set()
        for key,node in self.records.items():
            if key in visited or key in rejected:continue
            parent=node['parent']
            while parent in self.records:
                if parent in rejected:
                    skipped.add(key);break
                parent=self.records[parent]['parent']
        return visited,rejected,skipped

    def focus_fraction(self,key):
        w=self.canvas.winfo_width();width=max(w,self.leaves*38+32)
        x,_=self.positions[key]
        screen_x=25+(width-50)*(x+.5)/self.leaves
        return max(0,(screen_x-w/2)/width)

    def show(self,index):
        if not self.events:return
        self.index=min(index,len(self.events)-1)
        e=self.events[self.index];kind=e['kind'];data=self.data
        self.counters.set(f"State: {e['states']:,} | Pangkas: {e['pruned']:,} | Tolak kapasitas: {e['capacity_rejections']:,}")
        self.best.set(f"Jarak kumulatif: {fmt(e['cost'])} | bestDist: {fmt(e['best'])}")
        self.active.set(f"V{e['vehicle']} di {data.ids[e['current']]} | Muatan: {e['load']}/{e['capacity']} paket")
        self.remaining.set('Belum dikunjungi: '+(', '.join(data.ids[i] for i in e['unvisited']) or 'tidak ada'))
        routes=e['best_routes'] if kind=='done' else e['routes']
        def route_label(i,r):
            stops=[data.ids[0]]+[data.ids[j] for j in r]
            if r and (kind in ('done','complete','improve') or i+1<e['vehicle'] or kind in ('switch','return_depot')):
                stops.append(data.ids[0])
            return f'V{i+1}: '+' → '.join(stops)
        self.path.set('\n'.join(route_label(i,r) for i,r in enumerate(routes)))
        reason=e['reason'];candidate=e['candidate']
        if kind=='start':
            text,badge='bestDist dimulai tak hingga. Belum ada solusi lengkap.','Mulai dari D0'
        elif kind=='visit':
            text,badge='Masuk rekursi: nodesExplored bertambah satu. Pelanggan dicoba menurut indeks input.','Periksa state'
        elif kind=='capacity':
            text=f"{e['load']} + {data.demands[candidate]} > {e['capacity']}: {data.ids[candidate]} ditolak pada kedua metode. Tidak masuk rekursi."
            badge='Kapasitas tidak cukup'
        elif kind=='prune':
            badge='Pangkas cabang'
            if reason=='symmetry':
                text=f"Awal V2 {data.ids[candidate]} berindeks lebih kecil dari awal V1 {data.ids[e['routes'][0][0]]}. Symmetry Breaking; tidak masuk rekursi."
            elif reason=='remaining_capacity':
                text=f"Demand tersisa {e['remaining_demand']} > kapasitas V2 {e['capacity']}. Opsi beralih ke V2 dihentikan setelah opsi perluasan V1 selesai."
            else:
                value=e['proposed_cost'] if e['proposed_cost'] is not None else e['cost']
                where={'distance_entry':'biaya state','distance_child':'biaya setelah menambah pelanggan','distance_return':'biaya setelah kembali ke D0'}[reason]
                text=f"Distance Bound: {where} {fmt(value)} ≥ bestDist {fmt(e['best'])}. "+('State sudah dihitung.' if reason=='distance_entry' else 'Tidak membuat state rekursi baru.')
        elif kind=='return_depot':
            text=f"Kembali dari {data.ids[e['current']]} ke D0. Total kumulatif menjadi {fmt(e['proposed_cost'])}."
            badge='Kembali ke depot'
        elif kind=='switch':
            text,badge='V1 sudah kembali ke D0. Beralih ke V2, muatan direset ke nol. State V2 dihitung pada pemanggilan berikutnya.','Beralih ke V2'
        elif kind=='backtrack':
            text,badge='Undo: hapus pelanggan terakhir dari rute dan tandai belum dikunjungi. Lanjutkan pilihan berikutnya pada pemanggil.','Backtrack'
            if reason=='switch_return':text='Pencarian V2 selesai. Kembali ke percabangan V1.'
        elif kind=='improve':
            text,badge=f"Semua pelanggan terlayani dan motor aktif kembali ke D0. Simpan total {fmt(e['best'])} sebagai bestDist baru.",'Solusi terbaik diperbarui'
        elif kind=='complete':
            text,badge='Solusi lengkap tidak lebih pendek daripada bestDist. Patokan tetap.','Solusi lengkap'
        else:text,badge='Pencarian selesai. Rute dan state berasal dari eksekusi aktual.','Selesai'
        self.reason.set(text)
        self.operation.configure(text=badge,bg='#fee2e2' if kind in ('prune','capacity') else '#dcfce7' if kind in ('improve','done') else '#fef3c7',fg='#334155')
        self.draw()

    def show_progress(self,snapshot):
        self.counters.set(f"State: {snapshot['states']:,} | Pangkas: {snapshot['pruned']:,} | Tolak kapasitas: {snapshot['capacity_rejections']:,}")
        self.best.set(f"Jarak kumulatif: {fmt(snapshot['cost'])} | bestDist: {fmt(snapshot['best'])}")
        self.active.set(f"V{snapshot['vehicle']} di {self.data.ids[snapshot['current']]} | Muatan: {snapshot['load']}/{snapshot['capacity']} paket")
        self.remaining.set('Belum dikunjungi: '+(', '.join(self.data.ids[i] for i in snapshot['unvisited']) or 'tidak ada'))
        self.path.set('\n'.join(f"V{i+1}: "+' → '.join([self.data.ids[0]]+[self.data.ids[j] for j in r]) for i,r in enumerate(snapshot['routes'])))
        self.reason.set('Mode lengkap tidak menyimpan event atau merender pohon. Counter diperbarui berkala.')
        self.operation.configure(text='Menghitung',bg='#edf2f7')

    def set_result(self,data,result):
        self.clear(data,'')
        self.full_result=result
        self.counters.set(f"State: {result['states']:,} | Pangkas: {result['pruned']:,} | Tolak kapasitas: {result['capacity_rejections']:,}")
        self.best.set('bestDist: '+fmt(result['total_distance_m']))
        self.active.set('Dua kendaraan kembali ke depot')
        self.remaining.set('Belum dikunjungi: tidak ada' if math.isfinite(result['total_distance_m']) else 'Tidak ditemukan solusi layak')
        self.path.set('\n'.join(f"{r['vehicle']}: {' → '.join(r['stops'])} | {r['load']}/{r['capacity']} paket" for r in result['routes']))
        self.reason.set('Pangkas tambahan: '+', '.join(f'{k}={v:,}' for k,v in result['pruning_counts'].items()))
        self.operation.configure(text='Selesai',bg='#dcfce7')
        self.draw()

    def draw(self):
        self.canvas.delete('all')
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        if self.full_result is not None:
            self.canvas.configure(scrollregion=(0,0,w,h))
            self.canvas.create_text(w/2,h/2,text=f"Dataset lengkap\n{self.full_result['states']:,} state\nPohon tidak dirender",justify='center',fill='#667085',font=('Segoe UI',12))
            return
        if not self.events:
            self.canvas.configure(scrollregion=(0,0,w,h))
            if self.data is not None:
                self.canvas.create_text(w/2,h/2,text='Pohon ditampilkan dalam mode Demo kecil.',fill='#667085')
            return
        e=self.events[self.index]
        width=max(w,self.leaves*38+32)
        max_depth=max((d for _,d in self.positions.values()),default=1)
        def point(key):
            x,d=self.positions[key]
            return (25+(width-50)*(x+.5)/self.leaves,18+d*max(100,h-38)/max(1,max_depth))
        visited,rejected,skipped=self.tree_state()
        current=event_tree_key(e);active=set()
        while current in self.records and current not in active:
            active.add(current);current=self.records[current]['parent']
        for key,node in self.records.items():
            x,y=point(key);parent=node['parent']
            if parent in self.records:
                px,py=point(parent)
                self.canvas.create_line(px,py,x,y,fill='#ead8d8' if key in skipped else '#e2e8f0' if key not in active else '#e6ab37',
                                        dash=(2,2) if key in skipped else (),width=2 if key in active else 1)
            color='#dbeafe' if key in visited else '#f8fafc'
            if key in active:color='#fde68a'
            if key in rejected:color='#fecaca'
            if key in skipped:color='#fff5f5'
            if e['kind'] in ('done','improve') and key in active:color='#bbf7d0'
            self.canvas.create_oval(x-11,y-9,x+11,y+9,fill=color,outline='#e4c7c7' if key in skipped else ('#2563eb','#e87918')[node['vehicle']-1])
            self.canvas.create_text(x,y,text=node['label'],font=('Segoe UI',8),fill='#ba9c9c' if key in skipped else '#202733')
            if key in rejected:self.canvas.create_text(x+13,y-7,text='×',fill='#b91c1c',font=('Segoe UI',10,'bold'))
        self.canvas.configure(scrollregion=(0,0,width,h))


class SearchAnimation(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent)
        self.viewport=tk.Canvas(self,bg='white',highlightthickness=0)
        scrollbar=ttk.Scrollbar(self,orient='vertical',command=self.viewport.yview)
        scrollbar.pack(side='right',fill='y');self.viewport.configure(yscrollcommand=scrollbar.set)
        self.viewport.pack(side='left',fill='both',expand=True)
        body=ttk.Frame(self.viewport,padding=16);self.body=body
        window=self.viewport.create_window(0,0,window=body,anchor='nw')
        self.viewport.bind('<Configure>',lambda e:self.viewport.itemconfigure(window,width=e.width))
        body.bind('<Configure>',lambda e:self.viewport.configure(scrollregion=self.viewport.bbox('all')))
        self.data=None;self.timer=None;self.cursor=0;self.traces={};self.running=False
        self.full_results={};self.full_running=False;self.worker_cancel=threading.Event()
        self.generation=0;self.jobs=queue.Queue()
        ttk.Label(body,text='Pencarian dua kendaraan',style='Heading.TLabel').pack(anchor='w')
        self.description=tk.StringVar(value='Pilih dataset atau buka Excel penelitian.')
        ttk.Label(body,textvariable=self.description,wraplength=1040).pack(anchor='w',pady=(4,8))
        controls=ttk.Frame(body);controls.pack(fill='x')
        self.mode=tk.StringVar(value='Demo kecil')
        self.mode_box=ttk.Combobox(controls,textvariable=self.mode,values=('Demo kecil','Dataset lengkap'),state='readonly',width=17)
        self.mode_box.pack(side='left',padx=(0,8));self.mode_box.bind('<<ComboboxSelected>>',lambda e:self.prepare())
        self.count=tk.StringVar(value='4')
        self.example=ttk.Combobox(controls,textvariable=self.count,values=('3','4'),width=3,state='readonly')
        self.example.pack(side='left',padx=(0,8));self.example.bind('<<ComboboxSelected>>',lambda e:self.prepare())
        self.play_button=ttk.Button(controls,text='Mulai',style='Primary.TButton',command=self.toggle)
        self.play_button.pack(side='left')
        self.step_button=ttk.Button(controls,text='Langkah →',command=self.single_step);self.step_button.pack(side='left',padx=5)
        self.reset_button=ttk.Button(controls,text='Ulangi',command=self.reset);self.reset_button.pack(side='left')
        self.speed=tk.DoubleVar(value=3)
        ttk.Label(controls,text='Kecepatan:').pack(side='left',padx=(10,3))
        ttk.Scale(controls,from_=1,to=12,variable=self.speed,length=80).pack(side='left')
        self.finish_button=ttk.Button(controls,text='Hasil akhir',command=self.finish);self.finish_button.pack(side='right')
        ttk.Label(body,text='Kuning: aktif · Hijau: solusi terbaik · Merah: pangkas/tolak · Border biru: V1 · Border oranye: V2',style='Sub.TLabel',wraplength=1040).pack(anchor='w',pady=7)
        row=ttk.Frame(body);row.pack(fill='both',expand=True)
        row.columnconfigure(0,weight=1,uniform='panes');row.columnconfigure(1,weight=1,uniform='panes');row.rowconfigure(0,weight=1)
        self.panes={a:SearchPane(row,a) for a in ('brute_force','pruning')}
        for col,pane in enumerate(self.panes.values()):
            pane.grid(row=0,column=col,sticky='nsew',padx=(0,6) if col==0 else (6,0))
            pane.on_tree_scroll=self.sync_tree_scroll
        self.summary=tk.StringVar()
        ttk.Label(body,textvariable=self.summary,wraplength=1040,font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(8,4))
        ttk.Label(body,text='Kerangka dan posisi simpul sama. Turunan yang dilewati pruning tetap samar, bukan state yang diperiksa.\nScroll kedua panel tersinkron; fokus playback mengikuti Brute Force. Durasi animasi bukan waktu algoritma.',style='Sub.TLabel',wraplength=1040).pack(anchor='w')
        def bind_scroll(widget):
            widget.bind('<MouseWheel>',self.scroll,add='+')
            for child in widget.winfo_children():bind_scroll(child)
        bind_scroll(body)
        self.queue_timer=self.after(100,self.poll_jobs)

    def scroll(self,event):
        bounds=self.viewport.bbox('all')
        if bounds and bounds[3]>self.viewport.winfo_height():
            self.viewport.yview_scroll(-1 if event.delta>0 else 1,'units');return 'break'

    def set_data(self,data):
        self.pause();self.cancel_full();self.data=data
        values=tuple(str(i) for i in range(1,min(4,len(data.ids)-1)+1))
        self.example.configure(values=values);self.count.set(values[-1]);self.prepare()

    def prepare(self):
        self.pause();self.cancel_full();self.traces={};self.full_results={};self.cursor=0
        if self.data is None:return
        full=self.mode.get()=='Dataset lengkap'
        self.example.configure(state='disabled' if full else 'readonly')
        self.step_button.configure(state='disabled' if full else 'normal')
        self.finish_button.configure(state='disabled' if full else 'normal')
        if full:
            source='Excel penelitian (angka asli)' if self.data.source_kind=='xlsx' else 'CSV terpilih (bukan validasi workbook penelitian)'
            self.description.set(f"Dataset lengkap: {len(self.data.ids)-1} pelanggan, kapasitas {self.data.capacities[0]}/motor. {source}.")
            for pane in self.panes.values():pane.clear(self.data,'Tekan Hitung lengkap. Tidak ada event jutaan simpul yang disimpan.')
            self.play_button.configure(text='Hitung lengkap',state='normal')
            self.summary.set('Mode lengkap mengeksekusi algoritma aktual tanpa rendering pohon.')
            return
        try:
            demo,self.traces,self.demo_results=build_demo(self.data,self.count.get())
        except ValueError as exc:
            self.description.set(str(exc));self.play_button.configure(state='disabled');return
        self.description.set(f"DEMO: {', '.join(demo.ids[1:])} · kapasitas khusus demo {demo.capacities[0]}/motor. Matriks subset dari input; bukan hasil penelitian lengkap.")
        tree=build_shared_tree(demo,self.traces['brute_force'])
        for method,pane in self.panes.items():pane.set_trace(demo,self.traces[method],tree)
        self.play_button.configure(text='Mulai',state='normal');self.render()

    def pause(self):
        self.running=False
        if self.timer is not None:self.after_cancel(self.timer);self.timer=None
        if not self.full_running:self.play_button.configure(text='Hitung lengkap' if self.mode.get()=='Dataset lengkap' else ('Mulai' if self.cursor==0 else 'Lanjutkan'))

    def cancel_full(self):
        self.worker_cancel.set();self.generation+=1;self.full_running=False
        self.mode_box.configure(state='readonly');self.reset_button.configure(state='normal')

    def toggle(self):
        if self.mode.get()=='Dataset lengkap':
            if self.full_running:
                self.cancel_full();self.play_button.configure(text='Hitung lengkap');self.summary.set('Perhitungan dibatalkan. Hasil yang selesai tetap tersedia.')
            else:self.start_full()
        elif self.running:self.pause()
        elif self.traces:
            if self.cursor>=self.limit():self.reset()
            self.running=True;self.play_button.configure(text='Jeda');self.tick()

    def start_full(self):
        if self.data is None:return
        self.cancel_full();generation=self.generation;self.worker_cancel=threading.Event()
        cancel=self.worker_cancel;data=self.data
        self.full_running=True;self.full_results={}
        self.mode_box.configure(state='disabled');self.reset_button.configure(state='disabled')
        self.play_button.configure(text='Batalkan');self.summary.set('Menghitung dataset lengkap. Java menjalankan pruning lalu brute force; urutan ini juga dipakai di sini.')
        for pane in self.panes.values():pane.clear(data,'Menunggu perhitungan.')
        def worker():
            try:
                for method in ('pruning','brute_force'):
                    result=solve(data,method,cancel=cancel,progress=lambda a,b:self.jobs.put((generation,'progress',method,b)))
                    self.jobs.put((generation,'result',method,result))
                self.jobs.put((generation,'done',None,None))
            except Cancelled:self.jobs.put((generation,'cancelled',None,None))
            except Exception as exc:self.jobs.put((generation,'error',None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def poll_jobs(self):
        latest_progress={}
        try:
            while True:
                generation,kind,method,value=self.jobs.get_nowait()
                if generation!=self.generation:continue
                if kind=='progress':latest_progress[method]=value
                elif kind=='result':
                    self.full_results[method]=value;self.panes[method].set_result(self.data,value)
                elif kind in ('done','cancelled','error'):
                    self.full_running=False;self.mode_box.configure(state='readonly');self.reset_button.configure(state='normal');self.play_button.configure(text='Hitung lengkap')
                    if kind=='done':
                        a,b=[self.full_results[k] for k in ('brute_force','pruning')]
                        self.summary.set(f"LENGKAP: {fmt(a['total_distance_m'])}. State Brute Force {a['states']:,}; pruning {b['states']:,}. Sumber: {self.data.source_kind.upper()}.")
                    else:self.summary.set('Dibatalkan.' if kind=='cancelled' else 'Gagal: '+value)
        except queue.Empty:pass
        # Coalesce: satu repaint per panel/tick, agar callback statistik tidak
        # menahan event loop ketika worker menghasilkan banyak snapshot.
        for method,value in latest_progress.items():
            if method not in self.full_results:
                self.panes[method].show_progress(value)
        self.queue_timer=self.after(100,self.poll_jobs)

    def limit(self):return max((len(v)-1 for v in self.traces.values()),default=0)

    def tick(self):
        self.timer=None
        if not self.running:return
        self.advance()
        if self.cursor>=self.limit():self.pause();self.play_button.configure(text='Putar lagi')
        else:self.timer=self.after(round(1000/max(1,self.speed.get())),self.tick)

    def single_step(self):self.pause();self.advance()

    def advance(self):
        if self.traces:self.cursor=min(self.cursor+1,self.limit());self.render()

    def render(self):
        for pane in self.panes.values():pane.show(self.cursor)
        if self.traces:
            brute=self.panes['brute_force']
            key=event_tree_key(brute.events[brute.index])
            if key in brute.positions:
                self.sync_tree_scroll('moveto',brute.focus_fraction(key))
        if self.traces and self.cursor>=self.limit():
            a,b=[self.demo_results[k] for k in ('brute_force','pruning')]
            self.summary.set(f"Selesai: DEMO {fmt(a['total_distance_m'])}. State Brute Force {a['states']}; pruning {b['states']}. Bukan benchmark penelitian.")
        else:self.summary.set(f'Event {self.cursor}/{self.limit()}. Gunakan Jeda dan Langkah untuk melihat undo, pergantian kendaraan, dan alasan pemangkasan.')

    def sync_tree_scroll(self,*args):
        for pane in self.panes.values():pane.canvas.xview(*args)

    def reset(self):
        if self.mode.get()=='Dataset lengkap':self.prepare();return
        self.pause();self.cursor=0;self.play_button.configure(text='Mulai');self.render()

    def finish(self):
        if self.mode.get()=='Dataset lengkap':return
        self.pause();self.cursor=self.limit();self.render()

    def destroy(self):
        self.pause();self.cancel_full();self.after_cancel(self.queue_timer);super().destroy()
