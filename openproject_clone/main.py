"""
A minimal project management web app similar to OpenProject.

This application provides core functionality for managing projects and
tasks, including a board (Kanban-style grouping of tasks by status),
a simple Gantt-style view to visualize task durations, and basic CRUD
operations for projects and tasks. It is built using FastAPI and
SQLite for persistence, with Jinja2 templates for rendering HTML.

To run the app locally:

1. Ensure Python 3.9+ is installed. Dependencies include `fastapi`,
   `jinja2`, and `uvicorn`. These may already be available in this
   environment. If not, you can install them via `pip install
   fastapi jinja2 uvicorn`.
2. Navigate to the `openproject_clone` directory.
3. Run the application with `python main.py` or `uvicorn main:app
   --reload --port 8000` to enable auto‑reload during development.
4. Open a browser and navigate to `http://localhost:8000` to start
   using the app.

Note: This is a simplified demonstration and does not include
advanced features like user authentication, file uploads or
real‑time collaboration found in OpenProject. Nevertheless, it
provides a foundation that can be extended further.
"""

from datetime import date
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, Form, Request, status
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates


# -----------------------------------------------------------------------------
# Database helpers
# -----------------------------------------------------------------------------

DB_PATH = Path(__file__).resolve().parent / "data.db"


def init_db():
    """Initialize the SQLite database if it doesn't already exist."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Create projects table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT
        )
        """
    )
    # Create tasks table
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'To Do',
            start_date TEXT,
            end_date TEXT,
            FOREIGN KEY(project_id) REFERENCES projects(id)
        )
        """
    )
    conn.commit()
    conn.close()


def get_db_connection():
    """Return a new database connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # allows accessing columns by name
    return conn


def fetch_projects():
    """Retrieve all projects from the database."""
    with get_db_connection() as conn:
        projects = conn.execute("SELECT * FROM projects").fetchall()
    return projects


def fetch_project(project_id: int):
    """Retrieve a single project by ID."""
    with get_db_connection() as conn:
        project = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    return project


def fetch_tasks_by_project(project_id: int):
    """Retrieve tasks for a given project, grouped by status."""
    statuses = ["To Do", "In Progress", "Done"]
    tasks = {status: [] for status in statuses}
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE project_id = ? ORDER BY start_date",
            (project_id,),
        ).fetchall()
        for row in rows:
            tasks[row["status"]].append(row)
    return tasks


def fetch_tasks_for_gantt(project_id: int):
    """Retrieve tasks with date information for Gantt view."""
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE project_id = ? ORDER BY start_date",
            (project_id,),
        ).fetchall()
    return rows


# -----------------------------------------------------------------------------
# FastAPI application
# -----------------------------------------------------------------------------

# Ensure the database exists
init_db()

app = FastAPI(title="OpenProject Clone")

# Mount static files (CSS, JS)
static_path = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static_path), name="static")

# Jinja2 templates
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))


@app.get("/")
def index(request: Request):
    """Home page listing all projects."""
    projects = fetch_projects()
    return templates.TemplateResponse(
        "index.html", {"request": request, "projects": projects}
    )


@app.get("/projects/new")
def new_project(request: Request):
    """Show form to create a new project."""
    return templates.TemplateResponse("project_form.html", {"request": request})


@app.get("/projects/create")
def create_project(name: str, description: str = None):
    """Handle creation of a new project.

    Using GET with query parameters avoids the requirement for python‑multipart,
    which is unavailable in this environment.
    """
    if not name:
        return RedirectResponse("/projects/new", status_code=status.HTTP_302_FOUND)
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO projects (name, description) VALUES (?, ?)",
            (name, description),
        )
        conn.commit()
    return RedirectResponse("/", status_code=status.HTTP_302_FOUND)


@app.get("/projects/{project_id}")
def project_board(request: Request, project_id: int):
    """Display the Kanban board for a given project."""
    project = fetch_project(project_id)
    if not project:
        return RedirectResponse("/", status_code=status.HTTP_302_FOUND)
    tasks = fetch_tasks_by_project(project_id)
    return templates.TemplateResponse(
        "project_board.html",
        {
            "request": request,
            "project": project,
            "tasks": tasks,
        },
    )


