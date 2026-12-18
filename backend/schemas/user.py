"""User schemas."""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field
from models.user import UserRole
from .bot_config import BotConfigSummary


class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: UserRole = UserRole.USER


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    lighter_api_key_index: Optional[int] = None
    lighter_api_private_key: Optional[str] = None
    lighter_account_index: Optional[int] = 0


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    lighter_api_key_index: Optional[int] = None
    lighter_api_private_key: Optional[str] = None
    lighter_account_index: Optional[int] = None
    preferences: Optional[dict] = None


class UserResponse(UserBase):
    id: int
    is_active: bool
    is_verified: bool
    lighter_api_key_index: Optional[int] = None
    lighter_account_index: Optional[int] = None
    preferences: dict = {}
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserWithConfigs(UserResponse):
    bot_configs: List[BotConfigSummary] = []


class UserListResponse(BaseModel):
    users: List[UserResponse]
    total: int
    page: int
    page_size: int