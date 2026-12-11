
from flask import Flask, jsonify
from flask_cors import CORS

# ==================================================
# EXISTING APPLICATION ROUTES
# ==================================================

from routes.health import health_bp
from routes.patients import patients_bp
from routes.nurse import nurse_bp
from routes.clinical_records import clinical_records_bp
from routes.staff import staff_bp
from routes.auth import auth_bp
from routes.triage import triage_bp
from routes.what_if import what_if_bp
from routes.nlp import nlp_bp

# ==================================================
# ADMIN AND NURSE DASHBOARDS
# ==================================================

from routes.admin import admin_bp
from routes.nurse_dashboard import nurse_dashboard_bp

# ==================================================
# DOCTOR MODULES
# ==================================================

from routes.doctor_availability import doctor_availability_bp
from routes.doctor_routing import doctor_routing_bp
from routes.doctor_clinical_review import doctor_clinical_review_bp

# ==================================================
# DISEASE PREDICTION MODULE
# ==================================================

from routes.disease_prediction import disease_prediction_bp


# ==================================================
# FLASK APPLICATION
# ==================================================

app = Flask(__name__)


# ==================================================
# CORS CONFIGURATION
# ==================================================

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            ]
        }
    },
    allow_headers=[
        "Content-Type",
        "Authorization",
    ],
    methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
)


# ==================================================
# EXISTING APPLICATION BLUEPRINTS
# ==================================================

app.register_blueprint(health_bp)
app.register_blueprint(patients_bp)
app.register_blueprint(nurse_bp)
app.register_blueprint(clinical_records_bp)
app.register_blueprint(staff_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(triage_bp)
app.register_blueprint(what_if_bp)
app.register_blueprint(nlp_bp)


# ==================================================
# DOCTOR MODULE BLUEPRINTS
# ==================================================

app.register_blueprint(doctor_routing_bp)
app.register_blueprint(doctor_availability_bp)
app.register_blueprint(doctor_clinical_review_bp)


# ==================================================
# DISEASE PREDICTION BLUEPRINT
# ==================================================

app.register_blueprint(disease_prediction_bp)


# ==================================================
# ADMIN DASHBOARD
# ==================================================

app.register_blueprint(admin_bp)


# ==================================================
# NURSE DASHBOARD
# ==================================================

app.register_blueprint(nurse_dashboard_bp)


# ==================================================
# BACKEND HOME
# ==================================================

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "project": "IntelliTriage",
        "message": "Backend is running",
    }), 200


# ==================================================
# RUN APPLICATION
# ==================================================

if __name__ == "__main__":
    app.run(debug=True)
