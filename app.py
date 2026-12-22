# import hmac
# import json
# from datetime import date
# from functools import wraps
# from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
# from flask_login import (LoginManager, UserMixin, login_user, logout_user,
#                          login_required, current_user)
# from werkzeug.exceptions import HTTPException
# from werkzeug.security import check_password_hash, generate_password_hash
# from mysql.connector import Error
# from config import Config
# from database import query, executemany, add_person

# app = Flask(__name__)
# app.secret_key = Config.SECRET_KEY
# lm = LoginManager(app)
# lm.login_view = "login"

# class User(UserMixin):
#     def __init__(self, r):
#         self.id, self.username, self.role = r["id"], r["username"], r["role"]

# @lm.user_loader
# def load_user(uid):
#     r = query("SELECT id,username,role FROM users WHERE id=%s", (uid,), one=True)
#     return User(r) if r else None

# def role_required(*roles):
#     def deco(f):
#         @wraps(f)
#         def w(*a, **k):
#             if not current_user.is_authenticated:
#                 return lm.unauthorized()
#             if current_user.role not in roles:
#                 flash("You do not have permission to open that page.", "danger")
#                 return redirect(url_for("home"))
#             return f(*a, **k)
#         return w
#     return deco

# @app.errorhandler(Exception)
# def on_error(e):
#     if isinstance(e, HTTPException):
#         return e
#     return f"<h3>Something went wrong</h3><p>{e}</p><a href='/'>Home</a>", 500

# def back(default):
#     """After saving, return to the dashboard if the form came from there."""
#     if request.form.get("next") == "dashboard":
#         return redirect(url_for("admin_dashboard"))
#     return redirect(url_for(default))

# def stats(rows):
#     for r in rows:
#         r["present"] = int(r["present"] or 0)
#         r["absent"] = int(r["absent"] or 0)
#         r["total"] = r["present"] + r["absent"]
#         r["pct"] = round(r["present"] * 100 / r["total"], 1) if r["total"] else 0
#     return rows

# def teacher_row():
#     return query("SELECT * FROM teachers WHERE user_id=%s", (current_user.id,), one=True)

# # ---------- auth ----------
# @app.route("/")
# def home():
#     if not current_user.is_authenticated:
#         return redirect(url_for("login"))
#     return redirect(url_for(current_user.role + "_dashboard"))

# def admin_exists():
#     return query("SELECT id FROM users WHERE role='admin' LIMIT 1", one=True) is not None

# @app.route("/register", methods=["GET", "POST"])
# def register():
#     """Create an admin account. First admin needs no code; later ones need ADMIN_SIGNUP_CODE from .env."""
#     need_code = admin_exists()
#     if request.method == "POST":
#         f = request.form
#         un, pw = f["username"].strip(), f["password"]
#         given = f.get("code", "").encode()
#         secret = Config.ADMIN_SIGNUP_CODE.encode()
#         if need_code and not (secret and hmac.compare_digest(given, secret)):
#             flash("Wrong or missing admin signup code. Ask the existing admin for it.", "danger")
#         elif not un or len(pw) < 6:
#             flash("Username is required and the password needs at least 6 characters.", "danger")
#         elif pw != f["confirm"]:
#             flash("The two passwords do not match.", "danger")
#         else:
#             try:
#                 query("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'admin')",
#                       (un, generate_password_hash(pw)), commit=True)
#                 flash("Admin account created. Please log in.", "success")
#                 return redirect(url_for("login"))
#             except Error as e:
#                 flash(f"Could not create account (username already used?): {e}", "danger")
#     return render_template("register.html", need_code=need_code)

# @app.route("/setup")
# def setup():
#     return redirect(url_for("register"))

# @app.route("/login", methods=["GET", "POST"])
# def login():
#     if not admin_exists():
#         return redirect(url_for("register"))
#     if request.method == "POST":
#         u = query("SELECT * FROM users WHERE username=%s", (request.form["username"].strip(),), one=True)
#         if u and check_password_hash(u["password_hash"], request.form["password"]):
#             login_user(User(u))
#             return redirect(url_for("home"))
#         flash("Wrong username or password.", "danger")
#     return render_template("login.html")

# @app.route("/logout")
# @login_required
# def logout():
#     logout_user()
#     flash("You have been logged out.", "success")
#     return redirect(url_for("login"))

# # ---------- admin ----------
# @app.route("/admin")
# @role_required("admin")
# def admin_dashboard():
#     n = lambda t: query(f"SELECT COUNT(*) n FROM {t}", one=True)["n"]
#     t = query("SELECT SUM(status='PRESENT') p, SUM(status='ABSENT') a FROM attendance WHERE att_date=CURDATE()", one=True)
#     return render_template("admin_dashboard.html", students=n("students"), teachers=n("teachers"),
#                            classes=n("classes"), present=int(t["p"] or 0), absent=int(t["a"] or 0),
#                            class_list=query("SELECT * FROM classes ORDER BY name"),
#                            teacher_list=query("SELECT * FROM teachers ORDER BY name"))

