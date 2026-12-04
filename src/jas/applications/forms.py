"""Validation for manually entered application records."""

from datetime import date
from urllib.parse import urlsplit

STATUS_OPTIONS = ("Applied", "Screening", "Interview", "Offer", "Rejected", "Withdrawn")
LIMITS = {
    "company": 200,
    "role": 200,
    "applied_on": 10,
    "status": 20,
    "posting_url": 2000,
    "job_ad": 100_000,
    "notes": 20_000,
}


def safe_posting_url(value: str) -> bool:
    if any(char.isspace() or ord(char) < 32 or char == "\\" for char in value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme in {"http", "https"} and bool(url.hostname)
    except ValueError:
        return False


def validate(raw: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    values = {
        field: raw.get(field, "") if field == "job_ad" else raw.get(field, "").strip()
        for field in LIMITS
    }
    errors = {
        field: f"Use no more than {limit:,} characters."
        for field, limit in LIMITS.items()
        if len(values[field]) > limit
    }
    for field in ("company", "role"):
        if not values[field]:
            errors[field] = f"Enter the {field}."
    try:
        applied_on = date.fromisoformat(values["applied_on"])
        if applied_on.isoformat() != values["applied_on"]:
            raise ValueError
    except ValueError:
        errors["applied_on"] = "Enter a date in YYYY-MM-DD format."
    if values["status"] not in STATUS_OPTIONS:
        errors["status"] = "Choose an application status."
    if values["posting_url"] and not safe_posting_url(values["posting_url"]):
        errors["posting_url"] = "Enter a full http or https link."
    return values, errors
