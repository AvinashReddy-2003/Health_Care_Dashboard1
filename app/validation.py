import re

PATIENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_DESCRIPTION = 500


def validate_patient_id(value):
    if not isinstance(value, str) or not PATIENT_ID_RE.match(value):
        return "patient_id must be 1-64 characters: letters, digits, '_' or '-'"
    return None


def validate_symptom(payload):
    """Return (clean_data, errors). `errors` maps field name -> message."""
    errors = {}
    if not isinstance(payload, dict):
        return None, {"body": "Request body must be a JSON object"}

    patient_id = payload.get("patient_id")
    err = validate_patient_id(patient_id)
    if err:
        errors["patient_id"] = err

    description = payload.get("description")
    if not isinstance(description, str) or not description.strip():
        errors["description"] = "description must be a non-empty string"
    else:
        description = description.strip()
        if len(description) > MAX_DESCRIPTION:
            errors["description"] = f"description must be at most {MAX_DESCRIPTION} characters"

    severity = payload.get("severity")
    # bool is a subclass of int in Python, so reject it explicitly
    if isinstance(severity, bool) or not isinstance(severity, int) or not 1 <= severity <= 10:
        errors["severity"] = "severity must be an integer between 1 and 10"

    if errors:
        return None, errors
    return {"patient_id": patient_id, "description": description, "severity": severity}, {}