# @app.route("/students")
# @role_required("admin")
# def students():
#     q = request.args.get("q", "").strip()
#     rows = query("SELECT s.*,c.name class_name FROM students s JOIN classes c ON c.id=s.class_id "
#                  "WHERE s.name LIKE %s OR s.roll_no LIKE %s ORDER BY c.name,s.roll_no", (f"%{q}%",) * 2)
#     return render_template("students.html", rows=rows, q=q, classes=query("SELECT * FROM classes ORDER BY name"))

# @app.route("/students/save", methods=["POST"])
# @role_required("admin")
# def student_save():
#     f = request.form
#     sid, name, roll, cid, pw = f.get("id"), f["name"].strip(), f["roll_no"].strip(), f["class_id"], f.get("password", "").strip()
#     try:
#         if sid:
#             s = query("SELECT user_id FROM students WHERE id=%s", (sid,), one=True)
#             query("UPDATE students SET name=%s,roll_no=%s,class_id=%s WHERE id=%s", (name, roll, cid, sid), commit=True)
#             query("UPDATE users SET username=%s WHERE id=%s", (roll, s["user_id"]), commit=True)
#             if pw:
#                 query("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(pw), s["user_id"]), commit=True)
#         else:
#             add_person("student", roll, pw or roll, "students", ["name", "roll_no", "class_id"], [name, roll, cid])
#         flash("Student saved.", "success")
#     except Error as e:
#         flash(f"Could not save student (roll number already used?): {e}", "danger")
#     return back("students")

# @app.route("/teachers")
# @role_required("admin")
# def teachers():
#     rows = query("SELECT t.*,u.username FROM teachers t JOIN users u ON u.id=t.user_id ORDER BY t.name")
#     return render_template("teachers.html", rows=rows)

# @app.route("/teachers/save", methods=["POST"])
# @role_required("admin")
# def teacher_save():
#     f = request.form
#     tid, name, email, un, pw = f.get("id"), f["name"].strip(), f.get("email", "").strip(), f["username"].strip(), f.get("password", "").strip()
#     try:
#         if tid:
#             t = query("SELECT user_id FROM teachers WHERE id=%s", (tid,), one=True)
#             query("UPDATE teachers SET name=%s,email=%s WHERE id=%s", (name, email, tid), commit=True)
#             query("UPDATE users SET username=%s WHERE id=%s", (un, t["user_id"]), commit=True)
#             if pw:
#                 query("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(pw), t["user_id"]), commit=True)
#         elif not pw:
#             flash("Password is required for a new teacher.", "danger")
#             return back("teachers")
#         else:
#             add_person("teacher", un, pw, "teachers", ["name", "email"], [name, email])
#         flash("Teacher saved.", "success")
#     except Error as e:
#         flash(f"Could not save teacher (username already used?): {e}", "danger")
#     return back("teachers")

# @app.route("/classes")
# @role_required("admin")
# def classes():
#     return render_template("classes.html", rows=query("SELECT * FROM classes ORDER BY name"))

# @app.route("/classes/save", methods=["POST"])
# @role_required("admin")
# def class_save():
#     f = request.form
#     try:
#         if f.get("id"):
#             query("UPDATE classes SET name=%s WHERE id=%s", (f["name"].strip(), f["id"]), commit=True)
#         else:
#             query("INSERT INTO classes(name) VALUES(%s)", (f["name"].strip(),), commit=True)
#         flash("Class saved.", "success")
#     except Error as e:
#         flash(f"Could not save class (name already exists?): {e}", "danger")
#     return back("classes")

# @app.route("/subjects")
# @role_required("admin")
# def subjects():
#     rows = query("SELECT s.*,c.name class_name,t.name teacher_name FROM subjects s JOIN classes c ON c.id=s.class_id "
#                  "LEFT JOIN teachers t ON t.id=s.teacher_id ORDER BY c.name,s.name")
#     return render_template("subjects.html", rows=rows, classes=query("SELECT * FROM classes ORDER BY name"),
#                            teachers=query("SELECT * FROM teachers ORDER BY name"))

# @app.route("/subjects/save", methods=["POST"])
# @role_required("admin")
# def subject_save():
#     f = request.form
#     vals = (f["name"].strip(), f["class_id"], f.get("teacher_id") or None)
#     try:
#         if f.get("id"):
#             query("UPDATE subjects SET name=%s,class_id=%s,teacher_id=%s WHERE id=%s", vals + (f["id"],), commit=True)
#         else:
#             query("INSERT INTO subjects(name,class_id,teacher_id) VALUES(%s,%s,%s)", vals, commit=True)
#         flash("Subject saved.", "success")
#     except Error as e:
#         flash(f"Could not save subject: {e}", "danger")
#     return back("subjects")

