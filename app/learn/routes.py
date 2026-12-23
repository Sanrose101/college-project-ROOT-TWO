import json
import os

from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.files import UPLOAD_DIR, safe_stored_name, save_word
from app.models import (
    GRADES,
    Homework,
    HomeworkAnswer,
    Theory,
    TheoryAttempt,
    TheoryOption,
    TheoryPage,
    TheoryQuestion,
)

bp = Blueprint("learn", __name__, url_prefix="/learn")


def _grade_filter():
    if current_user.role == "student":
        return current_user.grade
    raw = request.args.get("grade")
    if not raw:
        return None
    try:
        grade = int(raw)
    except ValueError:
        return None
    if grade not in GRADES:
        return None
    return grade


def _teacher():
    if current_user.role != "teacher":
        abort(403)


@bp.get("/theory")
@login_required
def theory_list():
    grade = _grade_filter()
    query = Theory.query
    if grade:
        query = query.filter_by(grade=grade)
    topics = query.order_by(Theory.grade, Theory.id).all()
    return render_template("theory_list.html", topics=topics, grade=grade, grades=GRADES)


@bp.get("/theory/new")
@login_required
def theory_new():
    _teacher()
    return render_template("theory_form.html", topic=None, grades=GRADES)


def _read_pages():
    pages = []
    i = 1
    while True:
        title = (request.form.get(f"page_title_{i}") or "").strip()
        text = (request.form.get(f"page_text_{i}") or "").strip()
        if not text and i > 50:
            break
        if text:
            pages.append((title or f"Страница {len(pages) + 1}", text))
        i += 1
    return pages


def _save_pages(topic, pages):
    for old in list(topic.pages):
        db.session.delete(old)
    for num, (title, text) in enumerate(pages, 1):
        db.session.add(TheoryPage(
            theory_id=topic.id,
            order_num=num,
            title=title,
            text=text,
        ))
    topic.text = pages[0][1][:400]


@bp.post("/theory/new")
@login_required
def theory_new_post():
    _teacher()
    title = (request.form.get("title") or "").strip()
    try:
        grade = int(request.form.get("grade") or 0)
    except ValueError:
        grade = 0
    pages = _read_pages()
    if not title or grade not in GRADES or not pages:
        flash("Нужны класс, название и хотя бы одна страница.", "danger")
        return redirect(url_for("learn.theory_new"))
    topic = Theory(grade=grade, title=title, text=pages[0][1][:400], author_id=current_user.id)
    db.session.add(topic)
    db.session.flush()
    _save_pages(topic, pages)
    db.session.commit()
    flash("Тема добавлена.", "success")
    return redirect(url_for("learn.theory_open", topic_id=topic.id))


@bp.get("/theory/<int:topic_id>")
@login_required
def theory_open(topic_id: int):
    topic = Theory.query.get_or_404(topic_id)
    if current_user.role == "student" and current_user.grade and topic.grade != current_user.grade:
        abort(403)

    pages = list(topic.pages)
    part = request.args.get("part") or "page"
    if part not in ("page", "task", "check"):
        part = "page"
    try:
        page_num = int(request.args.get("page") or 1)
    except ValueError:
        page_num = 1
    if pages and part == "page":
        page_num = min(max(page_num, 1), len(pages))
    current = None
    if pages and part == "page":
        current = pages[page_num - 1]

    task = next((item for item in topic.homeworks if item.is_active or current_user.role == "teacher"), None)
    attempt = None
    chosen = {}
    if current_user.role == "student":
        attempt = (
            TheoryAttempt.query.filter_by(user_id=current_user.id, theory_id=topic.id)
            .order_by(TheoryAttempt.finished_at.desc())
            .first()
        )
        if attempt and attempt.answers_json:
            chosen = json.loads(attempt.answers_json)

    return render_template(
        "theory_open.html",
        topic=topic,
        pages=pages,
        part=part,
        page_num=page_num,
        current=current,
        task=task,
        attempt=attempt,
        chosen=chosen,
    )


@bp.get("/theory/<int:topic_id>/edit")
@login_required
def theory_edit(topic_id: int):
    _teacher()
    topic = Theory.query.get_or_404(topic_id)
    return render_template("theory_form.html", topic=topic, grades=GRADES)


@bp.post("/theory/<int:topic_id>/edit")
@login_required
def theory_edit_post(topic_id: int):
    _teacher()
    topic = Theory.query.get_or_404(topic_id)
    title = (request.form.get("title") or "").strip()
    try:
        grade = int(request.form.get("grade") or 0)
    except ValueError:
        grade = 0
    pages = _read_pages()
    if not title or grade not in GRADES or not pages:
        flash("Нужны класс, название и хотя бы одна страница.", "danger")
        return redirect(url_for("learn.theory_edit", topic_id=topic.id))
    topic.title = title
    topic.grade = grade
    _save_pages(topic, pages)
    db.session.commit()
    flash("Тема сохранена.", "success")
    return redirect(url_for("learn.theory_open", topic_id=topic.id))


