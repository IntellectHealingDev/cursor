"""
Database Models for Orchestrator AI

This module provides database models and utilities for the template system,
including user management, audit logging, and database operations.
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from enum import Enum
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, JSON, ForeignKey, Table
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.exc import IntegrityError, NoResultFound
from pydantic import BaseModel, Field, EmailStr, validator
import jwt
import bcrypt
import secrets
import json
import logging
from pathlib import Path

# Configure logging
logger = logging.getLogger(__name__)

# SQLAlchemy Base
Base = declarative_base()

# Association table for user permissions
user_permissions = Table(
    'user_permissions',
    Base.metadata,
    Column('user_id', String(36), ForeignKey('users.id'), primary_key=True),
    Column('permission', String(50), primary_key=True)
)

# Association table for user roles
user_roles = Table(
    'user_roles',
    Base.metadata,
    Column('user_id', String(36), ForeignKey('users.id'), primary_key=True),
    Column('role', String(50), primary_key=True)
)

class UserRole(str, Enum):
    """User roles enumeration."""
    ADMIN = "admin"
    USER = "user"
    MODERATOR = "moderator"
    GUEST = "guest"

class Permission(str, Enum):
    """Permission enumeration."""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"
    MODERATE = "moderate"

class AuditLogLevel(str, Enum):
    """Audit log levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

class User(Base):
    """User model for authentication and authorization."""
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_login = Column(DateTime, nullable=True)
    last_logout = Column(DateTime, nullable=True)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    
    # Relationships
    roles = relationship("UserRole", secondary=user_roles, backref="users")
    permissions = relationship("Permission", secondary=user_permissions, backref="users")
    audit_logs = relationship("AuditLog", back_populates="user")
    tokens = relationship("TokenBlacklist", back_populates="user")

class TokenBlacklist(Base):
    """Token blacklist for logout functionality."""
    __tablename__ = "token_blacklist"
    
    id = Column(String(36), primary_key=True)
    token = Column(String(500), unique=True, nullable=False, index=True)
    user_id = Column(String(36), ForeignKey('users.id'), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reason = Column(String(100), nullable=True)  # logout, security, etc.
    
    # Relationships
    user = relationship("User", back_populates="tokens")

class AuditLog(Base):
    """Audit log for security and compliance."""
    __tablename__ = "audit_logs"
    
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey('users.id'), nullable=True)
    action = Column(String(100), nullable=False)
    resource = Column(String(100), nullable=True)
    resource_id = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    level = Column(String(20), default=AuditLogLevel.INFO, nullable=False)
    details = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="audit_logs")

# Pydantic models for API
class UserCreate(BaseModel):
    """Model for creating a new user."""
    username: str = Field(..., min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8)
    roles: List[UserRole] = Field(default=[UserRole.USER])
    permissions: List[Permission] = Field(default=[])

class UserUpdate(BaseModel):
    """Model for updating a user."""
    username: Optional[str] = Field(None, min_length=3, max_length=100)
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    roles: Optional[List[UserRole]] = None
    permissions: Optional[List[Permission]] = None

class UserResponse(BaseModel):
    """Model for user response."""
    id: str
    username: str
    email: str
    is_active: bool
    is_verified: bool
    roles: List[UserRole]
    permissions: List[Permission]
    created_at: datetime
    last_login: Optional[datetime] = None
    last_logout: Optional[datetime] = None

class AuditLogCreate(BaseModel):
    """Model for creating audit log entry."""
    user_id: Optional[str] = None
    action: str
    resource: Optional[str] = None
    resource_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    level: AuditLogLevel = AuditLogLevel.INFO
    details: Optional[Dict[str, Any]] = None

