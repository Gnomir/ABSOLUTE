from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """
    Base user model.
    """
    username: str
    email: str
    role: str = "user"
    is_active: bool = True


class UserCreate(UserBase):
    """
    User creation model.
    """
    password: str


class UserUpdate(BaseModel):
    """
    User update model.
    """
    username: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class User(UserBase):
    """
    User model with database fields.
    """
    id: int
    password_hash: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class UserInDB(User):
    """
    User model for database operations.
    """
    pass


class TokenData(BaseModel):
    """
    Token data model.
    """
    user_id: Optional[int] = None
    username: Optional[str] = None
    role: Optional[str] = None
    scopes: list[str] = []
