"""Baca workbook Java langsung tanpa membulatkan/mengubah data penelitian."""
import math
from pathlib import Path, PurePosixPath
import zipfile
import xml.etree.ElementTree as ET
from .cvrp_solver import Dataset

REFERENCE = Path(__file__).resolve().parents[1]/'reference'
RESEARCH_WORKBOOK = REFERENCE/'Dataset_VRP_Surakarta_v3.xlsx'
JAVA_SOURCE = REFERENCE/'ACVRP_Solver.java'
MAP_ROUNDING_TOLERANCE = 0.05 + 0.005 + 1e-6  # dua tahap pembulatan: graf→CSV→Excel


def read_workbook(path):
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        strings = []
        if 'xl/sharedStrings.xml' in z.namelist():
            strings = [''.join(si.itertext()) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si', ns)]
        rels = {r.attrib['Id']:r.attrib['Target'] for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        sheets = {}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('s:sheets/s:sheet', ns):
            target = rels[sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            target = target.lstrip('/') if target.startswith('/') else str(PurePosixPath('xl')/target)
            rows = []
            for row in ET.fromstring(z.read(target)).findall('s:sheetData/s:row', ns):
                values = []
                for cell in row.findall('s:c', ns):
                    col = 0
                    for c in cell.attrib['r']:
                        if not c.isalpha():
                            break
                        col = col*26+ord(c.upper())-64
                    while len(values) < col:
                        values.append('')
                    node = cell.find('s:v', ns)
                    value = node.text if node is not None else ''
                    kind = cell.attrib.get('t', 'n')
                    if kind == 's' and value:
                        value = strings[int(value)]
                    elif kind == 'inlineStr':
                        inline = cell.find('s:is', ns)
                        value = ''.join(inline.itertext()) if inline is not None else ''
                    elif kind == 'n' and value:
                        value = float(value)
                    values[col-1] = value
                rows.append(values)
            sheets[sheet.attrib['name']] = rows
    return sheets


def load_research_workbook(path=RESEARCH_WORKBOOK):
    path = Path(path).resolve()
    sheets = read_workbook(path)
    capacity = math.floor(float(sheets['Kendaraan'][1][2])+.5)  # Math.round Java
    ids, demands = ['D0'], [0]
    for row in sheets['Demand'][1:]:
        if len(row) < 3 or not str(row[0]).startswith('C'):
            break
        ids.append(str(row[0]))
        demands.append(math.floor(float(row[2])+.5))
    rows = sheets['Matriks Jarak']
    if [str(v) for v in rows[0][1:len(ids)+1]] != ids:
        raise ValueError('Urutan kolom Excel tidak cocok dengan urutan Demand yang dibaca Java.')
    if [str(r[0]) for r in rows[1:len(ids)+1]] != ids:
        raise ValueError('Urutan baris Excel tidak cocok dengan urutan Demand.')
    matrix = [[float(rows[i+1][j+1]) for j in range(len(ids))] for i in range(len(ids))]
    if capacity <= 0 or any(d <= 0 for d in demands[1:]) or any(not math.isfinite(x) or x < 0 for row in matrix for x in row):
        raise ValueError('Workbook mengandung demand, kapasitas, atau jarak yang tidak valid.')
    locations = {str(r[0]):r for r in sheets.get('Lokasi', [])[1:] if len(r) >= 5}
    coordinates = [(float(locations[i][3]),float(locations[i][4])) if i in locations else (0.0,0.0) for i in ids]
    names = [str(locations[i][1]) if i in locations else i for i in ids]
    # Persis Java: CAPACITY diambil dari V1 dan dipakai kedua kendaraan.
    return Dataset(ids, names, coordinates, demands, ['V1','V2'], [capacity,capacity],
                   matrix, source_kind='xlsx', source_path=str(path))
