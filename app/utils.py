"""Validation helpers and auth decorators."""
import math
import re
from datetime import datetime
from functools import wraps

from flask import flash, redirect, session, url_for


class ValidationError(ValueError):
    """Raised for bad user input. The message is safe to show to the user."""


def parse_int(value, field, minimum=None, maximum=None):
    s = str(value).strip() if value is not None else ""
    if isinstance(value, bool) or not re.fullmatch(r"-?\d+", s):
        raise ValidationError(f"{field} must be a whole number.")
    n = int(s)
    if minimum is not None and n < minimum:
        raise ValidationError(f"{field} must be at least {minimum}.")
    if maximum is not None and n > maximum:
        raise ValidationError(f"{field} must be at most {maximum}.")
    return n


def parse_float(value, field, minimum=None, maximum=None):
    try:
        x = float(str(value).strip())
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number.")
    if not math.isfinite(x):
        raise ValidationError(f"{field} must be a number.")
    if minimum is not None and x < minimum:
        raise ValidationError(f"{field} must be at least {minimum}.")
    if maximum is not None and x > maximum:
        raise ValidationError(f"{field} must be at most {maximum}.")
    return x


def parse_date(value, field, required=False):
    s = (value or "").strip()
    if not s:
        if required:
            raise ValidationError(f"{field} is required.")
        return None
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).")
    return s


def clean_text(value, field, max_len=80, required=True):
    s = (value or "").strip()
    if required and not s:
        raise ValidationError(f"{field} is required.")
    if len(s) > max_len:
        raise ValidationError(f"{field} must be at most {max_len} characters.")
    return s


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("main.login"))
        return view(*a, **kw)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("main.login"))
        if session.get("role") != "admin":
            flash("Admin access only.", "error")
            return redirect(url_for("main.dashboard"))
        return view(*a, **kw)
    return wrapped
