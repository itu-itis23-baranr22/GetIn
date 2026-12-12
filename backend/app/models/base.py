"""Tüm ORM modellerinin ortak tabanı."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
