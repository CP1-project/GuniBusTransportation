from flask import Flask, render_template, request, redirect, session, url_for
from dotenv import load_dotenv
from pymongo import MongoClient
from functools import wraps
import os
load_dotenv()


def login_required(role=None):
    def wrapper(fn):
        @wraps(fn)
        def decorated(*args, **kwargs):
            # Check login
            if "role" not in session:
                return redirect("/login")

            # Check role
            if role and session["role"] != role:
                return redirect("/login")

            return fn(*args, **kwargs)
        return decorated
    return wrapper



app = Flask(__name__)
app.secret_key = "CP1_SECRET_KEY"

# Database
MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)
db = client["guniTransportDB"]
users = db["users"]


@app.route("/")
def home():
    return redirect("/login")


# ---------------------------
# LOGIN
# ---------------------------
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        enrollment = request.form.get("enrollment")
        password = request.form.get("password")

        user = users.find_one({"enrollment_no": enrollment})

        if not user:
            return "User not found"

        if user["password"] != password:
            return "Invalid password"

        session["role"] = user["role"]

        if user["role"] == "admin":
            return redirect("/admin")
        elif user["role"] == "driver":
            return redirect("/driver")
        else:
            return redirect("/student")

    return render_template("login.html")


# ---------------------------
# DASHBOARDS
# ---------------------------
@app.route("/admin")
@login_required(role="admin")
def admin_dashboard():
    return render_template("admin.html")


@app.route("/driver")
@login_required(role="driver")
def driver_dashboard():
    return render_template("driver.html")


@app.route("/student")
@login_required(role="student")
def student_dashboard():
    return render_template("student.html")



@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/admin/scan")
@login_required(role="admin")
def admin_scan():
    return render_template("admin_scan.html", title="Admin Scanner")

@app.route("/admin/routes")
@login_required(role="admin")
def admin_routes():
    routes = db.routes.find()
    return render_template("admin_routes.html", routes=routes)

@app.route("/admin/add_route", methods=["POST"])
@login_required(role="admin")
def admin_add_route():
    pickup_raw = request.form.get("pickup_points")
    pickup_list = [p.strip() for p in pickup_raw.split(",")]
    route_name = request.form.get("route_name")
    fee = request.form.get("fee")

    db.routes.insert_one({
    "route_name": route_name,
    "pickup_points": pickup_list,
    "fee": fee,
    "end_point": "Campus"
    })
    
    return redirect("/admin/routes")






@app.route("/admin/delete_route/<id>")
@login_required(role="admin")
def admin_delete_route(id):
    from bson import ObjectId
    db.routes.delete_one({"_id": ObjectId(id)})
    return redirect("/admin/routes")


@app.route("/api/validate", methods=["POST"])
@login_required()  # any logged user can use it
def validate_student():
    data = request.json
    enrollment = data.get("enrollment")

    user = users.find_one({"enrollment_no": enrollment})

    if not user:
        return {"status": "invalid"}

    return {
        "status": "valid",
        "name": user["name"],
        "role": user["role"],
        "enrollment_no": user["enrollment_no"]
    }

@app.route("/admin/buses")
@login_required(role="admin")
def admin_buses():
    buses = db.buses.find()
    routes = list(db.routes.find())  # available routes for dropdown
    return render_template("admin_buses.html", buses=buses, routes=routes)

@app.route("/admin/add_bus", methods=["POST"])
@login_required(role="admin")
def admin_add_bus():
    bus_number = request.form.get("bus_number")
    capacity = request.form.get("capacity")
    assigned_route = request.form.get("assigned_route")  # can be none

    db.buses.insert_one({
        "bus_number": bus_number,
        "capacity": capacity,
        "assigned_route": assigned_route if assigned_route != "none" else None
    })

    return redirect("/admin/buses")

@app.route("/admin/delete_bus/<id>")
@login_required(role="admin")
def admin_delete_bus(id):
    from bson import ObjectId
    db.buses.delete_one({"_id": ObjectId(id)})
    return redirect("/admin/buses")


@app.route("/student/pass")
@login_required(role="student")
def student_pass():
    student_id = session.get("enrollment_no")
    pass_doc = db.passes.find_one({"student_id": student_id})

    routes = list(db.routes.find())  # for apply form
    return render_template("student_pass.html", pass_info=pass_doc, routes=routes)


@app.route("/student/apply_pass", methods=["POST"])
@login_required(role="student")
def apply_pass():
    student_id = session.get("enrollment_no")
    route_name = request.form.get("route")
    pickup = request.form.get("pickup")
    shift = request.form.get("shift")   # <-- FIXED
    fee = request.form.get("fee")

    # Prevent duplicate pass requests
    existing = db.passes.find_one({"student_id": student_id, "status": {"$in": ["pending", "approved"]}})
    if existing:
        return redirect("/student/pass")

    return redirect(f"/student/payment_gateway?route={route_name}&pickup={pickup}&shift={shift}&fee={fee}")


@app.route("/student/payment_gateway")
@login_required(role="student")
def payment_gateway():
    return render_template("payment_simulation.html",
        route=request.args.get("route"),
        pickup=request.args.get("pickup"),
        shift=request.args.get("shift"),
        fee=request.args.get("fee")
    )


@app.route("/admin/pass_requests")
@login_required(role="admin")
def pass_requests():
    pending = db.passes.find({"status": "pending"})
    buses = list(db.buses.find())
    return render_template("admin_pass_requests.html", requests=pending, buses=buses)


@app.route("/admin/pass_approve/<id>", methods=["POST"])
@login_required(role="admin")
def approve_pass(id):
    from bson import ObjectId

    bus_number = request.form.get("bus_number")
    valid_until = request.form.get("valid_until")

    db.passes.update_one(
        {"_id": ObjectId(id)},
        {"$set": {
            "bus_number": bus_number,
            "valid_until": valid_until,
            "status": "approved"
        }}
    )

    return redirect("/admin/pass_requests")


@app.route("/admin/pass_reject/<id>")
@login_required(role="admin")
def reject_pass(id):
    from bson import ObjectId
    db.passes.delete_one({"_id": ObjectId(id)})
    return redirect("/admin/pass_requests")

@app.route("/student/payment_success")
@login_required(role="student")
def payment_success():
    student_id = session.get("enrollment_no")
    route = request.args.get("route")
    pickup = request.args.get("pickup")
    shift = request.args.get("shift")
    fee = request.args.get("fee")

    db.passes.insert_one({
        "student_id": student_id,
        "route_name": route,
        "pickup_point": pickup,
        "shift": shift,
        "fee": fee,
        "status": "pending",
    })

    return redirect("/student/pass")

@app.route("/student/profile", methods=["GET", "POST"])
@login_required(role="student")
def student_profile():
    enrollment = session.get("enrollment_no")
    user = users.find_one({"enrollment_no": enrollment})

    if request.method == "POST":
        new_name = request.form.get("name")
        
        # Update DB
        users.update_one(
            {"enrollment_no": enrollment},
            {"$set": {"name": new_name}}
        )

        # Update session too
        session["name"] = new_name

        return redirect("/student/profile")

    return render_template("student_profile.html", user=user)

# local run
# if __name__ == "__main__":
#     app.run(debug=True)

#render run
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