@bp.post("/theory/<int:topic_id>/delete")
@login_required
def theory_delete(topic_id: int):
    _teacher()
    topic = Theory.query.get_or_404(topic_id)
    Homework.query.filter_by(theory_id=topic.id).update({"theory_id": None})
    TheoryAttempt.query.filter_by(theory_id=topic.id).delete()
    db.session.delete(topic)
    db.session.commit()
    flash("Тема удалена.", "success")
    return redirect(url_for("learn.theory_list"))


@bp.post("/theory/<int:topic_id>/check")
@login_required
def theory_check(topic_id: int):
    if current_user.role != "student":
        abort(403)
    topic = Theory.query.get_or_404(topic_id)
    if current_user.grade and topic.grade != current_user.grade:
        abort(403)

    score = 0
    chosen = {}
    questions = list(topic.questions)
    for question in questions:
        picked = request.form.get(f"q_{question.id}") or ""
        chosen[str(question.id)] = picked
        if picked:
            option = db.session.get(TheoryOption, int(picked))
            if option and option.question_id == question.id and option.is_correct:
                score += 1

    attempt = TheoryAttempt(
        user_id=current_user.id,
        theory_id=topic.id,
        score=score,
        max_score=len(questions),
        answers_json=json.dumps(chosen),
    )
    db.session.add(attempt)
    db.session.commit()
    flash(f"Проверка: {score} из {len(questions)}.", "success")
    return redirect(url_for("learn.theory_open", topic_id=topic.id, part="check"))


@bp.get("/homework")
@login_required
def homework_list():
    grade = _grade_filter()
    query = Homework.query
    if current_user.role == "student":
        query = query.filter_by(is_active=True)
    if grade:
        query = query.filter_by(grade=grade)
    items = query.order_by(Homework.grade, Homework.id).all()

    my_answers = {}
    if current_user.role == "student":
        rows = HomeworkAnswer.query.filter_by(user_id=current_user.id).all()
        my_answers = {row.homework_id: row for row in rows}

    return render_template(
        "homework_list.html",
        items=items,
        grade=grade,
        grades=GRADES,
        my_answers=my_answers,
    )


@bp.get("/homework/new")
@login_required
def homework_new():
    _teacher()
    return render_template("homework_form.html", item=None, grades=GRADES)


@bp.post("/homework/new")
@login_required
def homework_new_post():
    _teacher()
    title = (request.form.get("title") or "").strip()
    task_text = (request.form.get("task_text") or "").strip()
    try:
        grade = int(request.form.get("grade") or 0)
    except ValueError:
        grade = 0
    topic_name = (request.form.get("topic") or "").strip() or None
    if not title or not task_text or grade not in GRADES:
        flash("Заполните класс, название и условие.", "danger")
        return redirect(url_for("learn.homework_new"))
    stored, original = save_word(request.files.get("task_file"))
    if request.files.get("task_file") and request.files.get("task_file").filename and not stored:
        flash("Задание прикладывается файлом Word: doc или docx.", "danger")
        return redirect(url_for("learn.homework_new"))
    linked = None
    if topic_name:
        linked = Theory.query.filter_by(grade=grade, title=topic_name).first()
    item = Homework(
        grade=grade,
        title=title,
        topic=topic_name,
        theory_id=linked.id if linked else None,
        task_text=task_text,
        file_stored=stored,
        file_name=original,
        author_id=current_user.id,
    )
    db.session.add(item)
    db.session.commit()
    flash("Домашнее задание добавлено.", "success")
    return redirect(url_for("learn.homework_open", homework_id=item.id))


@bp.get("/homework/<int:homework_id>")
@login_required
def homework_open(homework_id: int):
    item = Homework.query.get_or_404(homework_id)
    if current_user.role == "student":
        if not item.is_active:
            flash("Это задание скрыто.", "warning")
            return redirect(url_for("learn.homework_list"))
        if current_user.grade and item.grade != current_user.grade:
            abort(403)
        answer = HomeworkAnswer.query.filter_by(homework_id=item.id, user_id=current_user.id).first()
        return render_template("homework_open.html", item=item, answer=answer, answers=None)

    answers = HomeworkAnswer.query.filter_by(homework_id=item.id).order_by(HomeworkAnswer.sent_at.desc()).all()
    return render_template("homework_open.html", item=item, answer=None, answers=answers)


