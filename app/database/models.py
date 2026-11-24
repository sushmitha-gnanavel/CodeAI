
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from sqlalchemy import Boolean, ForeignKey, Integer,JSON
#from sqlalchemy.orm import relationship
from app.database.base import Base

class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    owner_id: Mapped[str] = mapped_column(
    String(100),
    nullable=False,
    index=True
    )

    requirements: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    programming_language: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    execution_mode: Mapped[str] = mapped_column(
    String(20),
    nullable=False,
    default="autonomous",
    server_default="autonomous",
    )

    technology_stack: Mapped[dict | None] = mapped_column(
    JSON,
    nullable=True,
    default=None
)

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="stories_pending_review"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )


class UserStory(Base):
    __tablename__ = "user_stories"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    workflow_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="medium"
    )

    approved: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

#this is a test scenario


class TestScenario(Base):
    __tablename__ = "test_scenarios"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    workflow_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_story_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user_stories.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    scenario_id: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="medium"
    )

    preconditions: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list
    )

    steps: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
        default=list
    )

    expected_result: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    approved: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )


class DevelopmentPlanRecord(Base):
    __tablename__ = "development_plans"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    workflow_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workflows.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1
    )

    plan: Mapped[dict] = mapped_column(
        JSON,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="draft"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