# DELETES = {
#     "student": ("DELETE FROM users WHERE id=(SELECT user_id FROM students WHERE id=%s)", "students"),
#     "teacher": ("DELETE FROM users WHERE id=(SELECT user_id FROM teachers WHERE id=%s)", "teachers"),
#     "class": ("DELETE FROM classes WHERE id=%s", "classes"),
#     "subject": ("DELETE FROM subjects WHERE id=%s", "subjects"),
# }

# @app.route("/delete/<kind>/<int:id>", methods=["POST"])
# @role_required("admin")
# def delete(kind, id):
#     sql, page = DELETES[kind]
#     try:
#         query(sql, (id,), commit=True)
#         flash("Deleted.", "success")
#     except Error as e:
#         flash(f"Cannot delete (it is still in use): {e}", "danger")
#     return redirect(url_for(page))

# @app.route("/reports")
# @role_required("admin")
# def reports():
#     mode = request.args.get("mode", "daily")
#     d = request.args.get("date") or str(date.today())
#     m = request.args.get("month") or date.today().strftime("%Y-%m")
#     if mode == "daily":
#         rows = query("SELECT c.name label, SUM(a.status='PRESENT') present, SUM(a.status='ABSENT') absent FROM attendance a "
#                      "JOIN classes c ON c.id=a.class_id WHERE a.att_date=%s GROUP BY c.id,c.name ORDER BY c.name", (d,))
#     else:
#         rows = query("SELECT CONCAT(st.roll_no,' - ',st.name) label, SUM(a.status='PRESENT') present, SUM(a.status='ABSENT') absent "
#                      "FROM attendance a JOIN students st ON st.id=a.student_id WHERE DATE_FORMAT(a.att_date,'%%Y-%%m')=%s "
#                      "GROUP BY st.id,st.roll_no,st.name ORDER BY st.roll_no", (m,))
#     return render_template("reports.html", rows=stats(rows), mode=mode, d=d, m=m)

# # ---------- teacher ----------
# @app.route("/teacher")
# @role_required("teacher")
# def teacher_dashboard():
#     t = teacher_row()
#     rows = query("SELECT sub.id,sub.name,c.name class_name,(SELECT COUNT(*) FROM students x WHERE x.class_id=c.id) total_students,"
#                  "SUM(a.status='PRESENT') present,SUM(a.status='ABSENT') absent FROM subjects sub JOIN classes c ON c.id=sub.class_id "
#                  "LEFT JOIN attendance a ON a.subject_id=sub.id WHERE sub.teacher_id=%s GROUP BY sub.id,sub.name,c.id,c.name", (t["id"],))
#     return render_template("teacher_dashboard.html", t=t, rows=stats(rows))

# @app.route("/attendance/mark", methods=["GET", "POST"])
# @role_required("teacher")
# def mark_attendance():
#     t = teacher_row()
#     subs = query("SELECT sub.id,sub.name,sub.class_id,c.name class_name FROM subjects sub JOIN classes c ON c.id=sub.class_id "
#                  "WHERE sub.teacher_id=%s ORDER BY c.name,sub.name", (t["id"],))
#     sid, d = request.values.get("subject_id"), request.values.get("date") or str(date.today())
#     try:
#         dd = date.fromisoformat(d)
#     except ValueError:
#         dd = date.today()
#     d = str(dd)
#     sub = next((s for s in subs if str(s["id"]) == sid), None)
#     if request.method == "POST" and sub:
#         if dd > date.today():
#             flash("You cannot mark attendance for a future date.", "danger")
#         else:
#             sts = query("SELECT id FROM students WHERE class_id=%s", (sub["class_id"],))
#             rows = [(s["id"], sub["id"], sub["class_id"], d,
#                      "ABSENT" if request.form.get(f"status_{s['id']}") == "ABSENT" else "PRESENT", current_user.id) for s in sts]
#             try:
#                 executemany("INSERT INTO attendance(student_id,subject_id,class_id,att_date,status,marked_by) "
#                             "VALUES(%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE status=VALUES(status),marked_by=VALUES(marked_by)", rows)
#                 flash(f"Attendance saved for {len(rows)} students.", "success")
#             except Error as e:
#                 flash(f"Could not save attendance: {e}", "danger")
#     students = []
#     if sub:
#         students = query("SELECT st.id,st.name,st.roll_no,a.status FROM students st LEFT JOIN attendance a "
#                          "ON a.student_id=st.id AND a.subject_id=%s AND a.att_date=%s WHERE st.class_id=%s ORDER BY st.roll_no",
#                          (sub["id"], d, sub["class_id"]))
#     return render_template("mark_attendance.html", subs=subs, sub=sub, d=d, students=students, today=str(date.today()))