class DatabaseManager:
    """Database manager for handling database operations."""
    
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.engine = None
        self.async_session_maker = None
        self._setup_engine()
    
    def _setup_engine(self):
        """Setup database engine and session maker."""
        self.engine = create_async_engine(
            self.database_url,
            echo=False,
            pool_pre_ping=True,
            pool_recycle=3600
        )
        self.async_session_maker = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    
    async def create_tables(self):
        """Create all database tables."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    
    async def get_session(self) -> AsyncSession:
        """Get database session."""
        return self.async_session_maker()

class UserManager:
    """User management utilities."""
    
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session
        self.logger = logging.getLogger(f"{__name__}.UserManager")
    
    async def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID."""
        try:
            result = await self.db_session.execute(
                select(User).where(User.id == user_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error(f"Error getting user by ID {user_id}: {e}")
            return None
    
    async def get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username."""
        try:
            result = await self.db_session.execute(
                select(User).where(User.username == username)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error(f"Error getting user by username {username}: {e}")
            return None
    
    async def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email."""
        try:
            result = await self.db_session.execute(
                select(User).where(User.email == email)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            self.logger.error(f"Error getting user by email {email}: {e}")
            return None
    
    async def create_user(self, user_data: UserCreate) -> Optional[User]:
        """Create a new user."""
        try:
            # Check if user already exists
            existing_user = await self.get_user_by_username(user_data.username)
            if existing_user:
                raise ValueError(f"Username {user_data.username} already exists")
            
            existing_email = await self.get_user_by_email(user_data.email)
            if existing_email:
                raise ValueError(f"Email {user_data.email} already exists")
            
            # Hash password
            password_hash = self._hash_password(user_data.password)
            
            # Create user
            user = User(
                id=secrets.token_urlsafe(16),
                username=user_data.username,
                email=user_data.email,
                password_hash=password_hash,
                roles=user_data.roles,
                permissions=user_data.permissions
            )
            
            self.db_session.add(user)
            await self.db_session.commit()
            await self.db_session.refresh(user)
            
            return user
            
        except Exception as e:
            await self.db_session.rollback()
            self.logger.error(f"Error creating user: {e}")
            raise
    
    async def update_user(self, user_id: str, user_data: UserUpdate) -> Optional[User]:
        """Update user information."""
        try:
            user = await self.get_user_by_id(user_id)
            if not user:
                raise ValueError(f"User {user_id} not found")
            
            # Update fields
            if user_data.username is not None:
                user.username = user_data.username
            if user_data.email is not None:
                user.email = user_data.email
            if user_data.is_active is not None:
                user.is_active = user_data.is_active
            if user_data.is_verified is not None:
                user.is_verified = user_data.is_verified
            if user_data.roles is not None:
                user.roles = user_data.roles
            if user_data.permissions is not None:
                user.permissions = user_data.permissions
            
            user.updated_at = datetime.utcnow()
            
            await self.db_session.commit()
            await self.db_session.refresh(user)
            
            return user
            
        except Exception as e:
            await self.db_session.rollback()
            self.logger.error(f"Error updating user {user_id}: {e}")
            raise
    
    async def update_last_login(self, user_id: str):
        """Update user's last login timestamp."""
        try:
            result = await self.db_session.execute(
                update(User)
                .where(User.id == user_id)
                .values(
                    last_login=datetime.utcnow(),
                    failed_login_attempts=0,
                    locked_until=None
                )
            )
            await self.db_session.commit()
        except Exception as e:
            self.logger.error(f"Error updating last login for user {user_id}: {e}")
    
    async def update_last_logout(self, user_id: str):
        """Update user's last logout timestamp."""
        try:
            result = await self.db_session.execute(
                update(User)
                .where(User.id == user_id)
                .values(last_logout=datetime.utcnow())
            )
            await self.db_session.commit()
        except Exception as e:
            self.logger.error(f"Error updating last logout for user {user_id}: {e}")
    
    def _hash_password(self, password: str) -> str:
        """Hash password using bcrypt."""
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify password using bcrypt."""
        try:
            return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
        except Exception:
            return False

class TokenManager:
    """Token management utilities."""
    
    def __init__(self, db_session: AsyncSession, secret_key: str):
        self.db_session = db_session
        self.secret_key = secret_key
        self.logger = logging.getLogger(f"{__name__}.TokenManager")
    
    def create_access_token(self, user_id: str, username: str, roles: List[str], permissions: List[str], expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT access token."""
        to_encode = {
            "sub": username,
            "user_id": user_id,
            "roles": roles,
            "permissions": permissions,
            "iat": datetime.utcnow()
        }
        
        if expires_delta:
            to_encode["exp"] = datetime.utcnow() + expires_delta
        else:
            to_encode["exp"] = datetime.utcnow() + timedelta(minutes=30)
        
        return jwt.encode(to_encode, self.secret_key, algorithm="HS256")
    
    def create_refresh_token(self) -> str:
        """Create a secure refresh token."""
        return secrets.token_urlsafe(32)
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify and decode JWT token."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=["HS256"])
            return payload
        except jwt.ExpiredSignatureError:
            self.logger.warning("Token has expired")
            return None
        except jwt.JWTError as e:
            self.logger.error(f"JWT error: {e}")
            return None
    
    async def blacklist_token(self, token: str, user_id: str, reason: str = "logout"):
        """Add token to blacklist."""
        try:
            # Decode token to get expiration
            payload = self.verify_token(token)
            if not payload:
                return
            
            expires_at = datetime.fromtimestamp(payload["exp"])
            
            blacklisted_token = TokenBlacklist(
                id=secrets.token_urlsafe(16),
                token=token,
                user_id=user_id,
                expires_at=expires_at,
                reason=reason
            )
            
            self.db_session.add(blacklisted_token)
            await self.db_session.commit()
            
        except Exception as e:
            await self.db_session.rollback()
            self.logger.error(f"Error blacklisting token: {e}")
    
    async def is_token_blacklisted(self, token: str) -> bool:
        """Check if token is blacklisted."""
        try:
            result = await self.db_session.execute(
                select(TokenBlacklist).where(TokenBlacklist.token == token)
            )
            return result.scalar_one_or_none() is not None
        except Exception as e:
            self.logger.error(f"Error checking token blacklist: {e}")
            return False
    
    async def cleanup_expired_tokens(self):
        """Clean up expired blacklisted tokens."""
        try:
            result = await self.db_session.execute(
                delete(TokenBlacklist).where(TokenBlacklist.expires_at < datetime.utcnow())
            )
            await self.db_session.commit()
            self.logger.info(f"Cleaned up {result.rowcount} expired tokens")
        except Exception as e:
            await self.db_session.rollback()
            self.logger.error(f"Error cleaning up expired tokens: {e}")

class AuditLogger:
    """Audit logging utilities."""
    
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session
        self.logger = logging.getLogger(f"{__name__}.AuditLogger")
    
    async def log_action(self, audit_data: AuditLogCreate):
        """Log an audit action."""
        try:
            audit_log = AuditLog(
                id=secrets.token_urlsafe(16),
                user_id=audit_data.user_id,
                action=audit_data.action,
                resource=audit_data.resource,
                resource_id=audit_data.resource_id,
                ip_address=audit_data.ip_address,
                user_agent=audit_data.user_agent,
                level=audit_data.level,
                details=audit_data.details,
                timestamp=datetime.utcnow()
            )
            
            self.db_session.add(audit_log)
            await self.db_session.commit()
            
        except Exception as e:
            await self.db_session.rollback()
            self.logger.error(f"Error logging audit action: {e}")
    
    async def get_user_audit_logs(self, user_id: str, limit: int = 100) -> List[AuditLog]:
        """Get audit logs for a specific user."""
        try:
            result = await self.db_session.execute(
                select(AuditLog)
                .where(AuditLog.user_id == user_id)
                .order_by(AuditLog.timestamp.desc())
                .limit(limit)
            )
            return result.scalars().all()
        except Exception as e:
            self.logger.error(f"Error getting audit logs for user {user_id}: {e}")
            return []
    
    async def get_audit_logs_by_action(self, action: str, limit: int = 100) -> List[AuditLog]:
        """Get audit logs by action."""
        try:
            result = await self.db_session.execute(
                select(AuditLog)
                .where(AuditLog.action == action)
                .order_by(AuditLog.timestamp.desc())
                .limit(limit)
            )
            return result.scalars().all()
        except Exception as e:
            self.logger.error(f"Error getting audit logs by action {action}: {e}")
            return []

# Factory functions
def create_database_manager(database_url: str) -> DatabaseManager:
    """Create database manager instance."""
    return DatabaseManager(database_url)

def create_user_manager(db_session: AsyncSession) -> UserManager:
    """Create user manager instance."""
    return UserManager(db_session)

def create_token_manager(db_session: AsyncSession, secret_key: str) -> TokenManager:
    """Create token manager instance."""
    return TokenManager(db_session, secret_key)

def create_audit_logger(db_session: AsyncSession) -> AuditLogger:
    """Create audit logger instance."""
    return AuditLogger(db_session) 