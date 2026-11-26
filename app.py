import json
import os
import sqlite3
from flask import Flask, jsonify, render_template, request

from database import (
    current_timestamp,
    get_connection,
    init_db,
    load_impossible_example_preset,
    load_sample_festival_preset,
)
from scheduler import generate_grouped_schedule

app = Flask(__name__)

# Initialize and seed SQLite database automatically on startup
init_db()


def _row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row)


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index_page():
    return render_template("index.html", active_page="overview")


@app.route("/departments")
def departments_page():
    return render_template("departments.html", active_page="departments")


@app.route("/activities")
def activities_page():
    return render_template("activities.html", active_page="activities")


@app.route("/dependencies")
def dependencies_page():
    return render_template("dependencies.html", active_page="dependencies")


@app.route("/schedule")
def schedule_page():
    return render_template("schedule.html", active_page="schedule")


@app.route("/history")
def history_page():
    return render_template("history.html", active_page="history")


# ---------------------------------------------------------------------------
# Dashboard & Settings API
# ---------------------------------------------------------------------------

@app.route("/api/dashboard", methods=["GET"])
def api_dashboard():
    conn = get_connection()
    try:
        departments = [
            _row_to_dict(r)
            for r in conn.execute(
                "SELECT department_id, department_name, description, color, icon FROM Departments ORDER BY department_id"
            ).fetchall()
        ]
        activities = [
            _row_to_dict(r)
            for r in conn.execute(
                """
                SELECT a.activity_id, a.activity_name, a.department_id, a.description, d.department_name, d.color
                FROM Activities a
                JOIN Departments d ON a.department_id = d.department_id
                ORDER BY a.activity_id
                """
            ).fetchall()
        ]
        dep_count = conn.execute("SELECT COUNT(*) FROM Dependencies").fetchone()[0]
        latest_schedule = conn.execute(
            """
            SELECT schedule_id, schedule_status, department_order, activity_order, generated_at
            FROM ScheduleHistory
            ORDER BY schedule_id DESC
            LIMIT 1
            """
        ).fetchone()

        date_row = conn.execute(
            "SELECT setting_value FROM FestivalSettings WHERE setting_key = ?",
            ("festival_date",),
        ).fetchone()
        festival_date = date_row["setting_value"] if date_row else "2026-12-18T17:00:00"

        # Group activities preview per department
        acts_by_dept = {}
        for act in activities:
            acts_by_dept.setdefault(act["department_id"], []).append(act)

        dept_cards = []
        for d in departments:
            d_acts = acts_by_dept.get(d["department_id"], [])
            dept_cards.append(
                {
                    **d,
                    "activity_count": len(d_acts),
                    "activities_preview": [a["activity_name"] for a in d_acts],
                }
            )

        return jsonify(
            {
                "stats": {
                    "total_departments": len(departments),
                    "total_activities": len(activities),
                    "total_dependencies": dep_count,
                    "schedule_status": latest_schedule["schedule_status"]
                    if latest_schedule
                    else "Not Generated",
                    "last_generated_at": latest_schedule["generated_at"]
                    if latest_schedule
                    else None,
                },
                "festival_date": festival_date,
                "departments": dept_cards,
            }
        )
    finally:
        conn.close()


