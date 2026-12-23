from flask import Blueprint, render_template

from app.models import Homework, Test, Theory

bp = Blueprint("main", __name__)


@bp.get("/")
def index():
    return render_template(
        "index.html",
        topics=Theory.query.count(),
        homework=Homework.query.filter_by(is_active=True).count(),
        tests=Test.query.filter_by(is_active=True).count(),
    )