@bp.post("/homework/<int:homework_id>/edit")
@login_required
def homework_edit_post(homework_id: int):
    _teacher()
    item = Homework.query.get_or_404(homework_id)
    title = (request.form.get("title") or "").strip()
    task_text = (request.form.get("task_text") or "").strip()
    try:
        grade = int(request.form.get("grade") or item.grade)
    except ValueError:
        grade = item.grade
    topic_name = (request.form.get("topic") or "").strip()
    if title:
        item.title = title
    if task_text:
        item.task_text = task_text
    if topic_name:
        item.topic = topic_name
        linked = Theory.query.filter_by(grade=item.grade, title=topic_name).first()
        item.theory_id = linked.id if linked else item.theory_id
    if grade in GRADES:
        item.grade = grade
    stored, original = save_word(request.files.get("task_file"))
    upload = request.files.get("task_file")
    if upload and upload.filename and not stored:
        flash("Нужен файл Word: doc или docx.", "danger")
        return redirect(url_for("learn.homework_edit", homework_id=item.id))
    if stored:
        _remove_stored(item.file_stored)
        item.file_stored = stored
        item.file_name = original
    db.session.commit()
    flash("Задание сохранено.", "success")
    return redirect(url_for("learn.homework_open", homework_id=item.id))


@bp.get("/homework/<int:homework_id>/edit")
@login_required
def homework_edit(homework_id: int):
    _teacher()
    item = Homework.query.get_or_404(homework_id)
    return render_template("homework_form.html", item=item, grades=GRADES)


@bp.post("/homework/<int:homework_id>/toggle")
@login_required
def homework_toggle(homework_id: int):
    _teacher()
    item = Homework.query.get_or_404(homework_id)
    item.is_active = not item.is_active
    db.session.commit()
    flash("Статус задания изменён.", "success")
    return redirect(url_for("learn.homework_list"))


@bp.post("/homework/<int:homework_id>/delete")
@login_required
def homework_delete(homework_id: int):
    _teacher()
    item = Homework.query.get_or_404(homework_id)
    db.session.delete(item)
    db.session.commit()
    flash("Задание удалено.", "success")
    return redirect(url_for("learn.homework_list"))


@bp.post("/homework/<int:homework_id>/send")
@login_required
def homework_send(homework_id: int):
    if current_user.role != "student":
        abort(403)
    item = Homework.query.get_or_404(homework_id)
    if not item.is_active:
        abort(403)
    if current_user.grade and item.grade != current_user.grade:
        abort(403)

    text = (request.form.get("answer_text") or "").strip() or None
    stored, original = save_word(request.files.get("answer_file"))
    upload = request.files.get("answer_file")
    if upload and upload.filename and not stored:
        flash("Ответ прикладывается файлом Word: doc или docx.", "danger")
        return redirect(url_for("learn.homework_open", homework_id=item.id))
    if not text and not stored:
        flash("Прикрепи файл Word или напиши решение.", "danger")
        return redirect(url_for("learn.homework_open", homework_id=item.id))

    answer = HomeworkAnswer.query.filter_by(homework_id=item.id, user_id=current_user.id).first()
    if answer and answer.mark is not None:
        flash("Учитель уже поставил оценку, менять ответ нельзя.", "warning")
        return redirect(url_for("learn.homework_open", homework_id=item.id))

    if answer:
        answer.answer_text = text or answer.answer_text
        answer.comment = None
        if stored:
            _remove_stored(answer.file_stored)
            answer.file_stored = stored
            answer.file_name = original
    else:
        answer = HomeworkAnswer(
            homework_id=item.id,
            user_id=current_user.id,
            answer_text=text,
            file_stored=stored,
            file_name=original,
        )
        db.session.add(answer)
    db.session.commit()
    flash("Ответ отправлен.", "success")
    return redirect(url_for("learn.homework_open", homework_id=item.id))


@bp.post("/homework/answer/<int:answer_id>/check")
@login_required
def homework_check(answer_id: int):
    _teacher()
    answer = HomeworkAnswer.query.get_or_404(answer_id)
    try:
        mark = int(request.form.get("mark") or 0)
    except ValueError:
        mark = 0
    if mark < 2 or mark > 5:
        flash("Оценка от 2 до 5.", "danger")
        return redirect(url_for("learn.homework_open", homework_id=answer.homework_id))
    answer.mark = mark
    answer.comment = (request.form.get("comment") or "").strip() or None
    db.session.commit()
    flash("Оценка сохранена.", "success")
    return redirect(url_for("learn.homework_open", homework_id=answer.homework_id))


def _remove_stored(name):
    if not name or not safe_stored_name(name):
        return
    path = os.path.join(UPLOAD_DIR, name)
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


@bp.get("/file/<name>")
@login_required
def download_file(name: str):
    if not safe_stored_name(name):
        abort(404)
    homework = Homework.query.filter_by(file_stored=name).first()
    answer = HomeworkAnswer.query.filter_by(file_stored=name).first()
    original = None
    if homework:
        if current_user.role == "student":
            if not homework.is_active or (current_user.grade and homework.grade != current_user.grade):
                abort(403)
        original = homework.file_name
    elif answer:
        owner = answer.user_id == current_user.id
        if current_user.role != "teacher" and not owner:
            abort(403)
        original = answer.file_name
    else:
        abort(404)
    path = os.path.join(UPLOAD_DIR, name)
    if not os.path.exists(path):
        abort(404)
    return send_from_directory(UPLOAD_DIR, name, as_attachment=True, download_name=original or name)
