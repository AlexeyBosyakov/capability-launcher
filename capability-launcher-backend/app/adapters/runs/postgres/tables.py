from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infra.postgres import Base


class RunRow(Base):
    __tablename__ = "runs"
    __table_args__ = (
        Index("ix_runs_capability_id_created_at", "capability_id", "created_at"),
        Index("ix_runs_status", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    capability_id: Mapped[UUID] = mapped_column(ForeignKey("capabilities.id", ondelete="CASCADE"))
    status: Mapped[str]
    result: Mapped[dict[str, Any] | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
