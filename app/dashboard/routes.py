import json
import os
import uuid

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import GRADES, Answer, Homework, HomeworkAnswer, Question, Result, Test, Theory, TheoryAttempt

bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "..", "static", "uploads")
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp", "svg"}

def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def _save_upload(file) -> str | None:
    """Сохраняет загруженный файл, возвращает имя файла или None."""
    if not file or file.filename == "":
        return None
    if not _allowed_file(file.filename):
        return None
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    ext = file.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(UPLOAD_FOLDER, filename))
    return filename

def _delete_upload(filename: str) -> None:
    """Удаляет файл из папки uploads."""
    try:
        path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass

def _attempt_count(user_id: int, test_id: int) -> int:
    return Result.query.filter_by(user_id=user_id, test_id=test_id).count()

def _can_edit_test(test: Test) -> bool:
    """Учитель может редактировать тест если он автор ИЛИ ввёл пароль редактирования."""
    if test.author_id == current_user.id:
        return True
    if not test.edit_password:
        return False
    unlocked = session.get("edit_unlocked", [])
    return test.id in unlocked

@bp.get("/")
@login_required
def home():
    if current_user.role == "student":
        grade = current_user.grade
        topics = Theory.query.filter_by(grade=grade).order_by(Theory.id).all() if grade else []
        homework = Homework.query.filter_by(grade=grade, is_active=True).order_by(Homework.id).all() if grade else []
        answers = {row.homework_id: row for row in HomeworkAnswer.query.filter_by(user_id=current_user.id).all()}
        waiting = [item for item in homework if item.id not in answers]
        graded = [answers[item.id] for item in homework if item.id in answers and answers[item.id].mark]
        tests = Test.query.filter_by(is_active=True, grade=grade).all() if grade else []
        done_checks = TheoryAttempt.query.filter_by(user_id=current_user.id).count()
        last = (
            Result.query.filter_by(user_id=current_user.id)
            .order_by(Result.finished_at.desc())
            .first()
        )
        return render_template(
            "cabinet.html",
            topics=topics,
            homework=homework,
            answers=answers,
            waiting=waiting,
            graded=graded,
            tests=tests,
            done_checks=done_checks,
            last=last,
            unchecked=[],
        )

    unchecked = (
        HomeworkAnswer.query.filter(HomeworkAnswer.mark.is_(None))
        .order_by(HomeworkAnswer.sent_at.desc())
        .limit(8)
        .all()
    )
    return render_template(
        "cabinet.html",
        topics=Theory.query.order_by(Theory.grade, Theory.id).all(),
        homework=Homework.query.order_by(Homework.grade, Homework.id).all(),
        answers={},
        waiting=[],
        graded=[],
        tests=Test.query.order_by(Test.grade).all(),
        done_checks=0,
        last=None,
        unchecked=unchecked,
    )

@bp.get("/tests")
@login_required
def tests_page():
    grade = None
    if current_user.role == "teacher":
        raw = request.args.get("grade")
        if raw:
            try:
                grade = int(raw)
            except ValueError:
                grade = None
            if grade not in GRADES:
                grade = None
        query = Test.query
        if grade:
            query = query.filter_by(grade=grade)
        tests = query.order_by(Test.grade, Test.created_at.desc()).all()
        return render_template("dashboard_teacher.html", tests=tests, grade=grade, grades=GRADES)

    query = Test.query.filter_by(is_active=True)
    if current_user.grade:
        query = query.filter_by(grade=current_user.grade)
    tests = query.order_by(Test.created_at.desc()).all()
    attempts = {
        r.test_id: _attempt_count(current_user.id, r.test_id)
        for r in Result.query.filter_by(user_id=current_user.id).all()
    }
    last_results = {}
    for r in Result.query.filter_by(user_id=current_user.id).order_by(Result.finished_at.desc()).all():
        if r.test_id not in last_results:
            last_results[r.test_id] = r
    return render_template(
        "dashboard_student.html",
        tests=tests,
        attempts=attempts,
        last_results=last_results,
    )

@bp.get("/test/<int:test_id>/unlock")
@login_required
def test_unlock(test_id: int):
    if current_user.role != "teacher":
        abort(403)
    test = Test.query.get_or_404(test_id)
    return render_template("test_unlock.html", test=test)

