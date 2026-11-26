"""
Graph-based Grouped Scheduling Engine for VIBRANCE 2026.

Solves the constrained scheduling problem:
1. Dependency Ordering: If activity A -> activity B, A appears before B.
2. Department Grouping: All activities belonging to the same department
   appear together in exactly one uninterrupted contiguous block.
"""

from collections import defaultdict
import heapq
from typing import Any, Dict, List, Optional, Set, Tuple


def _find_cycle(nodes: List[int], adj: Dict[int, Set[int]]) -> List[int]:
    """Find and return a directed cycle among `nodes` using DFS."""
    state: Dict[int, int] = {}  # 0=unvisited, 1=visiting, 2=visited
    parent: Dict[int, Optional[int]] = {}

    for start in nodes:
        if state.get(start, 0) != 0:
            continue
        stack: List[Tuple[int, bool]] = [(start, False)]
        while stack:
            node, exiting = stack.pop()
            if exiting:
                state[node] = 2
                continue
            cur_state = state.get(node, 0)
            if cur_state == 2:
                continue
            if cur_state == 1:
                continue
            state[node] = 1
            stack.append((node, True))
            for nxt in sorted(adj.get(node, set())):
                nxt_state = state.get(nxt, 0)
                if nxt_state == 1:
                    # Reconstruct cycle from nxt -> ... -> node -> nxt
                    cycle = [nxt, node]
                    curr = node
                    while curr != nxt and curr in parent and parent[curr] is not None:
                        curr = parent[curr]  # type: ignore[assignment]
                        cycle.append(curr)
                    cycle.reverse()
                    return cycle
                if nxt_state == 0:
                    parent[nxt] = node
                    stack.append((nxt, False))
    return []


