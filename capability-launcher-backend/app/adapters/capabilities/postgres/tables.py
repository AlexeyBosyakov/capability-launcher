from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.postgres import Base


class CapabilityRow(Base):
    __tablename__ = "capabilities"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON)
    env_hash: Mapped[str]
    env_status: Mapped[str] = mapped_column(server_default="building")
    env_error: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