@app.route("/api/festival-date", methods=["PUT"])
def api_update_festival_date():
    data = request.get_json(silent=True) or {}
    festival_date = (data.get("festival_date") or "").strip()
    if not festival_date:
        return jsonify({"error": "Festival date is required."}), 400

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO FestivalSettings (setting_key, setting_value)
            VALUES (?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
            """,
            ("festival_date", festival_date),
        )
        conn.commit()
        return jsonify({"festival_date": festival_date})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Departments CRUD API
# ---------------------------------------------------------------------------

@app.route("/api/departments", methods=["GET"])
def api_get_departments():
    conn = get_connection()
    try:
        departments = [
            _row_to_dict(r)
            for r in conn.execute(
                "SELECT department_id, department_name, description, color, icon FROM Departments ORDER BY department_id"
            ).fetchall()
        ]
        activities = [
            _row_to_dict(r)
            for r in conn.execute(
                "SELECT activity_id, activity_name, department_id, description FROM Activities ORDER BY activity_id"
            ).fetchall()
        ]
        acts_by_dept = {}
        for act in activities:
            acts_by_dept.setdefault(act["department_id"], []).append(act)

        result = []
        for dept in departments:
            d_acts = acts_by_dept.get(dept["department_id"], [])
            result.append(
                {
                    **dept,
                    "activity_count": len(d_acts),
                    "activities": d_acts,
                }
            )
        return jsonify({"departments": result})
    finally:
        conn.close()


@app.route("/api/departments", methods=["POST"])
def api_create_department():
    data = request.get_json(silent=True) or {}
    name = (data.get("department_name") or "").strip()
    description = (data.get("description") or "").strip()
    color = (data.get("color") or "violet").strip().lower()
    icon = (data.get("icon") or "stage").strip().lower()

    if not name:
        return jsonify({"error": "Department name is required."}), 400
    if len(name) > 80:
        return jsonify({"error": "Department name must be 80 characters or fewer."}), 400

    conn = get_connection()
    try:
        count = conn.execute("SELECT COUNT(*) FROM Departments").fetchone()[0]
        if count >= 15:
            return jsonify({"error": "Maximum limit of 15 departments reached."}), 400

        cursor = conn.execute(
            """
            INSERT INTO Departments (department_name, description, color, icon)
            VALUES (?, ?, ?, ?)
            """,
            (name, description, color, icon),
        )
        conn.commit()
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT department_id, department_name, description, color, icon FROM Departments WHERE department_id = ?",
            (new_id,),
        ).fetchone()
        return jsonify({"department": _row_to_dict(row)}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": f"Department '{name}' already exists."}), 409
    finally:
        conn.close()


@app.route("/api/departments/<int:department_id>", methods=["PUT"])
def api_update_department(department_id: int):
    data = request.get_json(silent=True) or {}
    name = (data.get("department_name") or "").strip()
    description = data.get("description")
    color = data.get("color")
    icon = data.get("icon")

    if not name:
        return jsonify({"error": "Department name is required."}), 400

    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT * FROM Departments WHERE department_id = ?",
            (department_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Department not found."}), 404

        new_desc = existing["description"] if description is None else str(description).strip()
        new_color = existing["color"] if color is None else str(color).strip().lower()
        new_icon = existing["icon"] if icon is None else str(icon).strip().lower()

        conn.execute(
            """
            UPDATE Departments
            SET department_name = ?, description = ?, color = ?, icon = ?
            WHERE department_id = ?
            """,
            (name, new_desc, new_color, new_icon, department_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT department_id, department_name, description, color, icon FROM Departments WHERE department_id = ?",
            (department_id,),
        ).fetchone()
        return jsonify({"department": _row_to_dict(updated)})
    except sqlite3.IntegrityError:
        return jsonify({"error": f"Department '{name}' already exists."}), 409
    finally:
        conn.close()


@app.route("/api/departments/<int:department_id>", methods=["DELETE"])
def api_delete_department(department_id: int):
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT department_id, department_name FROM Departments WHERE department_id = ?",
            (department_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Department not found."}), 404

        act_count = conn.execute(
            "SELECT COUNT(*) FROM Activities WHERE department_id = ?",
            (department_id,),
        ).fetchone()[0]
        if act_count > 0:
            return jsonify(
                {
                    "error": (
                        f"Cannot delete '{existing['department_name']}' because it still has "
                        f"{act_count} assigned {'activity' if act_count == 1 else 'activities'}. "
                        "Reassign or remove its activities first."
                    )
                }
            ), 400

        conn.execute(
            "DELETE FROM Departments WHERE department_id = ?",
            (department_id,),
        )
        conn.commit()
        return jsonify({"deleted_id": department_id})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Activities CRUD API
# ---------------------------------------------------------------------------

@app.route("/api/activities", methods=["GET"])
def api_get_activities():
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                a.activity_id,
                a.activity_name,
                a.department_id,
                a.description,
                d.department_name,
                d.color AS department_color,
                d.icon AS department_icon
            FROM Activities a
            JOIN Departments d ON a.department_id = d.department_id
            ORDER BY d.department_id, a.activity_id
            """
        ).fetchall()

        deps = conn.execute(
            "SELECT prerequisite_activity_id, dependent_activity_id FROM Dependencies"
        ).fetchall()
        prereq_counts = {}
        dep_counts = {}
        for row in deps:
            u = row["prerequisite_activity_id"]
            v = row["dependent_activity_id"]
            dep_counts[u] = dep_counts.get(u, 0) + 1
            prereq_counts[v] = prereq_counts.get(v, 0) + 1

        activities = []
        for r in rows:
            item = _row_to_dict(r)
            item["prerequisite_count"] = prereq_counts.get(item["activity_id"], 0)
            item["dependent_count"] = dep_counts.get(item["activity_id"], 0)
            activities.append(item)

        return jsonify({"activities": activities})
    finally:
        conn.close()