def generate_grouped_schedule(
    departments: List[Dict[str, Any]],
    activities: List[Dict[str, Any]],
    dependencies: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Execute the 8-step grouped topological scheduling algorithm.

    Returns a dictionary containing:
      - status: "VALID" or "IMPOSSIBLE"
      - department_order: ordered list of department blocks (when VALID)
      - activity_order: flat ordered list of activities (when VALID)
      - explanations: real cross-department ordering explanations (when VALID)
      - summary: metrics summary
      - conflict_details: diagnostic cycle/conflict details (when IMPOSSIBLE)
    """
    dept_map: Dict[int, Dict[str, Any]] = {
        int(d["department_id"]): dict(d) for d in departments
    }
    act_map: Dict[int, Dict[str, Any]] = {
        int(a["activity_id"]): dict(a) for a in activities
    }

    # Validate activity -> department ownership
    for act_id, act in act_map.items():
        if int(act["department_id"]) not in dept_map:
            return {
                "status": "IMPOSSIBLE",
                "department_order": [],
                "activity_order": [],
                "explanations": [],
                "conflict_details": {
                    "reason": "Invalid department assignment",
                    "message": (
                        f"Activity '{act['activity_name']}' references an unknown department."
                    ),
                    "cycle_steps": [],
                },
                "summary": {
                    "total_departments": len(dept_map),
                    "total_activities": len(act_map),
                    "total_dependencies": len(dependencies),
                },
            }

    # Step 1: Build the activity graph
    act_adj: Dict[int, Set[int]] = defaultdict(set)
    act_in_degree: Dict[int, int] = {act_id: 0 for act_id in act_map}
    act_prereqs: Dict[int, List[int]] = defaultdict(list)
    act_dependents: Dict[int, List[int]] = defaultdict(list)
    seen_edges: Set[Tuple[int, int]] = set()

    for dep in dependencies:
        u = int(dep["prerequisite_activity_id"])
        v = int(dep["dependent_activity_id"])

        if u not in act_map or v not in act_map:
            return {
                "status": "IMPOSSIBLE",
                "department_order": [],
                "activity_order": [],
                "explanations": [],
                "conflict_details": {
                    "reason": "Invalid dependency reference",
                    "message": "A dependency references an activity that no longer exists.",
                    "cycle_steps": [],
                },
                "summary": {
                    "total_departments": len(dept_map),
                    "total_activities": len(act_map),
                    "total_dependencies": len(dependencies),
                },
            }

        if u == v:
            u_name = act_map[u]["activity_name"]
            d_name = dept_map[int(act_map[u]["department_id"])]["department_name"]
            return {
                "status": "IMPOSSIBLE",
                "department_order": [],
                "activity_order": [],
                "explanations": [],
                "conflict_details": {
                    "reason": "Self-dependency detected",
                    "message": (
                        f"Activity '{u_name}' ({d_name}) cannot depend on itself."
                    ),
                    "cycle_steps": [
                        {
                            "from_activity": u_name,
                            "from_department": d_name,
                            "to_activity": u_name,
                            "to_department": d_name,
                        }
                    ],
                },
                "summary": {
                    "total_departments": len(dept_map),
                    "total_activities": len(act_map),
                    "total_dependencies": len(dependencies),
                },
            }

        if (u, v) not in seen_edges:
            seen_edges.add((u, v))
            act_adj[u].add(v)
            act_in_degree[v] += 1
            act_prereqs[v].append(u)
            act_dependents[u].append(v)

    # Check global activity graph for cycles using Kahn's algorithm
    act_deg_copy = dict(act_in_degree)
    act_heap = [aid for aid, deg in act_deg_copy.items() if deg == 0]
    heapq.heapify(act_heap)
    visited_acts = 0
    while act_heap:
        curr = heapq.heappop(act_heap)
        visited_acts += 1
        for nxt in act_adj[curr]:
            act_deg_copy[nxt] -= 1
            if act_deg_copy[nxt] == 0:
                heapq.heappush(act_heap, nxt)

    if visited_acts != len(act_map):
        remaining = [aid for aid, deg in act_deg_copy.items() if deg > 0]
        cycle_ids = _find_cycle(remaining, act_adj)
        cycle_steps = []
        for idx in range(len(cycle_ids) - 1):
            a_u = act_map[cycle_ids[idx]]
            a_v = act_map[cycle_ids[idx + 1]]
            cycle_steps.append(
                {
                    "from_activity": a_u["activity_name"],
                    "from_department": dept_map[int(a_u["department_id"])][
                        "department_name"
                    ],
                    "to_activity": a_v["activity_name"],
                    "to_department": dept_map[int(a_v["department_id"])][
                        "department_name"
                    ],
                }
            )
        return {
            "status": "IMPOSSIBLE",
            "department_order": [],
            "activity_order": [],
            "explanations": [],
            "conflict_details": {
                "reason": "Circular task dependency detected",
                "message": (
                    "No valid festival schedule exists under the current dependency and department constraints. "
                    "A circular dependency cycle exists among the festival tasks."
                ),
                "cycle_steps": cycle_steps,
            },
            "summary": {
                "total_departments": len(dept_map),
                "total_activities": len(act_map),
                "total_dependencies": len(seen_edges),
            },
        }

    # Step 2: Group activities by department
    dept_activities: Dict[int, List[int]] = {did: [] for did in dept_map}
    for act_id in sorted(act_map.keys()):
        did = int(act_map[act_id]["department_id"])
        dept_activities[did].append(act_id)

    # Step 3: Build department-level dependency graph from cross-department edges
    dept_adj: Dict[int, Set[int]] = defaultdict(set)
    dept_in_degree: Dict[int, int] = {did: 0 for did in dept_map}
    cross_dept_reasons: Dict[Tuple[int, int], List[Tuple[int, int]]] = defaultdict(list)

    for u, v in sorted(seen_edges):
        du = int(act_map[u]["department_id"])
        dv = int(act_map[v]["department_id"])
        if du != dv:
            cross_dept_reasons[(du, dv)].append((u, v))
            if dv not in dept_adj[du]:
                dept_adj[du].add(dv)
                dept_in_degree[dv] += 1

    # Step 4 & Step 5: Kahn's topological sort on departments
    dept_deg_copy = dict(dept_in_degree)
    dept_heap = [did for did, deg in dept_deg_copy.items() if deg == 0]
    heapq.heapify(dept_heap)

    dept_order_ids: List[int] = []
    while dept_heap:
        curr_dept = heapq.heappop(dept_heap)
        dept_order_ids.append(curr_dept)
        for nxt_dept in sorted(dept_adj[curr_dept]):
            dept_deg_copy[nxt_dept] -= 1
            if dept_deg_copy[nxt_dept] == 0:
                heapq.heappush(dept_heap, nxt_dept)

    if len(dept_order_ids) != len(dept_map):
        remaining_depts = [did for did, deg in dept_deg_copy.items() if deg > 0]
        dept_cycle = _find_cycle(remaining_depts, dept_adj)
        cycle_steps = []
        for idx in range(len(dept_cycle) - 1):
            du = dept_cycle[idx]
            dv = dept_cycle[idx + 1]
            reasons = cross_dept_reasons.get((du, dv), [])
            if reasons:
                u, v = reasons[0]
                cycle_steps.append(
                    {
                        "from_activity": act_map[u]["activity_name"],
                        "from_department": dept_map[du]["department_name"],
                        "to_activity": act_map[v]["activity_name"],
                        "to_department": dept_map[dv]["department_name"],
                    }
                )
        dept_names = " -> ".join(
            dept_map[d]["department_name"] for d in dept_cycle
        )
        return {
            "status": "IMPOSSIBLE",
            "department_order": [],
            "activity_order": [],
            "explanations": [],
            "conflict_details": {
                "reason": "Group-level department cycle",
                "message": (
                    "No valid festival schedule exists under the current dependency and department constraints. "
                    f"Departments depend on each other in a cycle ({dept_names}), so their tasks cannot stay in uninterrupted blocks."
                ),
                "cycle_steps": cycle_steps,
            },
            "summary": {
                "total_departments": len(dept_map),
                "total_activities": len(act_map),
                "total_dependencies": len(seen_edges),
            },
        }

    # Step 6: Topological sort of activities inside each department
    internal_order_by_dept: Dict[int, List[int]] = {}
    for did in dept_order_ids:
        local_acts = dept_activities[did]
        local_set = set(local_acts)
        local_adj: Dict[int, List[int]] = defaultdict(list)
        local_in_deg: Dict[int, int] = {aid: 0 for aid in local_acts}

        for u in local_acts:
            for v in sorted(act_adj[u]):
                if v in local_set:
                    local_adj[u].append(v)
                    local_in_deg[v] += 1

        local_heap = [aid for aid, deg in local_in_deg.items() if deg == 0]
        heapq.heapify(local_heap)
        sorted_local: List[int] = []
        while local_heap:
            curr = heapq.heappop(local_heap)
            sorted_local.append(curr)
            for nxt in local_adj[curr]:
                local_in_deg[nxt] -= 1
                if local_in_deg[nxt] == 0:
                    heapq.heappush(local_heap, nxt)

        if len(sorted_local) != len(local_acts):
            return {
                "status": "IMPOSSIBLE",
                "department_order": [],
                "activity_order": [],
                "explanations": [],
                "conflict_details": {
                    "reason": "Internal department cycle",
                    "message": (
                        f"Activities inside '{dept_map[did]['department_name']}' contain a dependency cycle."
                    ),
                    "cycle_steps": [],
                },
                "summary": {
                    "total_departments": len(dept_map),
                    "total_activities": len(act_map),
                    "total_dependencies": len(seen_edges),
                },
            }
        internal_order_by_dept[did] = sorted_local

    # Step 7: Combine the schedule
    combined_activity_ids: List[int] = []
    for did in dept_order_ids:
        combined_activity_ids.extend(internal_order_by_dept[did])

    # Step 8: Strict Final Verification
    if len(combined_activity_ids) != len(act_map):
        return _impossible_verification_failure("Activity count mismatch.", dept_map, act_map, seen_edges)

    if set(combined_activity_ids) != set(act_map.keys()):
        return _impossible_verification_failure("Activity set mismatch (missing or duplicate activity).", dept_map, act_map, seen_edges)

    # Verify department contiguity
    seen_depts: Set[int] = set()
    current_dept: Optional[int] = None
    for aid in combined_activity_ids:
        did = int(act_map[aid]["department_id"])
        if did != current_dept:
            if did in seen_depts:
                return _impossible_verification_failure(
                    "Department block split detected.", dept_map, act_map, seen_edges
                )
            seen_depts.add(did)
            current_dept = did

    # Verify every dependency constraint
    pos_map = {aid: idx for idx, aid in enumerate(combined_activity_ids)}
    for u, v in seen_edges:
        if pos_map[u] >= pos_map[v]:
            return _impossible_verification_failure(
                "Prerequisite ordering constraint violated.", dept_map, act_map, seen_edges
            )

    # Build rich, factual payload for the frontend and history storage
    department_blocks: List[Dict[str, Any]] = []
    flat_activity_order: List[Dict[str, Any]] = []

    global_pos = 1
    for dept_idx, did in enumerate(dept_order_ids, start=1):
        d = dept_map[did]
        dept_acts_payload: List[Dict[str, Any]] = []
        for aid in internal_order_by_dept[did]:
            act = act_map[aid]
            prereqs_payload = []
            for p_id in sorted(act_prereqs.get(aid, [])):
                p_act = act_map[p_id]
                p_dept = dept_map[int(p_act["department_id"])]
                prereqs_payload.append(
                    {
                        "activity_id": p_id,
                        "activity_name": p_act["activity_name"],
                        "department_id": p_dept["department_id"],
                        "department_name": p_dept["department_name"],
                        "department_color": p_dept["color"],
                        "is_cross_department": int(p_act["department_id"]) != did,
                    }
                )

            dependents_payload = []
            for dep_id in sorted(act_dependents.get(aid, [])):
                dep_act = act_map[dep_id]
                dep_dept = dept_map[int(dep_act["department_id"])]
                dependents_payload.append(
                    {
                        "activity_id": dep_id,
                        "activity_name": dep_act["activity_name"],
                        "department_id": dep_dept["department_id"],
                        "department_name": dep_dept["department_name"],
                        "department_color": dep_dept["color"],
                        "is_cross_department": int(dep_act["department_id"]) != did,
                    }
                )

            act_entry = {
                "global_position": global_pos,
                "activity_id": aid,
                "activity_name": act["activity_name"],
                "description": act.get("description") or "",
                "department_id": did,
                "department_name": d["department_name"],
                "department_color": d["color"],
                "prerequisites": prereqs_payload,
                "dependents": dependents_payload,
            }
            dept_acts_payload.append(act_entry)
            flat_activity_order.append(
                {
                    "global_position": global_pos,
                    "activity_id": aid,
                    "activity_name": act["activity_name"],
                    "department_id": did,
                    "department_name": d["department_name"],
                }
            )
            global_pos += 1

        department_blocks.append(
            {
                "position": dept_idx,
                "department_id": did,
                "department_name": d["department_name"],
                "description": d.get("description") or "",
                "color": d.get("color") or "violet",
                "icon": d.get("icon") or "stage",
                "activity_count": len(dept_acts_payload),
                "activities": dept_acts_payload,
            }
        )

    # Derive truthful "WHY THIS ORDER?" explanations strictly from real cross-department edges
    explanations: List[Dict[str, Any]] = []
    dept_pos = {did: idx for idx, did in enumerate(dept_order_ids)}
    ordered_cross_pairs = sorted(
        cross_dept_reasons.keys(),
        key=lambda pair: (dept_pos[pair[1]], dept_pos[pair[0]]),
    )
    for du, dv in ordered_cross_pairs:
        from_dept = dept_map[du]
        to_dept = dept_map[dv]
        links = [
            {
                "prerequisite_activity": act_map[u]["activity_name"],
                "dependent_activity": act_map[v]["activity_name"],
            }
            for u, v in cross_dept_reasons[(du, dv)]
        ]
        if len(links) == 1:
            reason_text = (
                f"{to_dept['department_name']} is scheduled after {from_dept['department_name']} "
                f"because '{links[0]['dependent_activity']}' requires "
                f"'{links[0]['prerequisite_activity']}' to be completed first."
            )
        else:
            pairs_text = "; ".join(
                f"'{lnk['prerequisite_activity']}' before '{lnk['dependent_activity']}'"
                for lnk in links
            )
            reason_text = (
                f"{to_dept['department_name']} is scheduled after {from_dept['department_name']} "
                f"because multiple activities depend on it ({pairs_text})."
            )
        explanations.append(
            {
                "from_department": from_dept["department_name"],
                "from_color": from_dept.get("color") or "violet",
                "from_position": dept_pos[du] + 1,
                "to_department": to_dept["department_name"],
                "to_color": to_dept.get("color") or "violet",
                "to_position": dept_pos[dv] + 1,
                "links": links,
                "explanation": reason_text,
            }
        )

    return {
        "status": "VALID",
        "department_order": department_blocks,
        "activity_order": flat_activity_order,
        "explanations": explanations,
        "conflict_details": None,
        "summary": {
            "total_departments": len(department_blocks),
            "total_activities": len(flat_activity_order),
            "total_dependencies": len(seen_edges),
            "cross_department_dependencies": sum(
                len(v) for v in cross_dept_reasons.values()
            ),
        },
    }


def _impossible_verification_failure(
    detail: str,
    dept_map: Dict[int, Dict[str, Any]],
    act_map: Dict[int, Dict[str, Any]],
    seen_edges: Set[Tuple[int, int]],
) -> Dict[str, Any]:
    return {
        "status": "IMPOSSIBLE",
        "department_order": [],
        "activity_order": [],
        "explanations": [],
        "conflict_details": {
            "reason": "Verification invariant failed",
            "message": detail,
            "cycle_steps": [],
        },
        "summary": {
            "total_departments": len(dept_map),
            "total_activities": len(act_map),
            "total_dependencies": len(seen_edges),
        },
    }
