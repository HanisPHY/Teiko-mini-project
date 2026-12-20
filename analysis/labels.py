"""How field names and coded values read on screen, shared by the charts and the dashboard.

The database keeps the source data's codes ("yes", "M", "sample_type"); people reading
a chart or a table get words ("Responder", "Male", "Sample type").
"""

from __future__ import annotations

FIELD_LABELS = {
    "condition": "Condition",
    "treatment": "Treatment",
    "sample_type": "Sample type",
    "response": "Response",
    "sex": "Sex",
    "project": "Project",
    "project_id": "Project",
    "day": "Day",
}

_VALUE_LABELS = {
    "response": {"yes": "Responder", "no": "Non-responder"},
    "sex": {"F": "Female", "M": "Male"},
}
UNKNOWN = "Unknown"


def field_label(field: str) -> str:
    return FIELD_LABELS.get(field, field.replace("_", " ").capitalize())


def value_label(field: str, value: object) -> str:
    """The word for a coded value. Missing values, and the SQL's 'unknown', read "Unknown"."""
    if value is None or value == "unknown":
        return UNKNOWN
    return _VALUE_LABELS.get(field, {}).get(str(value), str(value))
