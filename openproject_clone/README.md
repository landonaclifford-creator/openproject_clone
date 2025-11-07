# OpenProject Clone

This repository contains a minimal project management web application,
inspired by features found in OpenProject. It is intentionally kept
small and dependency‑light, so you can run it without external
packages beyond those already included in this environment. The app
provides the ability to:

- Create and list multiple projects.
- For each project, add tasks with a title, description, status, start
  and end dates.
- View tasks grouped by status (Kanban board).
- Edit existing tasks.
- Visualize tasks on a simple Gantt‑style timeline.

## Running the App

You need Python 3.9+ with FastAPI installed (FastAPI is already
available in this environment). No additional packages are
required—forms are submitted via query parameters to avoid the need
for the unavailable `python‑multipart` dependency.

1. Navigate to the `openproject_clone` directory.
2. Start the development server with:

   ```sh
   python main.py
   ```

   or using `uvicorn` directly:

   ```sh
   uvicorn main:app --reload --port 8000
   ```

3. Open your browser and go to `http://localhost:8000`. You will see
   a list of projects (initially empty) and a link to create a new
   project.

4. Create projects and tasks as needed. Use the **Gantt View** link
   within a project to see tasks laid out across the timeline based on
   their start and end dates.

## Notes

* The app uses an SQLite database (`data.db`) stored in the same
  directory. Data persists between runs but is stored locally.
* This is a simplified prototype and does not include advanced
  features like user authentication, permissions, or file uploads.
  Nevertheless, it provides a foundation you can extend or adapt
  according to your needs.
* Forms in the HTML templates submit data via query parameters
  (`method="get"`) instead of POST bodies, to avoid dependencies on
  external libraries.

Enjoy managing your projects!