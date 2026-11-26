"""
Comprehensive verification test suite for the VIBRANCE 2026 grouped scheduler.
Covers task cycles, group-level conflicts, edge cases, and Flask preset endpoints.
"""

import os
import tempfile
import unittest

import app as flask_app
from database import (
    get_connection,
    init_db,
    load_impossible_example_preset,
    load_sample_festival_preset,
)
from scheduler import generate_grouped_schedule


def _make_depts(*names):
    return [
        {
            "department_id": idx,
            "department_name": name,
            "description": "",
            "color": "violet",
            "icon": "stage",
        }
        for idx, name in enumerate(names, start=1)
    ]


def _make_acts(items):
    return [
        {
            "activity_id": aid,
            "activity_name": name,
            "department_id": did,
            "description": "",
        }
        for aid, name, did in items
    ]


def _make_deps(pairs):
    return [
        {
            "dependency_id": idx,
            "prerequisite_activity_id": u,
            "dependent_activity_id": v,
        }
        for idx, (u, v) in enumerate(pairs, start=1)
    ]


def _assert_valid_grouped(testcase, result, expected_act_ids, deps):
    testcase.assertEqual(result["status"], "VALID")
    act_order = [a["activity_id"] for a in result["activity_order"]]
    testcase.assertEqual(len(act_order), len(expected_act_ids))
    testcase.assertEqual(set(act_order), set(expected_act_ids))

    act_to_dept = {
        a["activity_id"]: a["department_id"] for a in result["activity_order"]
    }
    seen_depts = set()
    curr = None
    for aid in act_order:
        d = act_to_dept[aid]
        if d != curr:
            testcase.assertNotIn(d, seen_depts, "Department was split across blocks!")
            seen_depts.add(d)
            curr = d

    pos = {aid: i for i, aid in enumerate(act_order)}
    for u, v in deps:
        testcase.assertLess(pos[u], pos[v], f"Dependency {u}->{v} violated!")


