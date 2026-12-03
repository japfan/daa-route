import hashlib
import json
from pathlib import Path
import unittest
from src.cvrp_solver import load_dataset
from src.research_data import load_research_workbook, read_workbook, REFERENCE, MAP_ROUNDING_TOLERANCE


class ResearchDataTests(unittest.TestCase):
    def test_research_map_accepts_only_documented_rounding_gap(self):
        from src.road_map import RoadNetwork
        data=load_research_workbook()
        graph=RoadNetwork(REFERENCE.parent/'data'/'surakarta',data,matrix_tolerance=MAP_ROUNDING_TOLERANCE)
        self.assertEqual(len(graph.paths),len(data.ids)**2)

    def test_workbook_preserves_java_order_precision_and_capacity(self):
        data=load_research_workbook()
        sheets=read_workbook(REFERENCE/'Dataset_VRP_Surakarta_v3.xlsx')
        self.assertEqual(data.ids,['D0']+[f'C{i}' for i in range(1,11)])
        self.assertEqual(data.demands,[0,5,6,6,7,8,2,3,5,3,4])
        self.assertEqual(data.capacities,[30,30])
        self.assertEqual(data.distances[4][8],sheets['Matriks Jarak'][5][9])
        self.assertEqual(data.distances[4][8],329.9)
        csv=load_dataset(REFERENCE.parent/'data'/'surakarta')
        self.assertNotEqual(csv.distances[4][8],data.distances[4][8])
        self.assertEqual(data.source_kind,'xlsx')

    def test_protected_reference_copies_match_original_hashes(self):
        provenance=json.loads((REFERENCE/'provenance.json').read_text())
        for name in ('ACVRP_Solver.java','Dataset_VRP_Surakarta_v3.xlsx'):
            self.assertEqual(hashlib.sha256((REFERENCE/name).read_bytes()).hexdigest(),provenance[name]['sha256'])
        for entry in provenance.values():
            original=Path(entry['source'])
            if original.exists():
                self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),entry['sha256'])


if __name__=='__main__':unittest.main()