# @app.route("/attendance/records")
# @role_required("admin", "teacher")
# def attendance_records():
#     a = request.args
#     conds, p = [], []
#     if current_user.role == "teacher":
#         conds.append("sub.teacher_id=%s"); p.append(teacher_row()["id"])
#     if a.get("date"):
#         conds.append("at.att_date=%s"); p.append(a["date"])
#     if a.get("class_id"):
#         conds.append("at.class_id=%s"); p.append(a["class_id"])
#     if a.get("subject_id"):
#         conds.append("at.subject_id=%s"); p.append(a["subject_id"])
#     if a.get("q"):
#         conds.append("(st.name LIKE %s OR st.roll_no LIKE %s)"); p += [f"%{a['q']}%"] * 2
#     where = "WHERE " + " AND ".join(conds) if conds else ""
#     rows = query("SELECT at.att_date,st.roll_no,st.name,c.name class_name,sub.name subject,at.status FROM attendance at "
#                  "JOIN students st ON st.id=at.student_id JOIN classes c ON c.id=at.class_id JOIN subjects sub ON sub.id=at.subject_id "
#                  f"{where} ORDER BY at.att_date DESC,c.name,st.roll_no LIMIT 500", tuple(p))
#     return render_template("attendance_records.html", rows=rows, a=a, classes=query("SELECT * FROM classes ORDER BY name"),
#                            subjects=query("SELECT id,name FROM subjects ORDER BY name"))

# # ---------- face recognition (face-api.js runs in the browser) ----------
# @app.route("/faces")
# @role_required("admin")
# def faces():
#     rows = query("SELECT s.id,s.name,s.roll_no,c.name class_name,(SELECT COUNT(*) FROM face_descriptors f WHERE f.student_id=s.id) samples "
#                  "FROM students s JOIN classes c ON c.id=s.class_id ORDER BY c.name,s.roll_no")
#     return render_template("faces.html", rows=rows)

# @app.route("/faces/save", methods=["POST"])
# @role_required("admin")
# def faces_save():
#     data = request.get_json(silent=True) or {}
#     ds = data.get("descriptors", [])
#     if not data.get("student_id") or not ds or any(len(x) != 128 for x in ds):
#         return jsonify(ok=False, msg="Invalid face data"), 400
#     try:
#         if data.get("replace"):
#             query("DELETE FROM face_descriptors WHERE student_id=%s", (data["student_id"],), commit=True)
#         executemany("INSERT INTO face_descriptors(student_id,descriptor) VALUES(%s,%s)",
#                     [(data["student_id"], json.dumps(x)) for x in ds])
#     except Error as e:
#         return jsonify(ok=False, msg=str(e)), 500
#     return jsonify(ok=True)

# @app.route("/faces/clear/<int:sid>", methods=["POST"])
# @role_required("admin")
# def faces_clear(sid):
#     query("DELETE FROM face_descriptors WHERE student_id=%s", (sid,), commit=True)
#     flash("Face samples removed.", "success")
#     return redirect(url_for("faces"))

# @app.route("/attendance/face")
# @role_required("teacher")
# def face_attendance():
#     t = teacher_row()
#     subs = query("SELECT sub.id,sub.name,sub.class_id,c.name class_name FROM subjects sub JOIN classes c ON c.id=sub.class_id "
#                  "WHERE sub.teacher_id=%s ORDER BY c.name,sub.name", (t["id"],))
#     sid, d = request.args.get("subject_id"), request.args.get("date") or str(date.today())
#     sub = next((s for s in subs if str(s["id"]) == sid), None)
#     students = query("SELECT id,name,roll_no FROM students WHERE class_id=%s ORDER BY roll_no", (sub["class_id"],)) if sub else []
#     return render_template("face_attendance.html", subs=subs, sub=sub, d=d, students=students, today=str(date.today()))

# @app.route("/api/faces/<int:subject_id>")
# @role_required("teacher")
# def api_faces(subject_id):
#     sub = query("SELECT class_id FROM subjects WHERE id=%s AND teacher_id=%s", (subject_id, teacher_row()["id"]), one=True)
#     if not sub:
#         return jsonify([]), 403
#     rows = query("SELECT f.student_id,f.descriptor FROM face_descriptors f JOIN students s ON s.id=f.student_id WHERE s.class_id=%s", (sub["class_id"],))
#     out = {}
#     for r in rows:
#         out.setdefault(r["student_id"], []).append(json.loads(r["descriptor"]))
#     return jsonify([{"id": k, "descriptors": v} for k, v in out.items()])

# # ---------- student ----------
# @app.route("/student")
# @role_required("student")
# def student_dashboard():
#     me = query("SELECT s.*,c.name class_name FROM students s JOIN classes c ON c.id=s.class_id WHERE s.user_id=%s", (current_user.id,), one=True)
#     sel = "SUM(a.status='PRESENT') present,SUM(a.status='ABSENT') absent FROM attendance a "
#     by_subject = stats(query(f"SELECT sub.name label,{sel}JOIN subjects sub ON sub.id=a.subject_id WHERE a.student_id=%s GROUP BY sub.id,sub.name", (me["id"],)))
#     monthly = stats(query(f"SELECT DATE_FORMAT(a.att_date,'%%Y-%%m') label,{sel}WHERE a.student_id=%s GROUP BY label ORDER BY label DESC", (me["id"],)))
#     recent = query("SELECT a.att_date,sub.name subject,a.status FROM attendance a JOIN subjects sub ON sub.id=a.subject_id "
#                    "WHERE a.student_id=%s ORDER BY a.att_date DESC LIMIT 30", (me["id"],))
#     tot = stats([{"present": sum(r["present"] for r in by_subject), "absent": sum(r["absent"] for r in by_subject)}])[0]
#     return render_template("student_dashboard.html", me=me, by_subject=by_subject, monthly=monthly, recent=recent, tot=tot)

