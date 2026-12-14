from flask import Blueprint, jsonify, request

from . import db
from .validation import validate_patient_id, validate_symptom

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.post("/symptoms")
def create_symptom():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify(error="Request body must be valid JSON"), 400
    clean, errors = validate_symptom(payload)
    if errors:
        return jsonify(error="Validation failed", details=errors), 400
    log = db.insert_log(**clean)
    return jsonify(message="Symptom logged successfully", log=log), 201


@bp.get("/patients/<patient_id>/symptoms")
def list_symptoms(patient_id):
    err = validate_patient_id(patient_id)
    if err:
        return jsonify(error=err), 400
    return jsonify(patient_id=patient_id, logs=db.list_logs(patient_id))


@bp.get("/patients/<patient_id>/trends")
def trends(patient_id):
    err = validate_patient_id(patient_id)
    if err:
        return jsonify(error=err), 400
    return jsonify(patient_id=patient_id, days=30, points=db.daily_average(patient_id, 30))
