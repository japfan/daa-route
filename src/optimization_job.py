"""Worker proses terpisah agar pencarian CPU-bound tidak menahan event loop Tk."""
import multiprocessing as mp
from .cvrp_solver import solve, Cancelled


def run_optimization(data, algorithms, cancel, events):
    labels={'brute_force':'Brute Force','pruning':'Backtracking + Pruning'}
    try:
        for algorithm in algorithms:
            events.put(('status',f'Menghitung {labels[algorithm]}…'))
            result=solve(data,algorithm,cancel,
                         lambda states,snapshot:events.put(('progress',(states,None))))
            events.put(('result',result))
        events.put(('done',None))
    except Cancelled:
        events.put(('cancelled',None))
    except Exception as exc:
        events.put(('error',str(exc)))


class OptimizationJob:
    def __init__(self,data,algorithms):
        context=mp.get_context('spawn')
        self.cancel=context.Event()
        self.events=context.Queue()
        self.process=context.Process(target=run_optimization,
                                     args=(data,tuple(algorithms),self.cancel,self.events),
                                     daemon=True,name='ACVRP optimization')
        self.closed=False

    def start(self):
        self.process.start()

    def close(self):
        if self.closed:return
        self.closed=True
        self.cancel.set()
        if self.process.pid is not None:
            self.process.join(timeout=.15)
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(timeout=.2)
        self.events.close()
        self.events.join_thread()
