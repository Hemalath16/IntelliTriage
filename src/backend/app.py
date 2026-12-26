import os

from flask import Flask, jsonify
from flask_cors import CORS

# ==================================================
# EXISTING APPLICATION ROUTES
# ==================================================

from routes.health import health_bp
from routes.demo_routing import demo_routing_bp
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
from routes.ml_disease_catalogue import ml_disease_catalogue_bp
from routes.disease_management import disease_management_bp

# ==================================================
# DOCTOR MODULES
# ==================================================

from routes.doctor_availability import doctor_availability_bp
from routes.doctor_routing import doctor_routing_bp
from routes.doctor_clinical_review import doctor_clinical_review_bp
from routes.clinical_mapping_approval import clinical_mapping_approval_bp

# ==================================================
# DISEASE PREDICTION MODULES
# ==================================================

from routes.disease_prediction import disease_prediction_bp
from routes.ml_demo_prediction import ml_demo_prediction_bp
from routes.prediction_feedback import prediction_feedback_bp


# ==================================================
# CREATE FLASK APPLICATION
# ==================================================

app = Flask(__name__)


# ==================================================
# CORS CONFIGURATION
# ==================================================

configured_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
local_frontend_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
allowed_frontend_origins = list(dict.fromkeys([
    *configured_origins,
    *local_frontend_origins,
]))

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": allowed_frontend_origins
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
# REGISTER EXISTING BLUEPRINTS
# Register each blueprint only once.
# ==================================================

app.register_blueprint(health_bp)
app.register_blueprint(demo_routing_bp)
app.register_blueprint(patients_bp)
app.register_blueprint(nurse_bp)
app.register_blueprint(clinical_records_bp)
app.register_blueprint(staff_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(triage_bp)
app.register_blueprint(what_if_bp)
app.register_blueprint(nlp_bp)

# Admin and nurse
app.register_blueprint(admin_bp)
app.register_blueprint(nurse_dashboard_bp)
app.register_blueprint(ml_disease_catalogue_bp)
app.register_blueprint(disease_management_bp)

# Doctor workflow
app.register_blueprint(doctor_availability_bp)
app.register_blueprint(doctor_routing_bp)
app.register_blueprint(doctor_clinical_review_bp)
app.register_blueprint(clinical_mapping_approval_bp)

# Disease prediction
app.register_blueprint(disease_prediction_bp)
app.register_blueprint(ml_demo_prediction_bp)
app.register_blueprint(prediction_feedback_bp)


# ==================================================
# BACKEND HOME
# ==================================================

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "project": "IntelliTriage",
        "message": "Backend is running",
        "ml_mode": "RESEARCH_ONLY",
    }), 200


# ==================================================
# RUN APPLICATION
# ==================================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
