import re

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from app.extensions import db
from app.models import GRADES, User

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


@bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))
    return render_template("login.html")


@bp.post("/login")
def login_post():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))

    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        flash("Неверный логин или пароль.", "danger")
        return redirect(url_for("auth.login"))

    login_user(user)
    return redirect(url_for("dashboard.home"))


@bp.post("/logout")
def logout_post():
    logout_user()
    return redirect(url_for("main.index"))


@bp.post("/register")
def register_post():
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    data = request.get_json(silent=True)

    if data:
        email = (data.get("email") or "").strip().lower()
        first_name = (data.get("first_name") or "").strip()
        last_name = (data.get("last_name") or "").strip()
        middle_name = (data.get("middle_name") or "").strip() or None
        role = (data.get("role") or "student").strip()
        password = data.get("password") or ""
        password2 = data.get("password2") or ""
        grade_raw = data.get("grade")
    else:
        email = (request.form.get("email") or "").strip().lower()
        first_name = (request.form.get("first_name") or "").strip()
        last_name = (request.form.get("last_name") or "").strip()
        middle_name = (request.form.get("middle_name") or "").strip() or None
        role = (request.form.get("role") or "student").strip()
        password = request.form.get("password") or ""
        password2 = request.form.get("password2") or ""
        grade_raw = request.form.get("grade")

    def err(msg):
        if is_ajax or data:
            return jsonify({"ok": False, "error": msg})
        flash(msg, "danger")
        return redirect(url_for("auth.login"))

    if not email or not first_name or not last_name:
        return err("Заполните все поля регистрации.")
    if not _is_valid_email(email):
        return err("Введите нормальный email.")
    if role not in ("student", "teacher"):
        return err("Некорректная роль.")

    grade = None
    if role == "student":
        try:
            grade = int(grade_raw)
        except (TypeError, ValueError):
            grade = None
        if grade not in GRADES:
            return err("Выберите класс с 5 по 9.")

    if len(password) < 6:
        return err("Пароль должен быть не короче 6 символов.")
    if password != password2:
        return err("Пароли не совпадают.")
    if User.query.filter_by(email=email).first():
        return err("Такой email уже есть.")

    username = email
    if User.query.filter_by(username=username).first():
        return err("Такой логин уже есть.")

    user = User(
        email=email,
        username=username,
        first_name=first_name,
        last_name=last_name,
        middle_name=middle_name,
        role=role,
        grade=grade,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    if is_ajax or data:
        return jsonify({"ok": True})
    flash("Регистрация прошла. Теперь войдите.", "success")
    return redirect(url_for("auth.login"))