@app.route("/api/activities", methods=["POST"])
def api_create_activity():
    data = request.get_json(silent=True) or {}
    name = (data.get("activity_name") or "").strip()
    dept_id = data.get("department_id")
    description = (data.get("description") or "").strip()

    if not name:
        return jsonify({"error": "Activity name is required."}), 400
    if dept_id is None:
        return jsonify({"error": "Department assignment is required."}), 400

    try:
        dept_id = int(dept_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid department ID."}), 400

    conn = get_connection()
    try:
        count = conn.execute("SELECT COUNT(*) FROM Activities").fetchone()[0]
        if count >= 300:
            return jsonify({"error": "Maximum limit of 300 activities reached."}), 400

        dept = conn.execute(
            "SELECT department_id FROM Departments WHERE department_id = ?",
            (dept_id,),
        ).fetchone()
        if not dept:
            return jsonify({"error": "Selected department does not exist."}), 400

        cursor = conn.execute(
            """
            INSERT INTO Activities (activity_name, department_id, description)
            VALUES (?, ?, ?)
            """,
            (name, dept_id, description),
        )
        conn.commit()
        new_id = cursor.lastrowid
        row = conn.execute(
            """
            SELECT a.activity_id, a.activity_name, a.department_id, a.description,
                   d.department_name, d.color AS department_color
            FROM Activities a
            JOIN Departments d ON a.department_id = d.department_id
            WHERE a.activity_id = ?
            """,
            (new_id,),
        ).fetchone()
        return jsonify({"activity": _row_to_dict(row)}), 201
    finally:
        conn.close()


@app.route("/api/activities/<int:activity_id>", methods=["PUT"])
def api_update_activity(activity_id: int):
    data = request.get_json(silent=True) or {}
    name = (data.get("activity_name") or "").strip()
    dept_id = data.get("department_id")
    description = data.get("description")

    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT * FROM Activities WHERE activity_id = ?",
            (activity_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Activity not found."}), 404

        new_name = name if name else existing["activity_name"]
        if not new_name:
            return jsonify({"error": "Activity name cannot be empty."}), 400

        if dept_id is not None:
            try:
                new_dept_id = int(dept_id)
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid department ID."}), 400
            dept = conn.execute(
                "SELECT department_id FROM Departments WHERE department_id = ?",
                (new_dept_id,),
            ).fetchone()
            if not dept:
                return jsonify({"error": "Target department does not exist."}), 400
        else:
            new_dept_id = existing["department_id"]

        new_desc = (
            existing["description"]
            if description is None
            else str(description).strip()
        )

        conn.execute(
            """
            UPDATE Activities
            SET activity_name = ?, department_id = ?, description = ?
            WHERE activity_id = ?
            """,
            (new_name, new_dept_id, new_desc, activity_id),
        )
        conn.commit()
        updated = conn.execute(
            """
            SELECT a.activity_id, a.activity_name, a.department_id, a.description,
                   d.department_name, d.color AS department_color
            FROM Activities a
            JOIN Departments d ON a.department_id = d.department_id
            WHERE a.activity_id = ?
            """,
            (activity_id,),
        ).fetchone()
        return jsonify({"activity": _row_to_dict(updated)})
    finally:
        conn.close()


@app.route("/api/activities/<int:activity_id>", methods=["DELETE"])
def api_delete_activity(activity_id: int):
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT activity_id FROM Activities WHERE activity_id = ?",
            (activity_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Activity not found."}), 404

        conn.execute(
            "DELETE FROM Activities WHERE activity_id = ?",
            (activity_id,),
        )
        conn.commit()
        return jsonify({"deleted_id": activity_id})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dependencies CRUD API
# ---------------------------------------------------------------------------

@app.route("/api/dependencies", methods=["GET"])
def api_get_dependencies():
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                dep.dependency_id,
                dep.prerequisite_activity_id,
                dep.dependent_activity_id,
                a1.activity_name AS prerequisite_name,
                a1.department_id AS prerequisite_department_id,
                d1.department_name AS prerequisite_department_name,
                d1.color AS prerequisite_department_color,
                a2.activity_name AS dependent_name,
                a2.department_id AS dependent_department_id,
                d2.department_name AS dependent_department_name,
                d2.color AS dependent_department_color
            FROM Dependencies dep
            JOIN Activities a1 ON dep.prerequisite_activity_id = a1.activity_id
            JOIN Departments d1 ON a1.department_id = d1.department_id
            JOIN Activities a2 ON dep.dependent_activity_id = a2.activity_id
            JOIN Departments d2 ON a2.department_id = d2.department_id
            ORDER BY dep.dependency_id DESC
            """
        ).fetchall()

        dependencies = []
        for r in rows:
            item = _row_to_dict(r)
            item["is_cross_department"] = (
                item["prerequisite_department_id"] != item["dependent_department_id"]
            )
            dependencies.append(item)

        return jsonify({"dependencies": dependencies})
    finally:
        conn.close()


@app.route("/api/dependencies", methods=["POST"])
def api_create_dependency():
    data = request.get_json(silent=True) or {}
    prereq_id = data.get("prerequisite_activity_id")
    dep_id = data.get("dependent_activity_id")

    if prereq_id is None or dep_id is None:
        return jsonify(
            {"error": "Both prerequisite and dependent activities must be selected."}
        ), 400

    try:
        prereq_id = int(prereq_id)
        dep_id = int(dep_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid activity selection."}), 400

    if prereq_id == dep_id:
        return jsonify(
            {"error": "An activity cannot depend on itself (self-dependency is invalid)."}
        ), 400

    conn = get_connection()
    try:
        count = conn.execute("SELECT COUNT(*) FROM Dependencies").fetchone()[0]
        if count >= 600:
            return jsonify({"error": "Maximum limit of 600 dependencies reached."}), 400

        a1 = conn.execute(
            "SELECT activity_id FROM Activities WHERE activity_id = ?",
            (prereq_id,),
        ).fetchone()
        a2 = conn.execute(
            "SELECT activity_id FROM Activities WHERE activity_id = ?",
            (dep_id,),
        ).fetchone()
        if not a1 or not a2:
            return jsonify({"error": "One or both selected activities do not exist."}), 400

        cursor = conn.execute(
            """
            INSERT INTO Dependencies (prerequisite_activity_id, dependent_activity_id)
            VALUES (?, ?)
            """,
            (prereq_id, dep_id),
        )
        conn.commit()
        new_id = cursor.lastrowid
        row = conn.execute(
            """
            SELECT
                dep.dependency_id,
                dep.prerequisite_activity_id,
                dep.dependent_activity_id,
                a1.activity_name AS prerequisite_name,
                a1.department_id AS prerequisite_department_id,
                d1.department_name AS prerequisite_department_name,
                d1.color AS prerequisite_department_color,
                a2.activity_name AS dependent_name,
                a2.department_id AS dependent_department_id,
                d2.department_name AS dependent_department_name,
                d2.color AS dependent_department_color
            FROM Dependencies dep
            JOIN Activities a1 ON dep.prerequisite_activity_id = a1.activity_id
            JOIN Departments d1 ON a1.department_id = d1.department_id
            JOIN Activities a2 ON dep.dependent_activity_id = a2.activity_id
            JOIN Departments d2 ON a2.department_id = d2.department_id
            WHERE dep.dependency_id = ?
            """,
            (new_id,),
        ).fetchone()
        item = _row_to_dict(row)
        item["is_cross_department"] = (
            item["prerequisite_department_id"] != item["dependent_department_id"]
        )
        return jsonify({"dependency": item}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "This dependency relationship already exists."}), 409
    finally:
        conn.close()


@app.route("/api/dependencies/<int:dependency_id>", methods=["DELETE"])
def api_delete_dependency(dependency_id: int):
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT dependency_id FROM Dependencies WHERE dependency_id = ?",
            (dependency_id,),
        ).fetchone()
        if not existing:
            return jsonify({"error": "Dependency not found."}), 404

        conn.execute(
            "DELETE FROM Dependencies WHERE dependency_id = ?",
            (dependency_id,),
        )
        conn.commit()
        return jsonify({"deleted_id": dependency_id})
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Scheduling Engine & History API
# ---------------------------------------------------------------------------

@app.route("/api/generate-schedule", methods=["POST"])
def api_generate_schedule():
    conn = get_connection()
    try:
        # Optionally accept payload or read fresh state from SQLite
        departments = [
            _row_to_dict(r)
            for r in conn.execute(
                "SELECT department_id, department_name, description, color, icon FROM Departments ORDER BY department_id"
            ).fetchall()
        ]
        activities = [
            _row_to_dict(r)
            for r in conn.execute(
                "SELECT activity_id, activity_name, department_id, description FROM Activities ORDER BY activity_id"
            ).fetchall()
        ]
        dependencies = [
            _row_to_dict(r)
            for r in conn.execute(
                "SELECT dependency_id, prerequisite_activity_id, dependent_activity_id FROM Dependencies ORDER BY dependency_id"
            ).fetchall()
        ]

        result = generate_grouped_schedule(departments, activities, dependencies)
        generated_at = current_timestamp()

        dept_order_json = json.dumps(result.get("department_order", []))
        act_order_json = json.dumps(
            {
                "activity_order": result.get("activity_order", []),
                "explanations": result.get("explanations", []),
                "conflict_details": result.get("conflict_details"),
                "summary": result.get("summary", {}),
            }
        )

        cursor = conn.execute(
            """
            INSERT INTO ScheduleHistory (schedule_status, department_order, activity_order, generated_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                result["status"],
                dept_order_json,
                act_order_json,
                generated_at,
            ),
        )
        conn.commit()
        result["schedule_id"] = cursor.lastrowid
        result["generated_at"] = generated_at
        return jsonify(result)
    finally:
        conn.close()


@app.route("/api/presets/sample", methods=["POST"])
def api_load_sample_preset():
    load_sample_festival_preset()
    return api_generate_schedule()


@app.route("/api/presets/impossible", methods=["POST"])
def api_load_impossible_preset():
    load_impossible_example_preset()
    return api_generate_schedule()


@app.route("/api/schedule-history", methods=["GET"])
def api_get_schedule_history():
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT schedule_id, schedule_status, department_order, activity_order, generated_at
            FROM ScheduleHistory
            ORDER BY schedule_id DESC
            """
        ).fetchall()

        history = []
        for r in rows:
            dept_order = json.loads(r["department_order"] or "[]")
            act_payload = json.loads(r["activity_order"] or "{}")
            if isinstance(act_payload, list):
                act_list = act_payload
                summary = {}
                conflict_details = None
            else:
                act_list = act_payload.get("activity_order", [])
                summary = act_payload.get("summary", {})
                conflict_details = act_payload.get("conflict_details")

            history.append(
                {
                    "schedule_id": r["schedule_id"],
                    "schedule_status": r["schedule_status"],
                    "generated_at": r["generated_at"],
                    "department_count": summary.get("total_departments", len(dept_order)),
                    "activity_count": summary.get("total_activities", len(act_list)),
                    "dependency_count": summary.get("total_dependencies", 0),
                    "department_preview": [
                        d.get("department_name") for d in dept_order
                    ],
                    "conflict_reason": conflict_details.get("reason")
                    if conflict_details
                    else None,
                }
            )
        return jsonify({"history": history})
    finally:
        conn.close()


@app.route("/api/schedule-history/<int:schedule_id>", methods=["GET"])
def api_get_schedule_history_detail(schedule_id: int):
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT schedule_id, schedule_status, department_order, activity_order, generated_at
            FROM ScheduleHistory
            WHERE schedule_id = ?
            """,
            (schedule_id,),
        ).fetchone()
        if not row:
            return jsonify({"error": "Schedule history record not found."}), 404

        dept_order = json.loads(row["department_order"] or "[]")
        act_payload = json.loads(row["activity_order"] or "{}")
        if isinstance(act_payload, list):
            act_list = act_payload
            explanations = []
            conflict_details = None
            summary = {
                "total_departments": len(dept_order),
                "total_activities": len(act_list),
            }
        else:
            act_list = act_payload.get("activity_order", [])
            explanations = act_payload.get("explanations", [])
            conflict_details = act_payload.get("conflict_details")
            summary = act_payload.get("summary", {})

        return jsonify(
            {
                "schedule_id": row["schedule_id"],
                "status": row["schedule_status"],
                "generated_at": row["generated_at"],
                "department_order": dept_order,
                "activity_order": act_list,
                "explanations": explanations,
                "conflict_details": conflict_details,
                "summary": summary,
            }
        )
    finally:
        conn.close()


if __name__ == "__main__":
    port = int(os.environ.get("FLASK_PORT", 5000))
    host = "0.0.0.0" if os.environ.get("FLASK_PORT") else "127.0.0.1"
    app.run(host=host, port=port, debug=False)
