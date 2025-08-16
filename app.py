from flask import Flask, render_template, request, redirect, session, url_for,flash
from functools import wraps
from pymongo import MongoClient
from urllib.parse import quote_plus
import os

app = Flask(__name__, template_folder="templates")
app.secret_key = "CP1"

# MongoDB connection
username = "bhavy"
password = quote_plus("UVPCE@133")
mongo_uri = f"mongodb+srv://{username}:{password}@gunitransport.andqzll.mongodb.net/?retryWrites=true&w=majority&appName=guniTransport"

client = MongoClient(mongo_uri)
db = client["guniTransportDB"]  # Database name
users_collection = db["users"]


def login_required(role=None):
    def wrapper(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                return "Access denied", 403
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

@app.route("/")
def home():
    try:
        client.admin.command('ping')
        flash("Redirectincting to login")
        return redirect("/login")
    except Exception as e:
        return f"Connection failed: {e}"


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            enrollment_no = int(request.form.get("enrollment_no"))  # convert to int
        except ValueError:
            return "Invalid enrollment number format"

        password = int(request.form.get("password"))
        
        user = users_collection.find_one({"enrollment_no": enrollment_no})
        
        if user:
            if password == user["password_hash"]:
                session["user_id"] = str(user["_id"])
                session["role"] = user["role"]

                if user["role"] == "admin":
                    return redirect("/admin")
                elif user["role"] == "driver":
                    return redirect("/driver")
                else:
                    return redirect("/student")
            else:
                return "Invalid password"
        else:
            return "User not found"

    return render_template("login.html")

# Sample dashboard routes
@app.route("/admin")
@login_required(role="admin")
def admin_dashboard():
    return render_template("admin.html",title="Admin Dashboard")

@app.route("/driver")
@login_required(role="driver")
def driver_dashboard():
    return render_template("driver.html",title="Driver Dashboard")

@app.route("/student")
@login_required(role="student")
def student_dashboard():
    return render_template("student.html", title="Student Dashboard")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login")) 


@app.route("/api/validate_pass", methods=["POST"])
def validate_pass():
    data = request.json
    enrollment_no = data.get("enrollment_no")

    user = users_collection.find_one({"enrollment_no": int(enrollment_no)})
    print(user)
    if user:
        return {"status": "valid", "name": user["name"], "role": user["role"],"enrollment_no":user["enrollment_no"]}
    else:
        return {"status": "invalid"}

@app.route("/live_scan_ui")
def live_scan_ui():
    return render_template("live_scan.html")



# if __name__ == "__main__":
#     app.run(debug=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
