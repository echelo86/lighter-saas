"""User model."""
import enum
from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, DateTime, Enum, Boolean, Text, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON

from db.base import Base


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    USER = "user"
    VIEWER = "viewer"


class User(Base):
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.USER, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # API Keys for Lighter (encrypted)
    lighter_api_key_index: Mapped[Optional[int]] = mapped_column(nullable=True)
    lighter_api_private_key_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lighter_account_index: Mapped[Optional[int]] = mapped_column(default=0, nullable=True)
    
    # Preferences
    preferences: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    bot_configs: Mapped[List["BotConfig"]] = relationship("BotConfig", back_populates="owner", cascade="all, delete-orphan")
    positions: Mapped[List["Position"]] = relationship("Position", back_populates="owner", cascade="all, delete-orphan")
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="owner", cascade="all, delete-orphan")
    backtest_runs: Mapped[List["BacktestRun"]] = relationship("BacktestRun", back_populates="owner", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index("ix_users_email_active", "email", "is_active"),
    )
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"