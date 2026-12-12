from flask import Flask, jsonify
from flask_cors import CORS

# Existing application routes
from routes.health import health_bp
from routes.patients import patients_bp
from routes.nurse import nurse_bp
from routes.clinical_records import clinical_records_bp
from routes.staff import staff_bp
from routes.auth import auth_bp
from routes.triage import triage_bp
from routes.what_if import what_if_bp
from routes.nlp import nlp_bp
from routes.admin import admin_bp
from routes.nurse_dashboard import nurse_dashboard_bp
from routes.doctor_availability import doctor_availability_bp
from routes.doctor_routing import doctor_routing_bp
from routes.doctor_clinical_review import doctor_clinical_review_bp
from routes.disease_prediction import disease_prediction_bp
from routes.ml_demo_prediction import ml_demo_prediction_bp

app = Flask(__name__)

CORS(
    app,
    resources={r"/api/*": {"origins": [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]}},
    allow_headers=["Content-Type", "Authorization"],
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)

# Existing application blueprints
app.register_blueprint(health_bp)
app.register_blueprint(patients_bp)
app.register_blueprint(nurse_bp)
app.register_blueprint(clinical_records_bp)
app.register_blueprint(staff_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(triage_bp)
app.register_blueprint(what_if_bp)
app.register_blueprint(nlp_bp)

# Doctor blueprints
app.register_blueprint(doctor_routing_bp)
app.register_blueprint(doctor_availability_bp)
app.register_blueprint(doctor_clinical_review_bp)

# Existing disease workflow and separate research-only ML demo
app.register_blueprint(disease_prediction_bp)
app.register_blueprint(ml_demo_prediction_bp)

# Dashboards
app.register_blueprint(admin_bp)
app.register_blueprint(nurse_dashboard_bp)


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "project": "IntelliTriage",
        "message": "Backend is running",
    }), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