@app.get("/projects/{project_id}/gantt")
def project_gantt(request: Request, project_id: int):
    """Display a simple Gantt-style view for a given project."""
    project = fetch_project(project_id)
    if not project:
        return RedirectResponse("/", status_code=status.HTTP_302_FOUND)
    raw_tasks = fetch_tasks_for_gantt(project_id)
    # Filter tasks with both dates
    tasks_for_chart = []
    min_date = None
    max_date = None
    for task in raw_tasks:
        start_str = task["start_date"]
        end_str = task["end_date"]
        if not start_str or not end_str:
            continue
        try:
            start_d = date.fromisoformat(start_str)
            end_d = date.fromisoformat(end_str)
        except ValueError:
            continue
        if end_d < start_d:
            # Skip invalid durations
            continue
        if min_date is None or start_d < min_date:
            min_date = start_d
        if max_date is None or end_d > max_date:
            max_date = end_d
        tasks_for_chart.append({
            "id": task["id"],
            "title": task["title"],
            "start_date": start_d,
            "end_date": end_d,
        })
    # Compute positions and widths
    tasks_with_positions = []
    if min_date and max_date:
        total_days = (max_date - min_date).days + 1
        for t in tasks_for_chart:
            offset = (t["start_date"] - min_date).days
            duration = (t["end_date"] - t["start_date"]).days + 1
            left_pct = (offset / total_days) * 100 if total_days > 0 else 0
            width_pct = (duration / total_days) * 100 if total_days > 0 else 0
            tasks_with_positions.append({
                "id": t["id"],
                "title": t["title"],
                "start_date": t["start_date"].isoformat(),
                "end_date": t["end_date"].isoformat(),
                "left_pct": left_pct,
                "width_pct": width_pct,
            })
    return templates.TemplateResponse(
        "project_gantt.html",
        {
            "request": request,
            "project": project,
            "tasks": tasks_with_positions,
            "min_date": min_date.isoformat() if min_date else None,
            "max_date": max_date.isoformat() if max_date else None,
        },
    )


@app.get("/tasks/create")
def create_task(
    project_id: int,
    title: str,
    description: str = None,
    status_task: str = "To Do",
    start_date: str = None,
    end_date: str = None,
):
    """Create a new task for a project using query parameters."""
    if not title or not project_id:
        return RedirectResponse("/", status_code=status.HTTP_302_FOUND)
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO tasks (project_id, title, description, status, start_date, end_date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                title,
                description,
                status_task,
                start_date,
                end_date,
            ),
        )
        conn.commit()
    return RedirectResponse(
        f"/projects/{project_id}", status_code=status.HTTP_302_FOUND
    )


@app.get("/tasks/{task_id}/update")
def update_task(
    task_id: int,
    project_id: int,
    title: str,
    description: str = None,
    status_task: str = "To Do",
    start_date: str = None,
    end_date: str = None,
):
    """Update an existing task using query parameters."""
    if not title or not project_id:
        return RedirectResponse("/", status_code=status.HTTP_302_FOUND)
    with get_db_connection() as conn:
        conn.execute(
            """
            UPDATE tasks
            SET title = ?, description = ?, status = ?, start_date = ?, end_date = ?
            WHERE id = ?
            """,
            (
                title,
                description,
                status_task,
                start_date,
                end_date,
                task_id,
            ),
        )
        conn.commit()
    return RedirectResponse(
        f"/projects/{project_id}", status_code=status.HTTP_302_FOUND
    )


# -----------------------------------------------------------------------------
# Run the application
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    # Start the server. Using string reference to the app ensures templates
    # work correctly when reloading.
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )


@app.get("/tasks/{task_id}/edit")
def edit_task(request: Request, task_id: int):
    """Show edit form for a task."""
    with get_db_connection() as conn:
        task = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if not task:
            return RedirectResponse("/", status_code=status.HTTP_302_FOUND)
        project = fetch_project(task["project_id"])
    return templates.TemplateResponse(
        "task_form.html", {"request": request, "task": task, "project": project}
    )