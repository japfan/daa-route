from pathlib import Path
from dataclasses import replace
import math
import tkinter as tk
import unittest
from unittest.mock import patch
from src.cvrp_solver import solve
from src.research_data import load_research_workbook, RESEARCH_WORKBOOK
from src.search_animation import build_demo, build_shared_tree, event_tree_key, SearchAnimation
from test_cvrp import oracle


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load_research_workbook()

    def test_trace_has_no_seed_and_matches_real_solver_and_oracle(self):
        data,traces,results=build_demo(self.data,4)
        self.assertGreater(sum(data.demands),data.capacities[0])
        self.assertEqual(self.data.capacities,[30,30])
        for method,events in traces.items():
            plain=solve(data,method)
            self.assertAlmostEqual(results[method]['total_distance_m'],oracle(data))
            self.assertEqual(results[method]['states'],plain['states'])
            self.assertEqual(results[method]['routes'],plain['routes'])
            self.assertEqual(events[0]['kind'],'start')
            self.assertTrue(math.isinf(events[0]['best']))
            self.assertFalse(any(e['kind']=='seed' for e in events))
            visits=[e for e in events if e['kind']=='visit']
            self.assertEqual([e['node_id'] for e in visits],list(range(1,plain['states']+1)))
            first=next(e for e in events if e['kind']=='improve')
            self.assertEqual(first['complete_routes'],1)
            self.assertTrue(all(math.isinf(e['best']) for e in events[:events.index(first)]))
            self.assertTrue(first['best_routes'][0] and first['best_routes'][1])
            self.assertTrue(any(e['kind']=='return_depot' for e in events))
            self.assertTrue(any(e['kind']=='switch' and e['vehicle']==2 and e['load']==0 for e in events))
            self.assertTrue(any(e['kind']=='backtrack' for e in events))
            self.assertTrue(any(e['kind']=='capacity' for e in events))
            self.assertEqual(sum(e['kind']=='capacity' for e in events),plain['capacity_rejections'])
            self.assertEqual(sum(e['kind']=='prune' for e in events),plain['pruned'])
            self.assertEqual(events[-1]['kind'],'done')
            self.assertEqual(events[-1]['unvisited'],())
            self.assertFalse(any('bound' in e for e in events))
        self.assertEqual(results['brute_force']['pruned'],0)
        self.assertGreater(results['pruning']['pruning_counts']['symmetry'],0)
        self.assertGreater(results['pruning']['pruning_counts']['remaining_capacity'],0)

    def test_capacity_and_zero_cost_ties_and_unequal_capacity(self):
        data,_,_=build_demo(self.data,3)
        zero=replace(data,distances=[[0.0]*len(data.ids) for _ in data.ids])
        for method in ('brute_force','pruning'):
            self.assertEqual(solve(zero,method)['total_distance_m'],0)
        with self.assertRaisesRegex(ValueError,'sama'):
            solve(replace(data,capacities=[10,11]))
        for count in (0,5):
            with self.assertRaises(ValueError):build_demo(self.data,count)

    def test_shared_framework_maps_both_traces_without_changing_events(self):
        import copy
        for count in range(1,5):
            data,traces,results=build_demo(self.data,count)
            original=copy.deepcopy(traces)
            tree=build_shared_tree(data,traces['brute_force'])
            for method,events in traces.items():
                for event in events:
                    self.assertIn(event_tree_key(event),tree['records'])
                    if event['kind']=='prune' and event['reason'] in ('remaining_capacity','distance_return'):
                        key=event_tree_key(event)
                        self.assertEqual(key,(2,event['routes'][0],()))
                        self.assertEqual(tree['records'][key]['parent'],(1,event['routes'][0],()))
                self.assertEqual(results[method]['states'],sum(e['kind']=='visit' for e in events))
            self.assertEqual(traces,original)

    def test_panels_share_positions_skipped_branches_and_scroll(self):
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('1160x800')
        view=SearchAnimation(root);view.pack(fill='both',expand=True);view.set_data(self.data);root.update()
        brute,pruned=[view.panes[k] for k in ('brute_force','pruning')]
        self.assertIs(brute.records,pruned.records)
        self.assertIs(brute.positions,pruned.positions)
        self.assertEqual(brute.leaves,pruned.leaves)
        for index in (0,12,view.limit()):
            view.cursor=index;view.render();root.update_idletasks()
            self.assertAlmostEqual(brute.canvas.xview()[0],pruned.canvas.xview()[0],places=3)
        visited,rejected,skipped=pruned.tree_state()
        self.assertTrue(skipped)
        self.assertTrue(skipped.isdisjoint(visited))
        self.assertTrue(skipped.isdisjoint(rejected))
        self.assertFalse(brute.tree_state()[2])
        self.assertEqual(len(visited),view.demo_results['pruning']['states'])
        view.sync_tree_scroll('moveto',.2)
        self.assertAlmostEqual(brute.canvas.xview()[0],pruned.canvas.xview()[0],places=3)

    def test_full_progress_coalesces_snapshots_instead_of_repainting_every_event(self):
        root=tk.Tk();self.addCleanup(root.destroy)
        view=SearchAnimation(root);view.pack();view.set_data(self.data);root.update()
        snapshot=next(e for e in view.traces['brute_force'] if e['kind']=='visit')
        for i in range(1000):
            view.jobs.put((view.generation,'progress','brute_force',dict(snapshot,states=i)))
        view.after_cancel(view.queue_timer)
        pane=view.panes['brute_force']
        with patch.object(pane,'show_progress',wraps=pane.show_progress) as update:
            view.poll_jobs()
        self.assertEqual(update.call_count,1)
        self.assertEqual(update.call_args.args[0]['states'],999)

    def test_play_pause_step_reset_finish_and_full_worker(self):
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('1160x750')
        view=SearchAnimation(root);view.pack(fill='both',expand=True);view.set_data(self.data);root.update()
        view.single_step();self.assertEqual(view.cursor,1)
        view.toggle();self.assertTrue(view.running);self.assertIsNotNone(view.timer)
        view.pause();self.assertIsNone(view.timer)
        view.finish();self.assertEqual(view.cursor,view.limit());self.assertTrue(view.summary.get().startswith('Selesai:'))
        for pane in view.panes.values():self.assertEqual(pane.events[pane.index]['kind'],'done')
        view.reset();self.assertEqual(view.cursor,0)
        view.count.set('3');view.prepare();self.assertEqual(len(view.panes['brute_force'].members),3)
        demo,_,_=build_demo(self.data,3)
        view.set_data(demo);view.mode.set('Dataset lengkap');view.prepare();view.start_full()
        deadline=root.after(2000,root.quit)
        def check_done():
            if not view.full_running:root.quit()
            else:root.after(20,check_done)
        root.after(20,check_done);root.mainloop();root.after_cancel(deadline)
        self.assertFalse(view.full_running)
        self.assertEqual(set(view.full_results),{'brute_force','pruning'})
        self.assertFalse(view.traces)
        for pane in view.panes.values():
            self.assertFalse(pane.events)
            self.assertIsNotNone(pane.full_result)
        view.set_data(self.data);self.assertFalse(view.full_running)


if __name__=='__main__':unittest.main()
