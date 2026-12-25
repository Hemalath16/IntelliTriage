from flask import Flask, jsonify

from routes import nurse


def _app():
    app = Flask(__name__)
    app.register_blueprint(nurse.nurse_bp)
    return app


def test_receptionist_is_denied_visit_creation(monkeypatch):
    seen_roles = []

    def deny_receptionist(allowed_roles):
        seen_roles.append(allowed_roles)
        assert allowed_roles == ["nurse", "doctor"]
        return None, None, (jsonify({"error": "You are not authorized to perform this action"}), 403)

    monkeypatch.setattr(nurse, "get_user_client", deny_receptionist)
    response = _app().test_client().post("/api/nurse/visits", json={})

    assert response.status_code == 403
    assert seen_roles == [["nurse", "doctor"]]


def test_receptionist_is_denied_visit_listing(monkeypatch):
    seen_roles = []

    def deny_receptionist(allowed_roles):
        seen_roles.append(allowed_roles)
        assert allowed_roles == ["nurse", "doctor"]
        return None, None, (jsonify({"error": "You are not authorized to perform this action"}), 403)

    monkeypatch.setattr(nurse, "get_user_client", deny_receptionist)
    response = _app().test_client().get("/api/nurse/visits")

    assert response.status_code == 403
    assert seen_roles == [["nurse", "doctor"]]
