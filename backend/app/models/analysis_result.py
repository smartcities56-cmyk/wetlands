from datetime import datetime

from sqlalchemy import DateTime, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AnalysisResult(Base):
    """A cached water-quality analysis result (app/services/result_cache.py).

    Persists across restarts, so each analysis is computed from Sentinel Hub
    once per TTL rather than once per server process.
    """

    __tablename__ = "analysis_results"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
