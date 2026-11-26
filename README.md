# VIBRANCE 2026 — Intelligent Festival Planning & Department Scheduling System

**"Every Department. Every Activity. One Perfectly Orchestrated Festival."**

VIBRANCE 2026 is a graph-based festival scheduling web application built with **Python**, **Flask**, **SQLite**, **HTML5**, **CSS3**, and **Vanilla JavaScript**. It solves the department-grouped topological scheduling problem: every prerequisite constraint is respected while keeping all activities of every organizing department together in a single uninterrupted block.

---

## Project Structure

```text
vibrance-festival-planner/
├── app.py                # Flask web server, HTML page routes, and REST API endpoints
├── database.py           # SQLite schema initialization, foreign keys, and initial seed data
├── scheduler.py          # 8-step graph-based grouped topological scheduling engine
├── test_scheduler.py     # Unit tests covering 10+ graph & grouping verification cases
├── requirements.txt      # Python dependencies (Flask)
├── festival.db           # Local SQLite database (auto-created on first launch)
├── README.md             # Setup and execution instructions
├── templates/            # Jinja2 HTML5 templates
│   ├── base.html
│   ├── index.html
│   ├── departments.html
│   ├── activities.html
│   ├── dependencies.html
│   ├── schedule.html
│   └── history.html
└── static/               # Static CSS, Vanilla JS, and festival imagery
    ├── css/style.css
    ├── js/
    │   ├── main.js
    │   ├── departments.js
    │   ├── activities.js
    │   ├── dependencies.js
    │   ├── schedule.js
    │   └── history.js
    └── images/vibrance_festival_stage.jpg
```

---

## Running Locally in Visual Studio Code (Windows PowerShell)

1. Open the `vibrance-festival-planner` folder in **Visual Studio Code**.
2. Open the integrated terminal (**PowerShell**) and run:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

3. Open your browser and visit:

```text
http://127.0.0.1:5000
```

> **Note:** On the first run, `database.py` automatically creates `festival.db` in the project directory and populates the 7 departments, 28 activities, and realistic festival dependencies.

---

## Running Locally (macOS / Linux)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then visit `http://127.0.0.1:5000`.

---

## Running the Algorithm Verification Suite

```powershell
python test_scheduler.py
```

This runs all verification tests covering multi-department scheduling, single-activity departments, unconstrained activities, internal & cross-department dependencies, activity cycles, department cycles, conflicting cross-department constraints, and the seeded dataset.
