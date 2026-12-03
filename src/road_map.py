"""Peta vektor OSM offline dari GraphML, tanpa paket tambahan atau server tile."""
import csv
import heapq
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import xml.etree.ElementTree as ET
try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk
except ImportError:
    Image = None  # Fallback vektor untuk instalasi Python tanpa Pillow.


def direction_arrows(points, spacing=85, offset=None, size=6):
    """Segitiga berjarak piksel mengikuti arah polyline, termasuk vertex duplikat."""
    segments = [(a, b, math.dist(a, b)) for a, b in zip(points, points[1:]) if a != b]
    total = sum(length for _, _, length in segments)
    if total < size*4:
        return
    target = min(total/2, spacing/2) if offset is None else min(total/2, offset)
    travelled = 0.0
    for a, b, length in segments:
        while target <= travelled+length:
            fraction = (target-travelled)/length
            x, y = a[0]+(b[0]-a[0])*fraction, a[1]+(b[1]-a[1])*fraction
            ux, uy = (b[0]-a[0])/length, (b[1]-a[1])/length
            yield ((x+ux*size, y+uy*size),
                   (x-ux*size-uy*size*.7, y-uy*size+ux*size*.7),
                   (x-ux*size+uy*size*.7, y-uy*size-ux*size*.7))
            target += spacing
        travelled += length


def offset_polyline(points, distance):
    """Offset visual dalam piksel, dengan miter dibatasi pada tikungan tajam."""
    points = [p for i, p in enumerate(points) if i == 0 or p != points[i-1]]
    if len(points) < 2 or distance == 0:
        return list(points)
    normals = []
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        normals.append((-(b[1]-a[1])/length, (b[0]-a[0])/length))
    result = []
    for i, (x, y) in enumerate(points):
        a, b = normals[max(0, i-1)], normals[min(i, len(normals)-1)]
        denominator = 1+a[0]*b[0]+a[1]*b[1]
        if denominator < 1e-6:
            nx, ny = b
        else:
            nx, ny = (a[0]+b[0])/denominator, (a[1]+b[1])/denominator
        length = math.hypot(nx, ny)
        if length > 2:
            nx, ny = nx*2/length, ny*2/length
        result.append((x+nx*distance, y+ny*distance))
    return result


def separate_route_paths(routes, gap=12):
    """routes[vehicle][leg][road edge][point] -> polylines per leg.

    Lane ditetapkan pada geometri edge yang sama, juga bila dilalui terbalik.
    Hanya koordinat gambar yang bergeser; graf dan jarak tetap utuh.
    """
    users = {}
    def identity(section):
        shape = tuple(p for i, p in enumerate(section) if i == 0 or p != section[i-1])
        reverse = shape[::-1]
        key = min(shape, reverse)
        return key, shape == key
    for vehicle, legs in enumerate(routes):
        for sections in legs:
            for section in sections:
                key, forward = identity(section)
                if len(key) >= 2:
                    users.setdefault(key, set()).add((vehicle, forward))
    lanes = {key: {user: (rank-(len(group)-1)/2)*gap for rank, user in enumerate(sorted(group))}
             for key, group in users.items()}
    output = []
    for vehicle, legs in enumerate(routes):
        rendered_legs = []
        for sections in legs:
            points = []
            for section in sections:
                key, forward = identity(section)
                shift = lanes.get(key, {}).get((vehicle, forward), 0)
                shifted = offset_polyline(section, shift if forward else -shift)
                points.extend(shifted)
            rendered_legs.append(points)
        output.append(rendered_legs)
    return output


