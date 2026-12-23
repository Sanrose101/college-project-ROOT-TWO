import os

import psycopg
from flask import Flask

from app.extensions import db


def register_cli(app: Flask) -> None:
    @app.cli.command("create_db")
    def create_db() -> None:
        """Создаёт базу, если её ещё нет."""
        from dotenv import load_dotenv

        load_dotenv()
        name = os.getenv("DB_NAME", "root_two")
        if not name.replace("_", "").isalnum():
            print("Имя базы должно быть из букв, цифр и _")
            raise SystemExit(1)

        conn = psycopg.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=os.getenv("DB_PORT", "5432"),
            dbname="postgres",
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", ""),
            autocommit=True,
        )
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
        if cur.fetchone():
            print("База уже есть:", name)
        else:
            cur.execute(f'CREATE DATABASE "{name}"')
            print("База создана:", name)
        cur.close()
        conn.close()

    @app.cli.command("create_tables")
    def create_tables() -> None:
        db.create_all()
        print("Таблицы созданы.")

    @app.cli.command("recreate_tables")
    def recreate_tables() -> None:
        db.drop_all()
        db.create_all()
        print("Таблицы пересозданы, старые данные стёрты.")

    @app.cli.command("seed")
    def seed() -> None:
        _seed()


def _seed() -> None:
    from app.lecture_data import HOMEWORK, LECTURES, TESTS
    from app.models import (
        Answer,
        Homework,
        HomeworkAnswer,
        Question,
        Test,
        Theory,
        TheoryOption,
        TheoryPage,
        TheoryQuestion,
        User,
    )

    people = [
        dict(email="teacher@root.local", first_name="Ольга", last_name="Смирнова",
             middle_name="Игоревна", role="teacher", grade=None, password="teacher123"),
        dict(email="student5@root.local", first_name="Илья", last_name="Козлов",
             middle_name=None, role="student", grade=5, password="student123"),
        dict(email="student7@root.local", first_name="Аня", last_name="Морозова",
             middle_name="Павловна", role="student", grade=7, password="student123"),
        dict(email="student9@root.local", first_name="Кирилл", last_name="Орлов",
             middle_name=None, role="student", grade=9, password="student123"),
    ]
    users = {}
    for row in people:
        user = User.query.filter_by(email=row["email"]).first()
        if not user:
            user = User(
                email=row["email"],
                username=row["email"],
                first_name=row["first_name"],
                last_name=row["last_name"],
                middle_name=row["middle_name"],
                role=row["role"],
                grade=row["grade"],
            )
            user.set_password(row["password"])
            db.session.add(user)
            db.session.flush()
            print("пользователь:", row["email"])
        users[row["email"]] = user

    teacher = users["teacher@root.local"]

    from app.models import TheoryPage, TheoryQuestion, TheoryOption

    for lesson in LECTURES:
        grade = lesson["grade"]
        title = lesson["title"]
        pages = lesson["pages"]
        check_questions = lesson.get("check", [])
        exists = Theory.query.filter_by(title=title, grade=grade).first()
        if exists:
            continue
        theory = Theory(
            grade=grade,
            title=title,
            text=pages[0]["text"][:400] if pages else "",
            author_id=teacher.id
        )
        db.session.add(theory)
        db.session.flush()
        for num, p in enumerate(pages, 1):
            db.session.add(TheoryPage(
                theory_id=theory.id,
                order_num=num,
                title=p["title"],
                text=p["text"],
            ))
        for qnum, q in enumerate(check_questions, 1):
            question = TheoryQuestion(
                theory_id=theory.id,
                text=q["text"],
                order_num=qnum,
            )
            db.session.add(question)
            db.session.flush()
            for opt_text, opt_ok in q["answers"]:
                db.session.add(TheoryOption(
                    question_id=question.id,
                    text=opt_text,
                    is_correct=opt_ok,
                ))
        print("теория:", grade, title)

    homework_by_title = {}
    for item in HOMEWORK:
        grade, title, topic, task = item[0], item[1], item[2], item[3]
        hw = Homework.query.filter_by(title=title, grade=grade).first()
        if not hw:
            hw = Homework(grade=grade, title=title, task_text=task, author_id=teacher.id)
            db.session.add(hw)
            db.session.flush()
            print("домашка:", grade, title)
        homework_by_title[title] = hw

    shop = homework_by_title.get("Сдача в магазине")
    pupil5 = users["student5@root.local"]
    if shop and not HomeworkAnswer.query.filter_by(homework_id=shop.id, user_id=pupil5.id).first():
        db.session.add(HomeworkAnswer(
            homework_id=shop.id,
            user_id=pupil5.id,
            answer_text="3 тетради это 54, две ручки 24. Вместе 78. Сотка минус 78, сдача 22 рубля.",
        ))

    eq = homework_by_title.get("Линейное уравнение")
    pupil7 = users["student7@root.local"]
    if eq and not HomeworkAnswer.query.filter_by(homework_id=eq.id, user_id=pupil7.id).first():
        db.session.add(HomeworkAnswer(
            homework_id=eq.id,
            user_id=pupil7.id,
            answer_text="3x = 15, x = 5. Подставил: 3*5 - 4 = 11, сходится.",
            mark=5,
            comment="Верно, проверка на месте.",
        ))

    for item in TESTS:
        exists = Test.query.filter_by(title=item["title"], author_id=teacher.id).first()
        if exists:
            continue
        test = Test(
            title=item["title"],
            description=item["description"],
            subject="Математика",
            grade=item["grade"],
            time_limit=item["time_limit"],
            author_id=teacher.id,
            is_active=True,
            edit_password=item["edit_password"],
            solution_password=item["solution_password"],
            max_attempts=3,
        )
        db.session.add(test)
        db.session.flush()
        for num, question in enumerate(item["questions"], 1):
            q = Question(
                test_id=test.id,
                text=question["text"],
                order_num=num,
                points=question["points"],
                solution=question["solution"],
            )
            db.session.add(q)
            db.session.flush()
            for text, ok in question["answers"]:
                db.session.add(Answer(question_id=q.id, text=text, is_correct=ok))
        print("тест:", item["title"])

    db.session.commit()
    print("Готово, данные на месте.")

