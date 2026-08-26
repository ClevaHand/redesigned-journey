import os
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, flash


app = Flask(__name__)

# Secret key is required for Flask flash messages.
# We will move this to an environment variable later.
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "development-secret-key"
)

# Make sure the instance folder exists.
os.makedirs(app.instance_path, exist_ok=True)

DATABASE = os.path.join(app.instance_path, "tasks.db")


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            due_date TEXT,
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.commit()
    connection.close()


init_db()


@app.route("/")
def index():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "All")

    connection = get_db()

    query = "SELECT * FROM tasks WHERE 1=1"
    parameters = []

    if search:
        query += """
            AND (
                title LIKE ?
                OR description LIKE ?
            )
        """

        search_value = f"%{search}%"
        parameters.extend([search_value, search_value])

    if status != "All":
        query += " AND status = ?"
        parameters.append(status)

    query += """
        ORDER BY
            CASE
                WHEN status = 'Pending' THEN 0
                ELSE 1
            END,
            due_date ASC
    """

    tasks = connection.execute(query, parameters).fetchall()

    total_tasks = connection.execute(
        "SELECT COUNT(*) FROM tasks"
    ).fetchone()[0]

    completed_tasks = connection.execute(
        "SELECT COUNT(*) FROM tasks WHERE status = 'Completed'"
    ).fetchone()[0]

    pending_tasks = connection.execute(
        "SELECT COUNT(*) FROM tasks WHERE status = 'Pending'"
    ).fetchone()[0]

    high_priority = connection.execute(
        "SELECT COUNT(*) FROM tasks WHERE priority = 'High' AND status = 'Pending'"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "index.html",
        tasks=tasks,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        pending_tasks=pending_tasks,
        high_priority=high_priority,
        search=search,
        status=status
    )


@app.route("/add", methods=["GET", "POST"])
def add_task():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        due_date = request.form.get("due_date", "")
        priority = request.form.get("priority", "Medium")

        if not title:
            flash("Task title is required.", "error")
            return render_template("add_task.html")

        connection = get_db()

        connection.execute(
            """
            INSERT INTO tasks
            (title, description, due_date, priority)
            VALUES (?, ?, ?, ?)
            """,
            (title, description, due_date, priority)
        )

        connection.commit()
        connection.close()

        flash("Task added successfully.", "success")

        return redirect(url_for("index"))

    return render_template("add_task.html")


@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit_task(task_id):
    connection = get_db()

    task = connection.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,)
    ).fetchone()

    if task is None:
        connection.close()
        flash("Task not found.", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        due_date = request.form.get("due_date", "")
        priority = request.form.get("priority", "Medium")

        if not title:
            connection.close()
            flash("Task title is required.", "error")
            return render_template("edit_task.html", task=task)

        connection.execute(
            """
            UPDATE tasks
            SET title = ?,
                description = ?,
                due_date = ?,
                priority = ?
            WHERE id = ?
            """,
            (
                title,
                description,
                due_date,
                priority,
                task_id
            )
        )

        connection.commit()
        connection.close()

        flash("Task updated successfully.", "success")

        return redirect(url_for("index"))

    connection.close()

    return render_template(
        "edit_task.html",
        task=task
    )


@app.route("/complete/<int:task_id>", methods=["POST"])
def complete_task(task_id):
    connection = get_db()

    task = connection.execute(
        "SELECT status FROM tasks WHERE id = ?",
        (task_id,)
    ).fetchone()

    if task is not None:
        new_status = (
            "Completed"
            if task["status"] == "Pending"
            else "Pending"
        )

        connection.execute(
            """
            UPDATE tasks
            SET status = ?
            WHERE id = ?
            """,
            (new_status, task_id)
        )

        connection.commit()

    connection.close()

    return redirect(url_for("index"))


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    connection = get_db()

    connection.execute(
        "DELETE FROM tasks WHERE id = ?",
        (task_id,)
    )

    connection.commit()
    connection.close()

    flash("Task deleted.", "success")

    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)