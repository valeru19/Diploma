from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Общая SQLAlchemy base-нода, от которой наследуются все ORM-модели проекта."""
