"""
User Preferences Model - Store web platform settings in PostgreSQL

Replaces localStorage usage in web-platform for:
- Theme preferences (light/dark/system)
- Language settings
- Notification preferences
- UI customizations
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.sql import func

from api.db.database import Base


class UserPreferences(Base):
    """User interface preferences and settings.
    
    Replaces localStorage 'user_preferences' key from web-platform.
    Synced between frontend and backend for consistent experience.
    """
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    
    # Appearance
    theme = Column(String(20), default="system", nullable=False)  # light, dark, system
    language = Column(String(10), default="en", nullable=False)  # en, uk, etc.
    
    # Notifications
    email_notifications = Column(Boolean, default=True, nullable=False)
    job_completion_alerts = Column(Boolean, default=True, nullable=False)
    security_alerts = Column(Boolean, default=True, nullable=False)
    billing_notifications = Column(Boolean, default=True, nullable=False)
    
    # UI Customizations (flexible JSON for future features)
    ui_settings = Column(JSON, nullable=True)
    # Example: {
    #   "sidebar_collapsed": false,
    #   "dashboard_layout": "grid",
    #   "default_module": "pharma",
    #   "items_per_page": 50
    # }
    
    # Dashboard Configuration
    dashboard_config = Column(JSON, nullable=True)
    # Example: {
    #   "widgets": ["performance", "usage", "errors"],
    #   "refresh_interval": 30,
    #   "default_time_range": "7d"
    # }
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_user_preferences_user", "user_id"),
    )
