import os

from dotenv import load_dotenv


class Config:
    def __init__(self) -> None:
        load_dotenv()

        db_host = os.getenv("DB_HOST", "localhost")
        db_port = os.getenv("DB_PORT", "5432")
        db_name = os.getenv("DB_NAME", "root_two")
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASSWORD", "")

        self.SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
        self.SQLALCHEMY_DATABASE_URI = (
            f"postgresql+psycopg://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        )
        self.SQLALCHEMY_TRACK_MODIFICATIONS = False