class SchedulerVerificationTests(unittest.TestCase):
    def test_01_valid_multiple_departments(self):
        depts = _make_depts("Stage", "Sound", "Cultural")
        acts = _make_acts([(1, "Frame", 1), (2, "Decor", 1), (3, "Audio", 2), (4, "Dance", 3)])
        deps = [(1, 2), (2, 3), (3, 4)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        _assert_valid_grouped(self, res, [1, 2, 3, 4], deps)
        self.assertEqual(
            [d["department_name"] for d in res["department_order"]],
            ["Stage", "Sound", "Cultural"],
        )

    def test_02_department_with_single_activity(self):
        depts = _make_depts("SoloDept", "MainDept")
        acts = _make_acts([(1, "Only Task", 1), (2, "Task A", 2), (3, "Task B", 2)])
        deps = [(1, 2), (2, 3)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        _assert_valid_grouped(self, res, [1, 2, 3], deps)

    def test_03_activities_with_no_dependencies(self):
        depts = _make_depts("Alpha", "Beta")
        acts = _make_acts([(1, "A1", 1), (2, "A2", 1), (3, "B1", 2), (4, "B2", 2)])
        res = generate_grouped_schedule(depts, acts, [])
        _assert_valid_grouped(self, res, [1, 2, 3, 4], [])

    def test_04_internal_dependencies_within_department(self):
        depts = _make_depts("Stage")
        acts = _make_acts([(1, "Step 3", 1), (2, "Step 1", 1), (3, "Step 2", 1)])
        deps = [(2, 3), (3, 1)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        _assert_valid_grouped(self, res, [1, 2, 3], deps)
        self.assertEqual([a["activity_id"] for a in res["activity_order"]], [2, 3, 1])

    def test_05_cross_department_dependency(self):
        depts = _make_depts("Cultural", "Stage")
        acts = _make_acts([(1, "Rehearsal", 1), (2, "Build Stage", 2)])
        deps = [(2, 1)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        _assert_valid_grouped(self, res, [1, 2], deps)
        self.assertEqual(
            [d["department_name"] for d in res["department_order"]],
            ["Stage", "Cultural"],
        )

    def test_06_multiple_cross_department_dependencies(self):
        depts = _make_depts("Marketing", "Tech", "Sound", "Security")
        acts = _make_acts([
            (1, "Poster", 1),
            (2, "Portal", 2),
            (3, "QR Pass", 2),
            (4, "Live LED", 2),
            (5, "Sound Check", 3),
            (6, "Gate", 4),
        ])
        deps = [(1, 2), (2, 3), (4, 5), (3, 6)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        _assert_valid_grouped(self, res, [1, 2, 3, 4, 5, 6], deps)

    def test_07_task_cycle_within_department(self):
        depts = _make_depts("Stage")
        acts = _make_acts([(1, "A", 1), (2, "B", 1), (3, "C", 1)])
        deps = [(1, 2), (2, 3), (3, 1)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        self.assertEqual(res["status"], "IMPOSSIBLE")
        self.assertIn("task", res["conflict_details"]["message"].lower())

    def test_08_task_self_dependency_cycle(self):
        depts = _make_depts("Stage")
        acts = _make_acts([(1, "Self Task", 1)])
        deps = [(1, 1)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        self.assertEqual(res["status"], "IMPOSSIBLE")

    def test_09_cycle_between_three_departments(self):
        depts = _make_depts("Stage", "Sound", "Cultural")
        acts = _make_acts([(1, "S1", 1), (2, "So1", 2), (3, "C1", 3)])
        deps = [(1, 2), (2, 3), (3, 1)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        self.assertEqual(res["status"], "IMPOSSIBLE")

    def test_10_group_level_conflict_without_task_cycle(self):
        # Task graph is strictly acyclic (1->3 and 4->2), yet Dept 1 <-> Dept 2 forms a group cycle
        depts = _make_depts("Stage Management", "Sound & Lighting")
        acts = _make_acts([
            (1, "Stage A", 1),
            (2, "Stage B", 1),
            (3, "Sound A", 2),
            (4, "Sound B", 2),
        ])
        deps = [(1, 3), (4, 2)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        self.assertEqual(res["status"], "IMPOSSIBLE")
        self.assertIn("uninterrupted blocks", res["conflict_details"]["message"].lower())
        self.assertGreater(len(res["conflict_details"]["cycle_steps"]), 0)

    def test_11_three_department_group_conflict_without_task_cycle(self):
        # No task cycle: 1->3, 4->5, 6->2; yet Dept1->Dept2->Dept3->Dept1
        depts = _make_depts("Stage", "Sound", "Cultural")
        acts = _make_acts([
            (1, "S1", 1), (2, "S2", 1),
            (3, "So1", 2), (4, "So2", 2),
            (5, "C1", 3), (6, "C2", 3),
        ])
        deps = [(1, 3), (4, 5), (6, 2)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        self.assertEqual(res["status"], "IMPOSSIBLE")
        self.assertIn("cycle", res["conflict_details"]["message"].lower())

    def test_12_valid_with_multiple_orderings(self):
        depts = _make_depts("D1", "D2", "D3", "D4")
        acts = _make_acts([(1, "A1", 1), (2, "A2", 2), (3, "A3", 3), (4, "A4", 4)])
        deps = [(1, 4), (2, 4)]
        res = generate_grouped_schedule(depts, acts, _make_deps(deps))
        _assert_valid_grouped(self, res, [1, 2, 3, 4], deps)

    def test_13_initial_seeded_festival_and_impossible_preset(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            init_db(tmp_path)
            conn = get_connection(tmp_path)
            depts = [dict(r) for r in conn.execute("SELECT * FROM Departments").fetchall()]
            acts = [dict(r) for r in conn.execute("SELECT * FROM Activities").fetchall()]
            deps = [dict(r) for r in conn.execute("SELECT * FROM Dependencies").fetchall()]
            conn.close()

            res_valid = generate_grouped_schedule(depts, acts, deps)
            _assert_valid_grouped(
                self,
                res_valid,
                [a["activity_id"] for a in acts],
                [(d["prerequisite_activity_id"], d["dependent_activity_id"]) for d in deps],
            )

            load_impossible_example_preset(tmp_path)
            conn = get_connection(tmp_path)
            depts2 = [dict(r) for r in conn.execute("SELECT * FROM Departments").fetchall()]
            acts2 = [dict(r) for r in conn.execute("SELECT * FROM Activities").fetchall()]
            deps2 = [dict(r) for r in conn.execute("SELECT * FROM Dependencies").fetchall()]
            conn.close()

            res_imp = generate_grouped_schedule(depts2, acts2, deps2)
            self.assertEqual(res_imp["status"], "IMPOSSIBLE")
            self.assertIn("uninterrupted blocks", res_imp["conflict_details"]["message"].lower())

            load_sample_festival_preset(tmp_path)
            conn = get_connection(tmp_path)
            deps3 = [dict(r) for r in conn.execute("SELECT * FROM Dependencies").fetchall()]
            conn.close()
            self.assertEqual(len(deps3), 29)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_14_flask_preset_endpoints(self):
        client = flask_app.app.test_client()
        imp_res = client.post("/api/presets/impossible")
        self.assertEqual(imp_res.status_code, 200)
        imp_data = imp_res.get_json()
        self.assertEqual(imp_data["status"], "IMPOSSIBLE")
        self.assertIn("uninterrupted blocks", imp_data["conflict_details"]["message"].lower())

        sample_res = client.post("/api/presets/sample")
        self.assertEqual(sample_res.status_code, 200)
        sample_data = sample_res.get_json()
        self.assertEqual(sample_data["status"], "VALID")
        self.assertEqual(len(sample_data["department_order"]), 7)
        self.assertEqual(len(sample_data["activity_order"]), 28)


if __name__ == "__main__":
    unittest.main(verbosity=2)
