"""Ukur heartbeat Tk saat Brute Force penuh berjalan; batalkan setelah durasi uji."""
import argparse
import json
from multiprocessing import freeze_support
import os
from pathlib import Path
import statistics
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.app import App
from src.research_data import RESEARCH_WORKBOOK


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds',type=float,default=2.5)
    parser.add_argument('--output',type=Path,default=ROOT/'reports'/'map_responsiveness.json')
    args=parser.parse_args()
    app=App()
    try:
        app.load_research(RESEARCH_WORKBOOK)
        app.notebook.select(0)
        app.after(1600,app.quit);app.mainloop()
        if app.canvas.network is None:raise RuntimeError('Peta penelitian belum termuat.')
        bitmap=app.canvas.bitmap
        app.mode.set('Brute Force');app.start()
        samples=[];previous=[time.perf_counter()]
        def heartbeat():
            now=time.perf_counter();samples.append((now-previous[0])*1000);previous[0]=now
            app.after(20,heartbeat)
        app.after(20,heartbeat);app.after(round(args.seconds*1000),app.quit)
        app.mainloop()
        report=dict(requested_interval_ms=20,samples=len(samples),
                    median_ms=statistics.median(samples),p95_ms=sorted(samples)[int(.95*(len(samples)-1))],
                    max_ms=max(samples),map_loaded=True,
                    background_reused=app.canvas.bitmap is bitmap,
                    gui_pid=os.getpid(),worker_pid=app.optimization_job.process.pid if app.optimization_job else None,
                    note='Uji respons GUI, bukan waktu penyelesaian solver. Job dibatalkan setelah durasi uji.')
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        print(json.dumps(report,indent=2,ensure_ascii=False))
    finally:app.close()


if __name__=='__main__':
    freeze_support()
    main()
