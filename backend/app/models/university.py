"""Tanınan üniversiteler (FR-07, FR-09).

Şimdilik yalnızca ilanın "tek üniversite" kısıtı (FR-09) için gereken kısım var; e-posta
alan adları ve moderatör yönetimi okul e-postası doğrulamasıyla (#29) eklenecek.
"""

import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class University(Base):
    __tablename__ = "universities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True)
