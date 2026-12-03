"""Eksekusi Python dan Java pada workbook yang sama; tidak menulis input referensi."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.cvrp_solver import solve
from src.research_data import load_research_workbook, JAVA_SOURCE, RESEARCH_WORKBOOK


def parse_java(text):
    results = {}
    for section in text.split('=== '):
        if not (section.startswith('Backtracking + Pruning ===') or section.startswith('Brute Force (Tanpa Pruning) ===')):
            continue
        key = 'pruning' if section.startswith('Backtracking') else 'brute_force'
        number = lambda pattern: float(re.search(pattern, section).group(1).replace(',', ''))
        routes = []
        for vehicle in ('V1','V2'):
            stops = re.search(vehicle+r' Rute\s*:\s*([^\r\n]+)', section).group(1).split(' -> ')
            match = re.search(vehicle+r' Muatan:\s*(\d+) / (\d+) paket \| Jarak: ([\d,.]+) m', section)
            routes.append(dict(vehicle=vehicle, stops=stops, load=int(match[1]),
                               capacity=int(match[2]), distance_m=float(match[3].replace(',',''))))
        results[key] = dict(total_distance_m=number(r'Total Jarak\s*:\s*([\d,.]+) m'),
                            states=int(number(r'Nodes Explored:\s*([\d,]+) state')),
                            elapsed_ms=number(r'Waktu Eksekusi:\s*([\d,.]+) ms'), routes=routes)
    if len(results) != 2:
        raise ValueError('Keluaran kedua algoritma Java tidak terbaca: '+text)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbook',type=Path,default=RESEARCH_WORKBOOK)
    parser.add_argument('--java-source',type=Path,default=JAVA_SOURCE)
    parser.add_argument('--output',type=Path,default=ROOT/'reports'/'research_validation.json')
    args = parser.parse_args()
    protected = [args.workbook,args.java_source]
    provenance = json.loads((ROOT/'reference'/'provenance.json').read_text())
    protected += [Path(v['source']) for v in provenance.values() if Path(v['source']).exists()]
    hashes = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
    data = load_research_workbook(args.workbook)
    print('Menjalankan source Java pada workbook penelitian…',flush=True)
    command = ['java','-Duser.language=en','-Duser.country=US',str(args.java_source),str(args.workbook)]
    java_process = subprocess.run(command,capture_output=True,text=True,check=True)
    java = parse_java(java_process.stdout)
    python = {}
    for method in ('pruning','brute_force'):
        print('Python '+method+'…',flush=True)
        python[method] = solve(data,method)
        print(f"{method}: {python[method]['states']:,} state, {python[method]['total_distance_m']:.10f} m",flush=True)
    checks = {}
    for method in python:
        a,b = python[method],java[method]
        checks[method] = dict(states=a['states']==b['states'],
                             total_at_java_print_precision=round(a['total_distance_m'],1)==b['total_distance_m'],
                             routes=[r['stops'] for r in a['routes']]==[r['stops'] for r in b['routes']],
                             loads=[r['load'] for r in a['routes']]==[r['load'] for r in b['routes']],
                             capacities=[r['capacity'] for r in a['routes']]==[r['capacity'] for r in b['routes']],
                             route_distances_at_java_print_precision=all(round(x['distance_m'],1)==y['distance_m'] for x,y in zip(a['routes'],b['routes'])))
    unchanged = all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in hashes.items())
    report = dict(workbook=str(args.workbook),java_source=str(args.java_source),
                  source_hashes=hashes,protected_inputs_unchanged=unchanged,
                  comparison_precision='Java prints distances with one decimal; routes, loads and states compared exactly.',
                  python=python,java=java,checks=checks,
                  java_stdout=java_process.stdout,
                  passed=unchanged and all(all(c.values()) for c in checks.values()))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS' if report['passed'] else 'FAIL',str(args.output),flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
