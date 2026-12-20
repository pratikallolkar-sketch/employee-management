import math
import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, g, flash

app = Flask(__name__)
app.secret_key = "change-this-secret-key"  # required for flash messages

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "db.sqlite")

PER_PAGE = 5
DEPARTMENTS = ["Engineering", "HR", "Finance", "Marketing", "Sales"]


# ---------- Database helpers ----------
def get_db():
    """One connection per request."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Delete the old database if it exists, then create a fresh one with sample data."""
    if os.path.exists(DATABASE):
        os.remove(DATABASE)

    conn = sqlite3.connect(DATABASE)
    conn.execute(
        """
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            department TEXT NOT NULL,
            position TEXT NOT NULL
        )
        """
    )
    sample = [
        ("Asha Patil", "asha@example.com", "Engineering", "Software Engineer"),
        ("Rahul Kulkarni", "rahul@example.com", "HR", "HR Manager"),
        ("Sneha Joshi", "sneha@example.com", "Finance", "Accountant"),
        ("Vikram Rao", "vikram@example.com", "Marketing", "Marketing Lead"),
        ("Priya Nair", "priya@example.com", "Sales", "Sales Executive"),
        ("Arjun Mehta", "arjun@example.com", "Engineering", "DevOps Engineer"),
        ("Kavya Shetty", "kavya@example.com", "Engineering", "QA Engineer"),
        ("Manoj Desai", "manoj@example.com", "Finance", "Financial Analyst"),
        ("Neha Gupta", "neha@example.com", "HR", "Recruiter"),
        ("Sanjay Kumar", "sanjay@example.com", "Sales", "Sales Manager"),
        ("Divya Iyer", "divya@example.com", "Marketing", "Content Writer"),
        ("Rohan Naik", "rohan@example.com", "Engineering", "Backend Developer"),
    ]
    conn.executemany(
        "INSERT INTO employees (name, email, department, position) VALUES (?, ?, ?, ?)",
        sample,
    )
    conn.commit()
    conn.close()


def read_form():
    """Return cleaned form data, or None if something is missing/invalid."""
    data = {
        "name": request.form.get("name", "").strip(),
        "email": request.form.get("email", "").strip().lower(),
        "department": request.form.get("department", "").strip(),
        "position": request.form.get("position", "").strip(),
    }
    if not all(data.values()) or data["department"] not in DEPARTMENTS:
        return None
    return data


def back_to_list():
    """Redirect to the list, keeping the current search, filter and page."""
    return redirect(
        url_for(
            "index",
            q=request.args.get("q") or None,
            department=request.args.get("department") or None,
            page=request.args.get("page") or None,
        )
    )


# ---------- Read (search + filter + pagination) ----------
@app.route("/")
def index():
    db = get_db()

    q = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip()
    page = request.args.get("page", 1, type=int)
    edit_id = request.args.get("edit", type=int)

    # Build the WHERE clause from search + filter
    where, params = [], []
    if q:
        where.append("(name LIKE ? OR email LIKE ? OR position LIKE ?)")
        params += [f"%{q}%"] * 3
    if department:
        where.append("department = ?")
        params.append(department)
    clause = "WHERE " + " AND ".join(where) if where else ""

    # Pagination
    total = db.execute(f"SELECT COUNT(*) FROM employees {clause}", params).fetchone()[0]
    pages = max(1, math.ceil(total / PER_PAGE))
    page = min(max(page, 1), pages)
    offset = (page - 1) * PER_PAGE

    employees = db.execute(
        f"SELECT * FROM employees {clause} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [PER_PAGE, offset],
    ).fetchall()

    # Employee being edited (if any)
    edit_employee = None
    if edit_id:
        edit_employee = db.execute(
            "SELECT * FROM employees WHERE id = ?", (edit_id,)
        ).fetchone()

    return render_template(
        "index.html",
        employees=employees,
        departments=DEPARTMENTS,
        q=q,
        department=department,
        page=page,
        pages=pages,
        total=total,
        edit_employee=edit_employee,
    )


# ---------- Create ----------
@app.route("/add", methods=["POST"])
def add_employee():
    data = read_form()
    if data is None:
        flash("All fields are required.", "danger")
    else:
        try:
            db = get_db()
            db.execute(
                "INSERT INTO employees (name, email, department, position) "
                "VALUES (:name, :email, :department, :position)",
                data,
            )
            db.commit()
            flash("Employee added.", "success")
        except sqlite3.IntegrityError:
            flash("An employee with that email already exists.", "danger")
    return redirect(url_for("index"))


# ---------- Update ----------
@app.route("/update/<int:employee_id>", methods=["POST"])
def update_employee(employee_id):
    data = read_form()
    if data is None:
        flash("All fields are required.", "danger")
    else:
        try:
            db = get_db()
            db.execute(
                "UPDATE employees SET name = :name, email = :email, "
                "department = :department, position = :position WHERE id = :id",
                {**data, "id": employee_id},
            )
            db.commit()
            flash("Employee updated.", "success")
        except sqlite3.IntegrityError:
            flash("An employee with that email already exists.", "danger")
    return back_to_list()


# ---------- Delete ----------
@app.route("/delete/<int:employee_id>", methods=["POST"])
def delete_employee(employee_id):
    db = get_db()
    db.execute("DELETE FROM employees WHERE id = ?", (employee_id,))
    db.commit()
    flash("Employee deleted.", "success")
    return back_to_list()


if __name__ == "__main__":
    init_db()
    app.run(debug=False)