@bp.post("/test/<int:test_id>/unlock")
@login_required
def test_unlock_post(test_id: int):
    if current_user.role != "teacher":
        abort(403)
    test = Test.query.get_or_404(test_id)
    pwd = request.form.get("edit_password", "")
    if pwd == test.edit_password:
        unlocked = session.get("edit_unlocked", [])
        if test.id not in unlocked:
            unlocked.append(test.id)
        session["edit_unlocked"] = unlocked
        return redirect(url_for("dashboard.test_edit", test_id=test.id))
    flash("Неверный пароль.", "danger")
    return redirect(url_for("dashboard.test_unlock", test_id=test.id))

@bp.get("/test/new")
@login_required
def test_new():
    if current_user.role != "teacher":
        abort(403)
    return render_template("test_form.html", test=None)

@bp.post("/test/new")
@login_required
def test_new_post():
    if current_user.role != "teacher":
        abort(403)
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Введите название теста.", "danger")
        return redirect(url_for("dashboard.test_new"))

    grade = _int_or_none(request.form.get("grade"))
    if grade not in GRADES:
        flash("Выберите класс с 5 по 9.", "danger")
        return redirect(url_for("dashboard.test_new"))

    test = Test(
        title=title,
        description=(request.form.get("description") or "").strip() or None,
        subject=(request.form.get("subject") or "").strip() or "Математика",
        grade=grade,
        time_limit=_int_or_none(request.form.get("time_limit")),
        max_attempts=_int_or_none(request.form.get("max_attempts")),
        edit_password=(request.form.get("edit_password") or "").strip() or None,
        solution_password=(request.form.get("solution_password") or "").strip() or None,
        author_id=current_user.id,
    )
    db.session.add(test)
    db.session.commit()
    flash("Тест создан. Теперь добавьте вопросы.", "success")
    return redirect(url_for("dashboard.test_edit", test_id=test.id))

@bp.get("/test/<int:test_id>/edit")
@login_required
def test_edit(test_id: int):
    if current_user.role != "teacher":
        abort(403)
    test = Test.query.get_or_404(test_id)
    if not _can_edit_test(test):
        return redirect(url_for("dashboard.test_unlock", test_id=test.id))
    return render_template("test_form.html", test=test)

@bp.post("/test/<int:test_id>/edit")
@login_required
def test_edit_post(test_id: int):
    test = Test.query.get_or_404(test_id)
    if current_user.role != "teacher" or not _can_edit_test(test):
        abort(403)
    test.title = (request.form.get("title") or "").strip() or test.title
    test.description = (request.form.get("description") or "").strip() or None
    test.subject = (request.form.get("subject") or "").strip() or None
    grade = _int_or_none(request.form.get("grade"))
    if grade in GRADES:
        test.grade = grade
    test.time_limit = _int_or_none(request.form.get("time_limit"))
    test.max_attempts = _int_or_none(request.form.get("max_attempts"))

    # Пароли: пустое поле = удалить пароль, непустое = установить новый
    new_ep = (request.form.get("edit_password") or "").strip()
    new_sp = (request.form.get("solution_password") or "").strip()
    test.edit_password = new_ep or None
    test.solution_password = new_sp or None

    db.session.commit()
    flash("Тест обновлён.", "success")
    return redirect(url_for("dashboard.test_edit", test_id=test.id))

@bp.post("/test/<int:test_id>/toggle")
@login_required
def test_toggle(test_id: int):
    test = Test.query.get_or_404(test_id)
    if current_user.role != "teacher":
        abort(403)
    if not _can_edit_test(test):
        flash("Нет доступа. Введите пароль редактирования теста.", "danger")
        return redirect(url_for("dashboard.test_unlock", test_id=test_id))
    test.is_active = not test.is_active
    db.session.commit()
    flash("Статус теста изменён.", "success")
    return redirect(url_for("dashboard.tests_page"))

@bp.post("/test/<int:test_id>/delete")
@login_required
def test_delete(test_id: int):
    test = Test.query.get_or_404(test_id)
    if current_user.role != "teacher":
        abort(403)
    if not _can_edit_test(test):
        flash("Нет доступа. Введите пароль редактирования теста.", "danger")
        return redirect(url_for("dashboard.test_unlock", test_id=test_id))
    db.session.delete(test)
    db.session.commit()
    flash("Тест удалён.", "success")
    return redirect(url_for("dashboard.tests_page"))

