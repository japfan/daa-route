from dataclasses import replace
import os
import queue
import time
import unittest
from src.optimization_job import OptimizationJob
from src.research_data import load_research_workbook
from src.search_animation import build_demo
from src.cvrp_solver import solve


class ProcessWorkerTests(unittest.TestCase):
    def collect(self,job,timeout=8):
        received=[];deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            try:event=job.events.get(timeout=.1)
            except queue.Empty:continue
            received.append(event)
            if event[0] in ('done','error','cancelled'):return received
        self.fail('Worker tidak mengirim hasil dalam batas waktu.')

    def test_spawn_matches_solver_without_sharing_gui_process(self):
        data,_,_=build_demo(load_research_workbook(),4)
        job=OptimizationJob(data,['pruning','brute_force']);self.addCleanup(job.close);job.start()
        self.assertNotEqual(job.process.pid,os.getpid())
        events=self.collect(job)
        self.assertEqual(events[-1][0],'done')
        results=[v for event,v in events if event=='result']
        self.assertEqual(len(results),2)
        for result in results:
            expected=solve(data,result['algorithm'])
            for key in ('states','total_distance_m','routes','pruned','capacity_rejections'):
                self.assertEqual(result[key],expected[key])
        job.close();self.assertFalse(job.process.is_alive())

    def test_cancel_and_error_are_reported_and_children_cleaned_up(self):
        data=load_research_workbook()
        cancelled=OptimizationJob(data,['brute_force']);self.addCleanup(cancelled.close)
        cancelled.cancel.set();cancelled.start()
        self.assertEqual(self.collect(cancelled)[-1][0],'cancelled')
        cancelled.close();self.assertFalse(cancelled.process.is_alive())
        invalid=OptimizationJob(replace(data,capacities=[10,11]),['pruning']);self.addCleanup(invalid.close)
        invalid.start();events=self.collect(invalid)
        self.assertEqual(events[-1][0],'error')
        self.assertIn('sama',events[-1][1])


if __name__=='__main__':unittest.main()
