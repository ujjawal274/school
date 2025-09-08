# Manual Attendance Flask + MongoDB

This project contains a minimal manual attendance web app built with Flask and MongoDB (PyMongo). Copy the files into a project folder and follow the instructions in the README section below.

---

# Project structure

```
manual_attendance_flask_mongo/
├─ app.py
├─ requirements.txt
├─ README.md
├─ templates/
│  ├─ base.html
│  ├─ index.html
│  ├─ add_student.html
│  ├─ view_attendance.html
│  └─ students.html
├─ static/
│  └─ style.css
```

---

# app.py

```python
from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET', 'dev-secret')

# MongoDB connection string in environment variable MONGODB_URI
MONGODB_URI = os.environ.get('MONGODB_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGODB_URI)
db = client['attendance_db']
students_col = db['students']
attendance_col = db['attendance']


def today_str(date=None):
    d = date or datetime.utcnow()
    return d.strftime('%Y-%m-%d')


@app.route('/')
def index():
    # show students and today's attendance
    students = list(students_col.find())
    date = request.args.get('date', today_str())
    attendance = attendance_col.find_one({'date': date})
    present_ids = set(attendance.get('present_student_ids', [])) if attendance else set()
    return render_template('index.html', students=students, date=date, present_ids=present_ids)


@app.route('/add-student', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        roll = request.form.get('roll', '').strip()
        if not name or not roll:
            flash('Name and Roll are required')
            return redirect(url_for('add_student'))
        # avoid duplicate rolls
        if students_col.find_one({'roll': roll}):
            flash('Student with this roll already exists')
            return redirect(url_for('add_student'))
        students_col.insert_one({'name': name, 'roll': roll, 'created_at': datetime.utcnow()})
        flash('Student added')
        return redirect(url_for('index'))
    return render_template('add_student.html')


@app.route('/delete-student/<student_id>', methods=['POST'])
def delete_student(student_id):
    from bson.objectid import ObjectId
    try:
        students_col.delete_one({'_id': ObjectId(student_id)})
        # also remove attendance references
        attendance_col.update_many({}, {'$pull': {'present_student_ids': student_id}})
        flash('Student deleted')
    except Exception as e:
        flash('Error deleting student: ' + str(e))
    return redirect(url_for('index'))


@app.route('/mark-attendance', methods=['POST'])
def mark_attendance():
    date = request.form.get('date', today_str())
    present = request.form.getlist('present')  # list of student _id strings
    # Ensure attendance doc exists for date
    attendance_col.update_one(
        {'date': date},
        {
            '$set': {'date': date, 'updated_at': datetime.utcnow()},
            '$addToSet': {'present_student_ids': {'$each': present}}
        },
        upsert=True
    )
    # Also remove students who are unchecked
    attendance = attendance_col.find_one({'date': date})
    current = set(attendance.get('present_student_ids', [])) if attendance else set()
    to_remove = list(current - set(present))
    if to_remove:
        attendance_col.update_one({'date': date}, {'$pull': {'present_student_ids': {'$in': to_remove}}})

    flash('Attendance saved for ' + date)
    return redirect(url_for('index', date=date))


@app.route('/view', methods=['GET'])
def view_attendance():
    date = request.args.get('date', today_str())
    attendance = attendance_col.find_one({'date': date})
    present_ids = set(attendance.get('present_student_ids', [])) if attendance else set()
    students = list(students_col.find())
    return render_template('view_attendance.html', date=date, students=students, present_ids=present_ids)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
```

---

# templates/base.html

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Manual Attendance</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="/static/style.css">
  </head>
  <body>
    <nav class="navbar navbar-expand-lg navbar-light bg-light mb-4">
      <div class="container-fluid">
        <a class="navbar-brand" href="/">Attendance</a>
        <div class="collapse navbar-collapse">
          <ul class="navbar-nav me-auto">
            <li class="nav-item"><a class="nav-link" href="/add-student">Add Student</a></li>
            <li class="nav-item"><a class="nav-link" href="/view">View Attendance</a></li>
          </ul>
        </div>
      </div>
    </nav>

    <div class="container">
      {% with messages = get_flashed_messages() %}
        {% if messages %}
          <div class="alert alert-info">{% for m in messages %}{{ m }}<br>{% endfor %}</div>
        {% endif %}
      {% endwith %}

      {% block content %}{% endblock %}
    </div>

  </body>
