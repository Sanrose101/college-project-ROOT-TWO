from __future__ import annotations

from datetime import datetime
from typing import Literal

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager

UserRole = Literal["student", "teacher"]
GRADES = (5, 6, 7, 8, 9)


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    middle_name = db.Column(db.String(80), nullable=True)
    role = db.Column(db.String(20), nullable=False, index=True)
    grade = db.Column(db.Integer, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    results = db.relationship("Result", back_populates="user", lazy="dynamic", cascade="all, delete-orphan")
    tests = db.relationship("Test", back_populates="author", lazy="dynamic")
    homework_answers = db.relationship("HomeworkAnswer", back_populates="user", lazy="dynamic")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        return " ".join(parts)


class Test(db.Model):
    __tablename__ = "tests"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    subject = db.Column(db.String(100), nullable=True)
    grade = db.Column(db.Integer, nullable=True, index=True)
    time_limit = db.Column(db.Integer, nullable=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    edit_password = db.Column(db.String(255), nullable=True)
    solution_password = db.Column(db.String(255), nullable=True)
    max_attempts = db.Column(db.Integer, nullable=True)

    author = db.relationship("User", back_populates="tests")
    questions = db.relationship("Question", back_populates="test", cascade="all, delete-orphan")
    results = db.relationship("Result", back_populates="test", lazy="dynamic", cascade="all, delete-orphan")


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey("tests.id"), nullable=False)
    text = db.Column(db.Text, nullable=False)
    order_num = db.Column(db.Integer, nullable=False, default=0)
    points = db.Column(db.Integer, nullable=False, default=1)
    solution = db.Column(db.Text, nullable=True)
    solution_image = db.Column(db.String(255), nullable=True)
    question_image = db.Column(db.String(255), nullable=True)

    test = db.relationship("Test", back_populates="questions")
    answers = db.relationship("Answer", back_populates="question", cascade="all, delete-orphan")


class Answer(db.Model):
    __tablename__ = "answers"

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)
    text = db.Column(db.String(500), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)

    question = db.relationship("Question", back_populates="answers")


class Result(db.Model):
    __tablename__ = "results"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    test_id = db.Column(db.Integer, db.ForeignKey("tests.id"), nullable=False)
    score = db.Column(db.Integer, nullable=False, default=0)
    max_score = db.Column(db.Integer, nullable=False, default=0)
    answers_json = db.Column(db.Text, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    user = db.relationship("User", back_populates="results")
    test = db.relationship("Test", back_populates="results")


class Theory(db.Model):
    __tablename__ = "theory"

    id = db.Column(db.Integer, primary_key=True)
    grade = db.Column(db.Integer, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    text = db.Column(db.Text, nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    author = db.relationship("User")
    pages = db.relationship("TheoryPage", back_populates="theory", cascade="all, delete-orphan")
    questions = db.relationship("TheoryQuestion", back_populates="theory", cascade="all, delete-orphan")
    homeworks = db.relationship("Homework", back_populates="theory")


class TheoryPage(db.Model):
    __tablename__ = "theory_pages"

    id = db.Column(db.Integer, primary_key=True)
    theory_id = db.Column(db.Integer, db.ForeignKey("theory.id"), nullable=False)
    order_num = db.Column(db.Integer, nullable=False, default=1)
    title = db.Column(db.String(255), nullable=False)
    text = db.Column(db.Text, nullable=False)

    theory = db.relationship("Theory", back_populates="pages")


class TheoryQuestion(db.Model):
    __tablename__ = "theory_questions"

    id = db.Column(db.Integer, primary_key=True)
    theory_id = db.Column(db.Integer, db.ForeignKey("theory.id"), nullable=False)
    text = db.Column(db.Text, nullable=False)
    order_num = db.Column(db.Integer, nullable=False, default=1)

    theory = db.relationship("Theory", back_populates="questions")
    options = db.relationship("TheoryOption", back_populates="question", cascade="all, delete-orphan")


class TheoryOption(db.Model):
    __tablename__ = "theory_options"

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("theory_questions.id"), nullable=False)
    text = db.Column(db.String(500), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)

    question = db.relationship("TheoryQuestion", back_populates="options")


class TheoryAttempt(db.Model):
    __tablename__ = "theory_attempts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    theory_id = db.Column(db.Integer, db.ForeignKey("theory.id"), nullable=False)
    score = db.Column(db.Integer, nullable=False, default=0)
    max_score = db.Column(db.Integer, nullable=False, default=0)
    answers_json = db.Column(db.Text, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    user = db.relationship("User")
    theory = db.relationship("Theory")


class Homework(db.Model):
    __tablename__ = "homework"

    id = db.Column(db.Integer, primary_key=True)
    grade = db.Column(db.Integer, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    topic = db.Column(db.String(255), nullable=True)
    theory_id = db.Column(db.Integer, db.ForeignKey("theory.id"), nullable=True)
    task_text = db.Column(db.Text, nullable=False)
    file_stored = db.Column(db.String(255), nullable=True)
    file_name = db.Column(db.String(255), nullable=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    author = db.relationship("User")
    theory = db.relationship("Theory", back_populates="homeworks")
    answers = db.relationship("HomeworkAnswer", back_populates="homework", cascade="all, delete-orphan")


class HomeworkAnswer(db.Model):
    __tablename__ = "homework_answers"

    id = db.Column(db.Integer, primary_key=True)
    homework_id = db.Column(db.Integer, db.ForeignKey("homework.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    answer_text = db.Column(db.Text, nullable=True)
    file_stored = db.Column(db.String(255), nullable=True)
    file_name = db.Column(db.String(255), nullable=True)
    mark = db.Column(db.Integer, nullable=True)
    comment = db.Column(db.Text, nullable=True)
    sent_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    homework = db.relationship("Homework", back_populates="answers")
    user = db.relationship("User", back_populates="homework_answers")


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    try:
        uid = int(user_id)
    except ValueError:
        return None
    return db.session.get(User, uid)


Test.questions.property.order_by = (Question.order_num,)
Theory.pages.property.order_by = (TheoryPage.order_num,)
Theory.questions.property.order_by = (TheoryQuestion.order_num,)