@bp.post("/test/<int:test_id>/question/add")
@login_required
def question_add(test_id: int):
    test = Test.query.get_or_404(test_id)
    if current_user.role != "teacher" or not _can_edit_test(test):
        abort(403)

    text = (request.form.get("q_text") or "").strip()
    solution = (request.form.get("q_solution") or "").strip() or None
    points = max(1, int(request.form.get("q_points") or 1))

    if not text:
        flash("Введите текст вопроса.", "danger")
        return redirect(url_for("dashboard.test_edit", test_id=test_id))

    image_file = request.files.get("q_solution_image")
    solution_image = _save_upload(image_file)

    question_img_file = request.files.get("q_question_image")
    question_image = _save_upload(question_img_file)

    question = Question(
        test_id=test_id,
        text=text,
        solution=solution,
        solution_image=solution_image,
        question_image=question_image,
        order_num=len(test.questions) + 1,
        points=points,
    )
    db.session.add(question)
    db.session.flush()

    correct_idx = (request.form.get("a_correct") or "1")
    for i in range(1, 5):
        a_text = (request.form.get(f"a_text_{i}") or "").strip()
        if a_text:
            db.session.add(Answer(
                question_id=question.id,
                text=a_text,
                is_correct=(str(i) == correct_idx),
            ))

    db.session.commit()
    flash("Вопрос добавлен.", "success")
    return redirect(url_for("dashboard.test_edit", test_id=test_id))

@bp.post("/question/<int:q_id>/delete")
@login_required
def question_delete(q_id: int):
    question = Question.query.get_or_404(q_id)
    test = question.test
    if current_user.role != "teacher" or not _can_edit_test(test):
        abort(403)
    # удаляем файлы изображений если есть
    if question.solution_image:
        _delete_upload(question.solution_image)
    if question.question_image:
        _delete_upload(question.question_image)
    db.session.delete(question)
    db.session.commit()
    flash("Вопрос удалён.", "success")
    return redirect(url_for("dashboard.test_edit", test_id=test.id))

@bp.get("/question/<int:q_id>/edit")
@login_required
def question_edit(q_id: int):
    question = Question.query.get_or_404(q_id)
    test = question.test
    if current_user.role != "teacher" or not _can_edit_test(test):
        abort(403)
    return render_template("question_edit.html", question=question, test=test)

@bp.post("/question/<int:q_id>/edit")
@login_required
def question_edit_post(q_id: int):
    question = Question.query.get_or_404(q_id)
    test = question.test
    if current_user.role != "teacher" or not _can_edit_test(test):
        abort(403)

    text = (request.form.get("q_text") or "").strip()
    if text:
        question.text = text
    question.points = max(1, int(request.form.get("q_points") or question.points))
    question.solution = (request.form.get("q_solution") or "").strip() or None

    # Новое изображение к решению
    image_file = request.files.get("q_solution_image")
    new_image = _save_upload(image_file)
    if new_image:
        if question.solution_image:
            _delete_upload(question.solution_image)
        question.solution_image = new_image

    # Удалить изображение решения если поставлена галочка
    if request.form.get("remove_image") and question.solution_image:
        _delete_upload(question.solution_image)
        question.solution_image = None

    # Новое изображение к вопросу
    q_img_file = request.files.get("q_question_image")
    new_q_image = _save_upload(q_img_file)
    if new_q_image:
        if question.question_image:
            _delete_upload(question.question_image)
        question.question_image = new_q_image

    # Удалить изображение вопроса если поставлена галочка
    if request.form.get("remove_question_image") and question.question_image:
        _delete_upload(question.question_image)
        question.question_image = None

    # Обновляем варианты ответов
    correct_idx = (request.form.get("a_correct") or "")
    for answer in question.answers:
        i = str(answer.id)
        new_text = (request.form.get(f"a_text_{i}") or "").strip()
        if new_text:
            answer.text = new_text
        answer.is_correct = (correct_idx == i)

    db.session.commit()
    flash("Вопрос обновлён.", "success")
    return redirect(url_for("dashboard.test_edit", test_id=test.id))