</html>
```

---

# templates/index.html

```html
{% extends 'base.html' %}

{% block content %}
  <h3>Mark Attendance — {{ date }}</h3>
  <form method="GET" action="/">
    <div class="mb-3 row">
      <div class="col-auto">
        <input type="date" name="date" class="form-control" value="{{ date }}">
      </div>
      <div class="col-auto">
        <button class="btn btn-secondary">Go</button>
      </div>
    </div>
  </form>

  <form method="POST" action="/mark-attendance">
    <input type="hidden" name="date" value="{{ date }}">
    <table class="table table-striped">
      <thead><tr><th>Roll</th><th>Name</th><th>Present</th><th>Action</th></tr></thead>
      <tbody>
        {% for s in students %}
          <tr>
            <td>{{ s.roll }}</td>
            <td>{{ s.name }}</td>
            <td>
              <input type="checkbox" name="present" value="{{ s._id }}" {% if s._id|string in present_ids %}checked{% endif %}>
            </td>
            <td>
              <form method="POST" action="/delete-student/{{ s._id }}" style="display:inline;">
                <button class="btn btn-sm btn-danger" type="submit">Delete</button>
              </form>
            </td>
          </tr>
        {% endfor %}
      </tbody>
    </table>
    <button class="btn btn-primary" type="submit">Save Attendance</button>
  </form>
{% endblock %}
```

---

# templates/add_student.html

```html
{% extends 'base.html' %}
{% block content %}
  <h3>Add Student</h3>
  <form method="POST">
    <div class="mb-3">
      <label class="form-label">Name</label>
      <input class="form-control" name="name" required>
    </div>
    <div class="mb-3">
      <label class="form-label">Roll</label>
      <input class="form-control" name="roll" required>
    </div>
    <button class="btn btn-success" type="submit">Add</button>
  </form>
{% endblock %}
```

---

# templates/view_attendance.html

```html
{% extends 'base.html' %}
{% block content %}
  <h3>Attendance for {{ date }}</h3>
  <form method="GET" action="/view" class="mb-3">
    <div class="row g-2">
      <div class="col-auto">
        <input class="form-control" type="date" name="date" value="{{ date }}">
      </div>
      <div class="col-auto">
        <button class="btn btn-secondary">Go</button>
      </div>
    </div>
  </form>

  <table class="table">
    <thead><tr><th>Roll</th><th>Name</th><th>Status</th></tr></thead>
    <tbody>
      {% for s in students %}
        <tr>
          <td>{{ s.roll }}</td>
          <td>{{ s.name }}</td>
          <td>{% if s._id|string in present_ids %}Present{% else %}Absent{% endif %}</td>
        </tr>
      {% endfor %}
    </tbody>
  </table>
{% endblock %}
```

---

# static/style.css

```css
body { padding-bottom: 40px; }
```

---

# requirements.txt

```
Flask>=2.2
pymongo>=4.0
dnspython>=2.0  # if you use mongodb+srv URIs
```

---

# README.md

```
Manual Attendance (Flask + MongoDB)

Quick start

1. Create a Python virtual environment and activate it:

   python -m venv venv
   source venv/bin/activate   # linux/mac
   venv\Scripts\activate     # windows

2. Install requirements:

   pip install -r requirements.txt

3. Provide MongoDB connection string via environment variable MONGODB_URI. Example locally:

   export MONGODB_URI="mongodb://localhost:27017/"
   export FLASK_APP=app.py
   export FLASK_ENV=development

   # on Windows (powershell)
   $env:MONGODB_URI = "mongodb://localhost:27017/"

4. Start the app:

   flask run --host=0.0.0.0 --port=5000

Or run with python directly: python app.py

Notes & improvements

- This is a minimal app intended for learning. For production:
  - Add authentication (teachers/admin accounts).
  - Validate/escape inputs more strictly.
  - Use ObjectId consistently (we used string IDs in attendance to avoid nested ObjectId issues; you can adapt).
  - Add CSV export, bulk import of students.
  - Use sessions and CSRF protection (Flask-WTF) for security.

```

---

# End of project

(Feel free to ask for any changes: authentication, export, email reports, or Dockerfile.)