# if __name__ == "__main__":
#     app.run(debug=True)



import hmac
import json
from datetime import date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required, current_user)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash
from mysql.connector import Error
from config import Config
from database import query, executemany, add_person

app = Flask(__name__)
app.secret_key = Config.SECRET_KEY
lm = LoginManager(app)
lm.login_view = "login"

class User(UserMixin):
    def __init__(self, r):
        self.id, self.username, self.role = r["id"], r["username"], r["role"]

@lm.user_loader
def load_user(uid):
    r = query("SELECT id,username,role FROM users WHERE id=%s", (uid,), one=True)
    return User(r) if r else None

def role_required(*roles):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if not current_user.is_authenticated:
                return lm.unauthorized()
            if current_user.role not in roles:
                flash("You do not have permission to open that page.", "danger")
                return redirect(url_for("home"))
            return f(*a, **k)
        return w
    return deco

@app.errorhandler(Exception)
def on_error(e):
    if isinstance(e, HTTPException):
        return e
    return f"<h3>Something went wrong</h3><p>{e}</p><a href='/'>Home</a>", 500

def back(default):
    """After saving, return to the dashboard if the form came from there."""
    if request.form.get("next") == "dashboard":
        return redirect(url_for("admin_dashboard"))
    return redirect(url_for(default))

def stats(rows):
    for r in rows:
        r["present"] = int(r["present"] or 0)
        r["absent"] = int(r["absent"] or 0)
        r["total"] = r["present"] + r["absent"]
        r["pct"] = round(r["present"] * 100 / r["total"], 1) if r["total"] else 0
    return rows

def teacher_row():
    return query("SELECT * FROM teachers WHERE user_id=%s", (current_user.id,), one=True)

# ---------- auth ----------
@app.route("/")
def home():
    if not current_user.is_authenticated:
        return redirect(url_for("login"))
    return redirect(url_for(current_user.role + "_dashboard"))

def admin_exists():
    return query("SELECT id FROM users WHERE role='admin' LIMIT 1", one=True) is not None

@app.route("/register", methods=["GET", "POST"])
def register():
    """Create an admin account. First admin needs no code; later ones need ADMIN_SIGNUP_CODE from .env."""
    need_code = admin_exists()
    if request.method == "POST":
        f = request.form
        un, pw = f["username"].strip(), f["password"]
        given = f.get("code", "").encode()
        secret = Config.ADMIN_SIGNUP_CODE.encode()
        if need_code and not (secret and hmac.compare_digest(given, secret)):
            flash("Wrong or missing admin signup code. Ask the existing admin for it.", "danger")
        elif not un or len(pw) < 6:
            flash("Username is required and the password needs at least 6 characters.", "danger")
        elif pw != f["confirm"]:
            flash("The two passwords do not match.", "danger")
        else:
            try:
                query("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'admin')",
                      (un, generate_password_hash(pw)), commit=True)
                flash("Admin account created. Please log in.", "success")
                return redirect(url_for("login"))
            except Error as e:
                flash(f"Could not create account (username already used?): {e}", "danger")
    return render_template("register.html", need_code=need_code)