class RoadNetwork:
    def __init__(self, folder, data, matrix_tolerance=0.021):
        root = ET.parse(Path(folder) / "road_network.graphml").getroot()
        ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
        keys = {k.attrib["id"]: k.attrib["attr.name"] for k in root.findall("g:key", ns)}
        def attrs(element):
            return {keys[e.attrib["key"]]: e.text for e in element.findall("g:data", ns)}
        self.cosine = math.cos(math.radians(data.coordinates[0][0]))
        self.origin = data.coordinates[0]
        self.nodes, self.edges, self.roads = {}, {}, []
        for element in root.findall(".//g:node", ns):
            a = attrs(element)
            self.nodes[element.attrib["id"]] = self.project(float(a["y"]), float(a["x"]))
        seen = set()
        for element in root.findall(".//g:edge", ns):
            a = attrs(element)
            u, v = element.attrib["source"], element.attrib["target"]
            geometry = a.get("geometry", "")
            if geometry.startswith("LINESTRING"):
                coords = [tuple(map(float, pair.split())) for pair in geometry[geometry.index("(")+1:geometry.rindex(")")].split(",")]
                points = [self.project(lat, lon) for lon, lat in coords]
            else:
                points = [self.nodes[u], self.nodes[v]]
            if math.dist(points[-1], self.nodes[u]) < math.dist(points[0], self.nodes[u]):
                points.reverse()
            length = float(a["length"])
            old = self.edges.setdefault(u, {}).get(v)
            if old is None or length < old[0]:
                self.edges[u][v] = (length, points)
            # Dua arah jalan memakai geometri yang sama dengan urutan terbalik.
            # Simpan keduanya untuk routing, tetapi gambar jalan cukup sekali.
            shape = tuple(points)
            signature = (min(u, v), max(u, v), min(shape, shape[::-1]))
            if signature not in seen:
                seen.add(signature)
                xs, ys = zip(*points)
                self.roads.append((points, a.get("name", ""), a.get("highway", ""),
                                   (min(xs), min(ys), max(xs), max(ys))))
        with (Path(folder) / "locations_with_road_nodes.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = {r["ID"]: r for r in csv.DictReader(f)}
        self.stops = {}
        for ident, (lat, lon) in zip(data.ids, data.coordinates):
            row = rows[ident]
            if abs(float(row["Latitude"])-lat) > 1e-8 or abs(float(row["Longitude"])-lon) > 1e-8:
                raise ValueError("Koordinat node jalan tidak cocok. Hitung ulang jaringan dan matriks.")
            node = row["Nearest_Road_Node"]
            if node not in self.nodes:
                raise ValueError("Node lokasi tidak ditemukan dalam jaringan jalan.")
            self.stops[ident] = node
        # Hitung sekali per sumber; cek bahwa rute peta memakai matriks yang sama.
        self.paths = {}
        self.path_sections = {}
        for i, ident in enumerate(data.ids):
            source = self.stops[ident]
            dist, parents, heap = {source: 0.0}, {}, [(0.0, source)]
            targets = set(self.stops.values())
            while heap and targets:
                cost, u = heapq.heappop(heap)
                if cost != dist[u]:
                    continue
                targets.discard(u)
                for v, (length, _) in self.edges.get(u, {}).items():
                    new = cost + length
                    if new < dist.get(v, math.inf):
                        dist[v], parents[v] = new, u
                        heapq.heappush(heap, (new, v))
            for j, dest in enumerate(data.ids):
                target = self.stops[dest]
                if target not in dist or abs(dist[target]-data.distances[i][j]) > matrix_tolerance:
                    raise ValueError("Matriks jarak berbeda dari graf jalan. Hitung ulang jaringan dan matriks.")
                edges, node = [], target
                while node != source:
                    parent = parents[node]
                    edges.append(self.edges[parent][node][1])
                    node = parent
                self.path_sections[ident, dest] = list(reversed(edges))
                points = [point for edge in self.path_sections[ident, dest] for point in edge]
                self.paths[ident, dest] = points or [self.nodes[source]]

    def project(self, lat, lon):
        return ((lon-self.origin[1])*111320*self.cosine, -(lat-self.origin[0])*111320)


class RoadMap(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg="#eef1eb", highlightthickness=1,
                         highlightbackground="#e1e5eb", height=280, cursor="fleur")
        self.network = self.data = self.result = None
        self.scale = 0.25
        self.center = (0, 0)
        self.pending = None
        self.drag_start = None
        self.viewport = (1, 1)
        self.bitmap = self.photo = self.bitmap_item = None
        self.bitmap_network = None
        self.bitmap_center = self.center
        self.bitmap_scale = self.scale
        self.bitmap_viewport = self.viewport
        self.bitmap_padding = 192
        self.road_font = None
        if Image is not None:
            try:
                self.road_font = ImageFont.truetype("segoeui.ttf", 11)
            except OSError:
                self.road_font = ImageFont.load_default()
        self.bind("<Configure>", lambda e: self.schedule())
        self.bind("<ButtonPress-1>", self.begin_drag)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.end_drag)
        self.bind("<MouseWheel>", lambda e: self.zoom(1.35 if e.delta > 0 else 1/1.35, e.x, e.y))
        self.bind("<Button-4>", lambda e: self.zoom(1.35, e.x, e.y))
        self.bind("<Button-5>", lambda e: self.zoom(1/1.35, e.x, e.y))
        controls = tk.Frame(self, bg="white", padx=5, pady=4, highlightthickness=1, highlightbackground="#e1e5eb")
        for label, callback in [("+", lambda: self.zoom(1.5)), ("−", lambda: self.zoom(1/1.5)), ("Semua titik", self.fit)]:
            tk.Button(controls, text=label, command=callback, relief="flat", bg="white", fg="#172033", font=("Segoe UI", 10), padx=8, activebackground="#f0f3f8", cursor="hand2").pack(side="left")
        self.create_window(12, 12, window=controls, anchor="nw", tags="controls")
        self.route_filter = tk.StringVar(value='Semua motor')
        self.route_selector = ttk.Combobox(controls, textvariable=self.route_filter, width=13,
                                           values=('Semua motor',), state='readonly')
        self.route_selector.pack(side='left', padx=6)
        self.route_selector.bind('<<ComboboxSelected>>', lambda e: self.schedule())
        self.tooltip = tk.StringVar(value="Geser peta • Scroll untuk zoom • Klik titik untuk detail")
        self.hint = tk.Label(self, textvariable=self.tooltip, bg="white", fg="#475569", padx=9, pady=5, font=("Segoe UI", 9))
        self.create_window(12, 56, window=self.hint, anchor="nw", tags="controls")

    def set_data(self, data, network):
        self.data, self.network, self.result = data, network, None
        self.route_selector.configure(values=('Semua motor', *data.vehicles))
        self.route_filter.set('Semua motor')
        self.tooltip.set("Geser peta • Scroll untuk zoom • Klik titik untuk detail")
        self.fit()

    def fit(self):
        if self.data is None or self.network is None:
            self.schedule()
            return
        points = [self.network.project(*p) for p in self.data.coordinates]
        if self.result:
            points += [p for route in self.result["routes"] for a, b in zip(route["stops"], route["stops"][1:]) for p in self.network.paths[a, b]]
        xs, ys = zip(*points)
        self.center = ((min(xs)+max(xs))/2, (min(ys)+max(ys))/2)
        self.scale = min(max(self.winfo_width()-160, 200)/max(max(xs)-min(xs), 200),
                         max(self.winfo_height()-140, 150)/max(max(ys)-min(ys), 200))
        self.schedule()

    def screen(self, point):
        # Jangan panggil winfo_* untuk setiap vertex (masing-masing melintasi Tcl).
        return (self.viewport[0]/2+(point[0]-self.center[0])*self.scale,
                self.viewport[1]/2+(point[1]-self.center[1])*self.scale)

    def zoom(self, factor, x=None, y=None):
        x = self.winfo_width()/2 if x is None else x
        y = self.winfo_height()/2 if y is None else y
        old = self.scale
        self.scale = min(5, max(0.025, old*factor))
        self.center = (self.center[0]+(x-self.winfo_width()/2)*(1/old-1/self.scale),
                       self.center[1]+(y-self.winfo_height()/2)*(1/old-1/self.scale))
        # Transform item yang sudah ada untuk feedback langsung, render detail
        # hanya setelah rangkaian scroll berhenti. Overlay kontrol tetap diam.
        ratio = self.scale/old
        self.scale_items(x, y, ratio)
        self.preview_background()
        self.schedule(160)

    def scale_items(self, x, y, ratio):
        # self.scale adalah skala dunia; tk.Canvas.scale adalah operasi canvas.
        tk.Canvas.scale(self, "world", x, y, ratio, ratio)

    def begin_drag(self, event):
        self.drag_start = (event.x, event.y)

    def drag(self, event):
        if self.drag_start:
            x, y = self.drag_start
            dx, dy = event.x-x, event.y-y
            self.center = (self.center[0]-dx/self.scale, self.center[1]-dy/self.scale)
            self.move("world", dx, dy)
            self.preview_background()
            self.drag_start = (event.x, event.y)
            self.schedule(160)

    def end_drag(self, event):
        if self.drag_start is not None:
            self.drag_start = None
            self.schedule()

    def schedule(self, delay=25):
        if self.pending is not None:
            self.after_cancel(self.pending)
        self.pending = self.after(delay, self.redraw)

    def preview_background(self):
        if self.bitmap is None or self.bitmap_item is None:
            return
        w, h = self.viewport
        bw, bh = self.bitmap_viewport
        ratio = self.bitmap_scale/self.scale
        offset_x = (self.center[0]-self.bitmap_center[0])*self.bitmap_scale + bw/2+self.bitmap_padding-w/2*ratio
        offset_y = (self.center[1]-self.bitmap_center[1])*self.bitmap_scale + bh/2+self.bitmap_padding-h/2*ratio
        if math.isclose(ratio, 1.0) and 0 <= offset_x <= self.bitmap.width-w and 0 <= offset_y <= self.bitmap.height-h:
            # Pan pada zoom tetap hanya perlu crop buffer, tanpa resampling.
            x, y = round(offset_x), round(offset_y)
            frame = self.bitmap.crop((x, y, x+w, y+h))
        else:
            # Preview cepat selama scroll; redraw membuat detail tajam setelahnya.
            frame = self.bitmap.transform((w, h), Image.Transform.AFFINE,
                                          (ratio, 0, offset_x, 0, ratio, offset_y),
                                          resample=Image.Resampling.NEAREST, fillcolor="#eef1eb")
        self.photo = ImageTk.PhotoImage(frame, master=self)
        self.itemconfigure(self.bitmap_item, image=self.photo)

    def redraw(self):
        if self.pending is not None:
            self.after_cancel(self.pending)
        self.pending = None
        size = (self.winfo_width(), self.winfo_height())
        cached = (self.bitmap is not None and self.bitmap_item is not None
                  and self.bitmap_network is self.network
                  and self.bitmap_viewport == size
                  and self.bitmap_center == self.center
                  and self.bitmap_scale == self.scale)
        if cached:
            self.delete('map_overlay')
        elif not self.draw_background():
            return
        self.draw_overlays()

    def draw_background(self):
        self.delete("map")
        self.bitmap_item = None
        self.bitmap = None
        w, h = self.winfo_width(), self.winfo_height()
        self.viewport = (w, h)
        if self.data is None:
            self.configure(background='#ffffff')
            self.itemconfigure('controls', state='hidden')
            self.create_text(w/2, h/2, text='Pilih dataset untuk menampilkan peta\nGunakan tombol Buka folder data di kanan atas.',
                             justify='center', fill='#64748b', font=('Segoe UI', 12), tags='map')
            return
        self.configure(background='#eef1eb')
        self.itemconfigure('controls', state='normal')
        if self.network is None:
            self.create_text(w/2, h/2, text="Peta jalan belum tersedia.\nButuh road_network.graphml dan locations_with_road_nodes.csv yang sesuai.", justify="center", fill="#64748b", tags="map")
            self.tag_raise("controls")
            return
        left, top = self.center[0]-w/2/self.scale, self.center[1]-h/2/self.scale
        right, bottom = left+w/self.scale, top+h/self.scale
        pad = self.bitmap_padding if Image is not None else 0
        left, top, right, bottom = left-pad/self.scale, top-pad/self.scale, right+pad/self.scale, bottom+pad/self.scale
        visible = [r for r in self.network.roads if r[3][0] <= right and r[3][2] >= left and r[3][1] <= bottom and r[3][3] >= top
                   and max(r[3][2]-r[3][0], r[3][3]-r[3][1])*self.scale >= 1.5]
        # Koordinat layar dihitung sekali lalu digunakan outline dan isi jalan.
        projected = [(r, [c for p in r[0] for c in self.screen(p)]) for r in visible]
        painter = None
        if Image is not None:
            self.bitmap = Image.new("RGB", (w+2*pad, h+2*pad), "#eef1eb")
            painter = ImageDraw.Draw(self.bitmap)
        for outline in (True, False):
            for (points, name, kind, box), flat in projected:
                major = any(k in kind for k in ("primary", "secondary", "tertiary", "trunk"))
                width = (5.5 if major else 2.8) + (2 if outline else 0)
                color = "#c8cfc4" if outline else ("#ffe3a1" if major else "#ffffff")
                if painter is not None:
                    painter.line([(flat[i]+pad, flat[i+1]+pad) for i in range(0, len(flat), 2)], fill=color, width=round(width), joint="curve")
                else:
                    self.create_line(*flat, fill=color, width=width, capstyle="round", joinstyle="round", tags=("map", "world"))
        # Grid untuk mencegah label jalan saling menimpa.
        occupied = set()
        for points, name, kind, _ in sorted(visible, key=lambda r: "primary" not in r[2]):
            if not name or name.startswith("["):
                continue
            x, y = self.screen(points[len(points)//2])
            cell = (int(x//160), int(y//45))
            if -pad < y < h+pad and -pad < x < w+pad and cell not in occupied:
                occupied.add(cell)
                if painter is not None:
                    painter.text((x+pad, y+pad), name, fill="#74806c", font=self.road_font, anchor="mm")
                else:
                    self.create_text(x, y, text=name, fill="#74806c", font=("Segoe UI", 8), tags=("map", "world"))
        if painter is not None:
            self.bitmap_center, self.bitmap_scale, self.bitmap_viewport = self.center, self.scale, self.viewport
            self.bitmap_item = self.create_image(0, 0, anchor="nw", tags="map")
            self.preview_background()
            self.bitmap_network = self.network
        return True

    def draw_overlays(self):
        w,h=self.viewport
        assignments = {}
        route_arrows = []
        if self.result:
            visible_routes = [(index, route) for index, route in enumerate(self.result['routes'])
                              if self.route_filter.get() in ('Semua motor', route['vehicle'])]
            sections = [[[[self.screen(p) for p in section]
                          for section in self.network.path_sections[a, b]]
                         for a, b in zip(route['stops'], route['stops'][1:])]
                        for _, route in visible_routes]
            separated = separate_route_paths(sections)
            for (index, route), legs in zip(visible_routes, separated):
                color = ('#2563eb', '#e87918')[index]
                assignments.update({i: color for i in route["stops"][1:-1]})
                for leg, points in enumerate(legs):
                    if len(points) < 2:
                        continue
                    flat = [c for p in points for c in p]
                    self.create_line(*flat, fill="white", width=7, capstyle="round", joinstyle="round", tags=("map", "map_overlay", "world"))
                    self.create_line(*flat, fill=color, width=4, capstyle="round", joinstyle="round", tags=("map", "map_overlay", "world", 'route_line', 'vehicle_'+route['vehicle']))
                    for triangle in direction_arrows(list(zip(flat[::2], flat[1::2])), offset=30+(leg*19)%55):
                        x, y = triangle[0]
                        if -15 <= x <= w+15 and -15 <= y <= h+15:
                            route_arrows.append((triangle, color))
        # Panah diulang sepanjang rute, di atas semua garis, agar tidak tertutup
        # garis motor lain atau marker yang menutupi ujung sebuah leg.
        for triangle, color in route_arrows:
            self.create_polygon(*[c for p in triangle for c in p], fill='white', outline=color, width=2,
                                tags=('map', 'map_overlay', 'world', 'route_arrow'))
        for i, ident in enumerate(self.data.ids):
            position = self.network.project(*self.data.coordinates[i])
            x, y = self.screen(position)
            if not -30 < x < w+30 or not -30 < y < h+30:
                continue
            color = "#172033" if i == 0 else assignments.get(ident, "#536f86")
            if self.result:
                sx, sy = self.screen(self.network.nodes[self.network.stops[ident]])
                self.create_line(x, y, sx, sy, fill=color, dash=(3, 3), tags=("map", "map_overlay", "world"))
            tag = "marker_"+ident
            self.create_oval(x-12, y-12, x+12, y+12, fill=color, outline="white", width=2, tags=("map", "map_overlay", "world", tag))
            self.create_text(x, y, text="D" if i == 0 else str(i), fill="white", font=("Segoe UI", 9, "bold"), tags=("map", "map_overlay", "world", tag))
            self.create_rectangle(x-22, y-33, x+22, y-15, fill="white", outline="#d8dfd8", tags=("map", "map_overlay", "world", tag))
            self.create_text(x, y-24, text=ident, fill=color, font=("Segoe UI", 9, "bold"), tags=("map", "map_overlay", "world", tag))
            self.tag_bind(tag, "<Button-1>", lambda e, index=i: self.tooltip.set(f"{self.data.ids[index]} · {self.data.names[index]} · {self.data.demands[index]} paket"))
        self.create_rectangle(0, h-25, w, h, fill="#ffffff", outline="", tags=('map', 'map_overlay'))
        self.create_text(w-10, h-13, text="© OpenStreetMap contributors · ODbL", anchor="e", fill="#64748b", font=("Segoe UI", 8), tags=('map', 'map_overlay'))
        meters = 100 if self.scale >= 0.4 else 500
        length = meters*self.scale
        self.create_line(15, h-13, 15+length, h-13, fill="#475569", width=2, tags=('map', 'map_overlay'))
        self.create_text(20+length, h-13, text=f"≈ {meters} m", anchor="w", fill="#475569", font=("Segoe UI", 8), tags=('map', 'map_overlay'))
        self.tag_raise("controls")

    def destroy(self):
        if self.pending is not None:
            self.after_cancel(self.pending)
            self.pending = None
        super().destroy()