@bp.get("/test/<int:test_id>/results")
@login_required
def test_results(test_id: int):
    test = Test.query.get_or_404(test_id)
    if current_user.role != "teacher" or not _can_edit_test(test):
        abort(403)
    results = Result.query.filter_by(test_id=test_id).order_by(Result.finished_at.desc()).all()
    return render_template("test_results.html", test=test, results=results)

@bp.post("/test/<int:test_id>/check_solution_password")
@login_required
def check_solution_password(test_id: int):
    from flask import jsonify
    test = Test.query.get_or_404(test_id)
    data = request.get_json(silent=True) or {}
    pwd = (data.get("password") or "").strip()
    ok = bool(test.solution_password and pwd == test.solution_password)
    if ok:
        session[f"solution_{test.id}"] = True
    return jsonify({"ok": ok})

@bp.get("/test/<int:test_id>/take")
@login_required
def test_take(test_id: int):
    if current_user.role != "student":
        abort(403)
    test = Test.query.get_or_404(test_id)
    if not test.is_active:
        flash("Этот тест недоступен.", "warning")
        return redirect(url_for("dashboard.tests_page"))
    if current_user.grade and test.grade and test.grade != current_user.grade:
        abort(403)

    attempts = _attempt_count(current_user.id, test_id)
    if test.max_attempts and attempts >= test.max_attempts:
        flash("Вы исчерпали все попытки для этого теста.", "warning")
        last = Result.query.filter_by(user_id=current_user.id, test_id=test_id)\
                           .order_by(Result.finished_at.desc()).first()
        return redirect(url_for("dashboard.result_view", result_id=last.id))

    return render_template("test_take.html", test=test, attempt_num=attempts + 1)

@bp.post("/test/<int:test_id>/submit")
@login_required
def test_submit(test_id: int):
    if current_user.role != "student":
        abort(403)
    test = Test.query.get_or_404(test_id)
    if current_user.grade and test.grade and test.grade != current_user.grade:
        abort(403)

    attempts = _attempt_count(current_user.id, test_id)
    if test.max_attempts and attempts >= test.max_attempts:
        flash("Вы исчерпали все попытки.", "warning")
        return redirect(url_for("dashboard.tests_page"))

    score = 0
    max_score = 0
    answers_map: dict[str, str] = {}

    for question in test.questions:
        max_score += question.points
        chosen_id = request.form.get(f"q_{question.id}")
        answers_map[str(question.id)] = chosen_id or ""
        if chosen_id:
            answer = db.session.get(Answer, int(chosen_id))
            if answer and answer.is_correct:
                score += question.points

    result = Result(
        user_id=current_user.id,
        test_id=test_id,
        score=score,
        max_score=max_score,
        answers_json=json.dumps(answers_map),
    )
    db.session.add(result)
    db.session.commit()
    return redirect(url_for("dashboard.result_view", result_id=result.id))

@bp.get("/result/<int:result_id>")
@login_required
def result_view(result_id: int):
    result = Result.query.get_or_404(result_id)
    if result.user_id != current_user.id and current_user.role != "teacher":
        abort(403)
    answers_map = json.loads(result.answers_json or "{}")
    attempts = _attempt_count(result.user_id, result.test_id)

    # считаем количество правильных ответов
    correct_count = 0
    total_count = len(result.test.questions)
    for q in result.test.questions:
        chosen_id = answers_map.get(str(q.id))
        if chosen_id:
            correct_ans = next((a for a in q.answers if a.is_correct), None)
            if correct_ans and int(chosen_id) == correct_ans.id:
                correct_count += 1

    return render_template(
        "result_view.html",
        result=result,
        answers_map=answers_map,
        attempts=attempts,
        correct_count=correct_count,
        total_count=total_count,
    )

@bp.post("/result/<int:result_id>/unlock_solution")
@login_required
def unlock_solution(result_id: int):
    result = Result.query.get_or_404(result_id)
    if result.user_id != current_user.id and current_user.role != "teacher":
        abort(403)
    test = result.test
    pwd = (request.form.get("solution_password") or "").strip()
    if test.solution_password and pwd == test.solution_password:
        session[f"solution_{test.id}"] = True
        flash("Решения открыты.", "success")
    else:
        flash("Неверный пароль для просмотра решений.", "danger")
    return redirect(url_for("dashboard.result_view", result_id=result_id))

def _int_or_none(val) -> int | None:
    try:
        v = int(str(val).strip())
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None