@app.route("/setup")
def setup():
    return redirect(url_for("register"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if not admin_exists():
        return redirect(url_for("register"))
    if request.method == "POST":
        u = query("SELECT * FROM users WHERE username=%s", (request.form["username"].strip(),), one=True)
        if u and check_password_hash(u["password_hash"], request.form["password"]):
            login_user(User(u))
            return redirect(url_for("home"))
        flash("Wrong username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

# ---------- admin ----------
@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    n = lambda t: query(f"SELECT COUNT(*) n FROM {t}", one=True)["n"]
    t = query("SELECT SUM(status='PRESENT') p, SUM(status='ABSENT') a FROM attendance WHERE att_date=CURDATE()", one=True)
    return render_template("admin_dashboard.html", students=n("students"), teachers=n("teachers"),
                           classes=n("classes"), present=int(t["p"] or 0), absent=int(t["a"] or 0),
                           class_list=query("SELECT * FROM classes ORDER BY name"),
                           teacher_list=query("SELECT * FROM teachers ORDER BY name"))

@app.route("/students")
@role_required("admin")
def students():
    q = request.args.get("q", "").strip()
    rows = query("SELECT s.*,c.name class_name FROM students s JOIN classes c ON c.id=s.class_id "
                 "WHERE s.name LIKE %s OR s.roll_no LIKE %s ORDER BY c.name,s.roll_no", (f"%{q}%",) * 2)
    return render_template("students.html", rows=rows, q=q, classes=query("SELECT * FROM classes ORDER BY name"))

@app.route("/students/save", methods=["POST"])
@role_required("admin")
def student_save():
    f = request.form
    sid, name, roll, cid, pw = f.get("id"), f["name"].strip(), f["roll_no"].strip(), f["class_id"], f.get("password", "").strip()
    try:
        if sid:
            s = query("SELECT user_id FROM students WHERE id=%s", (sid,), one=True)
            query("UPDATE students SET name=%s,roll_no=%s,class_id=%s WHERE id=%s", (name, roll, cid, sid), commit=True)
            query("UPDATE users SET username=%s WHERE id=%s", (roll, s["user_id"]), commit=True)
            if pw:
                query("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(pw), s["user_id"]), commit=True)
        else:
            add_person("student", roll, pw or roll, "students", ["name", "roll_no", "class_id"], [name, roll, cid])
        flash("Student saved.", "success")
    except Error as e:
        flash(f"Could not save student (roll number already used?): {e}", "danger")
    return back("students")

@app.route("/teachers")
@role_required("admin")
def teachers():
    rows = query("SELECT t.*,u.username FROM teachers t JOIN users u ON u.id=t.user_id ORDER BY t.name")
    return render_template("teachers.html", rows=rows)

@app.route("/teachers/save", methods=["POST"])
@role_required("admin")
def teacher_save():
    f = request.form
    tid, name, email, un, pw = f.get("id"), f["name"].strip(), f.get("email", "").strip(), f["username"].strip(), f.get("password", "").strip()
    try:
        if tid:
            t = query("SELECT user_id FROM teachers WHERE id=%s", (tid,), one=True)
            query("UPDATE teachers SET name=%s,email=%s WHERE id=%s", (name, email, tid), commit=True)
            query("UPDATE users SET username=%s WHERE id=%s", (un, t["user_id"]), commit=True)
            if pw:
                query("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(pw), t["user_id"]), commit=True)
        elif not pw:
            flash("Password is required for a new teacher.", "danger")
            return back("teachers")
        else:
            add_person("teacher", un, pw, "teachers", ["name", "email"], [name, email])
        flash("Teacher saved.", "success")
    except Error as e:
        flash(f"Could not save teacher (username already used?): {e}", "danger")
    return back("teachers")

@app.route("/classes")
@role_required("admin")
def classes():
    return render_template("classes.html", rows=query("SELECT * FROM classes ORDER BY name"))

@app.route("/classes/save", methods=["POST"])
@role_required("admin")
def class_save():
    f = request.form
    try:
        if f.get("id"):
            query("UPDATE classes SET name=%s WHERE id=%s", (f["name"].strip(), f["id"]), commit=True)
        else:
            query("INSERT INTO classes(name) VALUES(%s)", (f["name"].strip(),), commit=True)
        flash("Class saved.", "success")
    except Error as e:
        flash(f"Could not save class (name already exists?): {e}", "danger")
    return back("classes")

@app.route("/subjects")
@role_required("admin")
def subjects():
    rows = query("SELECT s.*,c.name class_name,t.name teacher_name FROM subjects s JOIN classes c ON c.id=s.class_id "
                 "LEFT JOIN teachers t ON t.id=s.teacher_id ORDER BY c.name,s.name")
    return render_template("subjects.html", rows=rows, classes=query("SELECT * FROM classes ORDER BY name"),
                           teachers=query("SELECT * FROM teachers ORDER BY name"))

@app.route("/subjects/save", methods=["POST"])
@role_required("admin")
def subject_save():
    f = request.form
    vals = (f["name"].strip(), f["class_id"], f.get("teacher_id") or None)
    try:
        if f.get("id"):
            query("UPDATE subjects SET name=%s,class_id=%s,teacher_id=%s WHERE id=%s", vals + (f["id"],), commit=True)
        else:
            query("INSERT INTO subjects(name,class_id,teacher_id) VALUES(%s,%s,%s)", vals, commit=True)
        flash("Subject saved.", "success")
    except Error as e:
        flash(f"Could not save subject: {e}", "danger")
    return back("subjects")

DELETES = {
    "student": ("DELETE FROM users WHERE id=(SELECT user_id FROM students WHERE id=%s)", "students"),
    "teacher": ("DELETE FROM users WHERE id=(SELECT user_id FROM teachers WHERE id=%s)", "teachers"),
    "class": ("DELETE FROM classes WHERE id=%s", "classes"),
    "subject": ("DELETE FROM subjects WHERE id=%s", "subjects"),
}

@app.route("/delete/<kind>/<int:id>", methods=["POST"])
@role_required("admin")
def delete(kind, id):
    sql, page = DELETES[kind]
    try:
        query(sql, (id,), commit=True)
        flash("Deleted.", "success")
    except Error as e:
        flash(f"Cannot delete (it is still in use): {e}", "danger")
    return redirect(url_for(page))

@app.route("/reports")
@role_required("admin")
def reports():
    mode = request.args.get("mode", "daily")
    d = request.args.get("date") or str(date.today())
    m = request.args.get("month") or date.today().strftime("%Y-%m")
    if mode == "daily":
        rows = query("SELECT c.name label, SUM(a.status='PRESENT') present, SUM(a.status='ABSENT') absent FROM attendance a "
                     "JOIN classes c ON c.id=a.class_id WHERE a.att_date=%s GROUP BY c.id,c.name ORDER BY c.name", (d,))
    else:
        rows = query("SELECT CONCAT(st.roll_no,' - ',st.name) label, SUM(a.status='PRESENT') present, SUM(a.status='ABSENT') absent "
                     "FROM attendance a JOIN students st ON st.id=a.student_id WHERE DATE_FORMAT(a.att_date,'%%Y-%%m')=%s "
                     "GROUP BY st.id,st.roll_no,st.name ORDER BY st.roll_no", (m,))
    return render_template("reports.html", rows=stats(rows), mode=mode, d=d, m=m)

# ---------- teacher ----------
@app.route("/teacher")
@role_required("teacher")
def teacher_dashboard():
    t = teacher_row()
    rows = query("SELECT sub.id,sub.name,c.name class_name,(SELECT COUNT(*) FROM students x WHERE x.class_id=c.id) total_students,"
                 "SUM(a.status='PRESENT') present,SUM(a.status='ABSENT') absent FROM subjects sub JOIN classes c ON c.id=sub.class_id "
                 "LEFT JOIN attendance a ON a.subject_id=sub.id WHERE sub.teacher_id=%s GROUP BY sub.id,sub.name,c.id,c.name", (t["id"],))
    return render_template("teacher_dashboard.html", t=t, rows=stats(rows))

@app.route("/attendance/mark", methods=["GET", "POST"])
@role_required("teacher")
def mark_attendance():
    t = teacher_row()
    subs = query("SELECT sub.id,sub.name,sub.class_id,c.name class_name FROM subjects sub JOIN classes c ON c.id=sub.class_id "
                 "WHERE sub.teacher_id=%s ORDER BY c.name,sub.name", (t["id"],))
    sid, d = request.values.get("subject_id"), request.values.get("date") or str(date.today())
    try:
        dd = date.fromisoformat(d)
    except ValueError:
        dd = date.today()
    d = str(dd)
    sub = next((s for s in subs if str(s["id"]) == sid), None)
    if request.method == "POST" and sub:
        if dd > date.today():
            flash("You cannot mark attendance for a future date.", "danger")
        else:
            sts = query("SELECT id FROM students WHERE class_id=%s", (sub["class_id"],))
            rows = []
            for s in sts:
                st = "ABSENT" if request.form.get(f"status_{s['id']}") == "ABSENT" else "PRESENT"
                mt = "FACE" if st == "PRESENT" and request.form.get(f"method_{s['id']}") == "FACE" else "MANUAL"
                rows.append((s["id"], sub["id"], sub["class_id"], d, st, current_user.id, mt))
            try:
                executemany("INSERT INTO attendance(student_id,subject_id,class_id,att_date,status,marked_by,method) "
                            "VALUES(%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE status=VALUES(status),marked_by=VALUES(marked_by),method=VALUES(method)", rows)
                flash(f"Attendance saved for {len(rows)} students.", "success")
            except Error as e:
                flash(f"Could not save attendance: {e}", "danger")
    students = []
    if sub:
        students = query("SELECT st.id,st.name,st.roll_no,a.status FROM students st LEFT JOIN attendance a "
                         "ON a.student_id=st.id AND a.subject_id=%s AND a.att_date=%s WHERE st.class_id=%s ORDER BY st.roll_no",
                         (sub["id"], d, sub["class_id"]))
    return render_template("mark_attendance.html", subs=subs, sub=sub, d=d, students=students, today=str(date.today()))

@app.route("/attendance/records")
@role_required("admin", "teacher")
def attendance_records():
    a = request.args
    conds, p = [], []
    if current_user.role == "teacher":
        conds.append("sub.teacher_id=%s"); p.append(teacher_row()["id"])
    if a.get("date"):
        conds.append("at.att_date=%s"); p.append(a["date"])
    if a.get("class_id"):
        conds.append("at.class_id=%s"); p.append(a["class_id"])
    if a.get("subject_id"):
        conds.append("at.subject_id=%s"); p.append(a["subject_id"])
    if a.get("q"):
        conds.append("(st.name LIKE %s OR st.roll_no LIKE %s)"); p += [f"%{a['q']}%"] * 2
    where = "WHERE " + " AND ".join(conds) if conds else ""
    rows = query("SELECT at.att_date,st.roll_no,st.name,c.name class_name,sub.name subject,at.status,at.method FROM attendance at "
                 "JOIN students st ON st.id=at.student_id JOIN classes c ON c.id=at.class_id JOIN subjects sub ON sub.id=at.subject_id "
                 f"{where} ORDER BY at.att_date DESC,c.name,st.roll_no LIMIT 500", tuple(p))
    return render_template("attendance_records.html", rows=rows, a=a, classes=query("SELECT * FROM classes ORDER BY name"),
                           subjects=query("SELECT id,name FROM subjects ORDER BY name"))

# ---------- face recognition (face-api.js runs in the browser) ----------
@app.route("/faces")
@role_required("admin")
def faces():
    rows = query("SELECT s.id,s.name,s.roll_no,c.name class_name,(SELECT COUNT(*) FROM face_descriptors f WHERE f.student_id=s.id) samples "
                 "FROM students s JOIN classes c ON c.id=s.class_id ORDER BY c.name,s.roll_no")
    return render_template("faces.html", rows=rows)

@app.route("/faces/save", methods=["POST"])
@role_required("admin")
def faces_save():
    data = request.get_json(silent=True) or {}
    ds = data.get("descriptors", [])
    if not data.get("student_id") or not ds or any(len(x) != 128 for x in ds):
        return jsonify(ok=False, msg="Invalid face data"), 400
    try:
        if data.get("replace"):
            query("DELETE FROM face_descriptors WHERE student_id=%s", (data["student_id"],), commit=True)
        executemany("INSERT INTO face_descriptors(student_id,descriptor) VALUES(%s,%s)",
                    [(data["student_id"], json.dumps(x)) for x in ds])
    except Error as e:
        return jsonify(ok=False, msg=str(e)), 500
    return jsonify(ok=True)

@app.route("/faces/clear/<int:sid>", methods=["POST"])
@role_required("admin")
def faces_clear(sid):
    query("DELETE FROM face_descriptors WHERE student_id=%s", (sid,), commit=True)
    flash("Face samples removed.", "success")
    return redirect(url_for("faces"))

@app.route("/attendance/face")
@role_required("teacher")
def face_attendance():
    t = teacher_row()
    subs = query("SELECT sub.id,sub.name,sub.class_id,c.name class_name FROM subjects sub JOIN classes c ON c.id=sub.class_id "
                 "WHERE sub.teacher_id=%s ORDER BY c.name,sub.name", (t["id"],))
    sid, d = request.args.get("subject_id"), request.args.get("date") or str(date.today())
    sub = next((s for s in subs if str(s["id"]) == sid), None)
    students = query("SELECT id,name,roll_no FROM students WHERE class_id=%s ORDER BY roll_no", (sub["class_id"],)) if sub else []
    return render_template("face_attendance.html", subs=subs, sub=sub, d=d, students=students, today=str(date.today()))

@app.route("/api/faces/<int:subject_id>")
@role_required("teacher")
def api_faces(subject_id):
    sub = query("SELECT class_id FROM subjects WHERE id=%s AND teacher_id=%s", (subject_id, teacher_row()["id"]), one=True)
    if not sub:
        return jsonify([]), 403
    rows = query("SELECT f.student_id,f.descriptor FROM face_descriptors f JOIN students s ON s.id=f.student_id WHERE s.class_id=%s", (sub["class_id"],))
    out = {}
    for r in rows:
        out.setdefault(r["student_id"], []).append(json.loads(r["descriptor"]))
    return jsonify([{"id": k, "descriptors": v} for k, v in out.items()])

# ---------- student ----------
@app.route("/student")
@role_required("student")
def student_dashboard():
    me = query("SELECT s.*,c.name class_name FROM students s JOIN classes c ON c.id=s.class_id WHERE s.user_id=%s", (current_user.id,), one=True)
    sel = "SUM(a.status='PRESENT') present,SUM(a.status='ABSENT') absent FROM attendance a "
    by_subject = stats(query(f"SELECT sub.name label,{sel}JOIN subjects sub ON sub.id=a.subject_id WHERE a.student_id=%s GROUP BY sub.id,sub.name", (me["id"],)))
    monthly = stats(query(f"SELECT DATE_FORMAT(a.att_date,'%%Y-%%m') label,{sel}WHERE a.student_id=%s GROUP BY label ORDER BY label DESC", (me["id"],)))
    recent = query("SELECT a.att_date,sub.name subject,a.status FROM attendance a JOIN subjects sub ON sub.id=a.subject_id "
                   "WHERE a.student_id=%s ORDER BY a.att_date DESC LIMIT 30", (me["id"],))
    tot = stats([{"present": sum(r["present"] for r in by_subject), "absent": sum(r["absent"] for r in by_subject)}])[0]
    return render_template("student_dashboard.html", me=me, by_subject=by_subject, monthly=monthly, recent=recent, tot=tot)

if __name__ == "__main__":
    app.run(debug=True)
