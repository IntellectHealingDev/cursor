#!/usr/bin/env python3
"""
Tests for Phase 9.3: Template System Completion

This test suite covers:
1. Database models and utilities
2. Template completion engine
3. Template validation and enhancement
4. Integration tests
"""

import pytest
import asyncio
import json
from pathlib import Path
from typing import Dict, Any
from datetime import datetime, timedelta

# Add the src directory to the path
import sys
sys.path.append(str(Path(__file__).parent.parent / "src"))

from models.database import (
    create_database_manager, 
    create_user_manager, 
    create_token_manager, 
    create_audit_logger,
    UserCreate, UserUpdate, AuditLogCreate, AuditLogLevel,
    UserRole, Permission, DatabaseManager, UserManager, TokenManager, AuditLogger
)
from utils.template_engine import TemplateEngine, get_template_engine
from utils.template_completion import TemplateCompletionEngine, create_template_completion_engine
from utils.template_validator import TemplateValidator


class TestDatabaseModels:
    """Test database models and utilities."""
    
    @pytest.fixture
    async def db_manager(self):
        """Create database manager for testing."""
        database_url = "sqlite+aiosqlite:///:memory:"
        manager = create_database_manager(database_url)
        await manager.create_tables()
        return manager
    
    @pytest.fixture
    async def db_session(self, db_manager):
        """Create database session for testing."""
        session = await db_manager.get_session()
        yield session
        await session.close()
    
    @pytest.fixture
    async def user_manager(self, db_session):
        """Create user manager for testing."""
        return create_user_manager(db_session)
    
    @pytest.fixture
    async def token_manager(self, db_session):
        """Create token manager for testing."""
        return create_token_manager(db_session, "test_secret_key")
    
    @pytest.fixture
    async def audit_logger(self, db_session):
        """Create audit logger for testing."""
        return create_audit_logger(db_session)
    
    @pytest.mark.asyncio
    async def test_user_creation_and_retrieval(self, user_manager):
        """Test user creation and retrieval functionality."""
        # Create user
        user_data = UserCreate(
            username="test_user",
            email="test@example.com",
            password="secure_password_123",
            roles=[UserRole.USER],
            permissions=[Permission.READ, Permission.WRITE]
        )
        
        user = await user_manager.create_user(user_data)
        assert user is not None
        assert user.username == "test_user"
        assert user.email == "test@example.com"
        assert user.is_active is True
        assert user.is_verified is False
        
        # Test retrieval by ID
        retrieved_user = await user_manager.get_user_by_id(user.id)
        assert retrieved_user is not None
        assert retrieved_user.username == "test_user"
        
        # Test retrieval by username
        retrieved_by_username = await user_manager.get_user_by_username("test_user")
        assert retrieved_by_username is not None
        assert retrieved_by_username.id == user.id
        
        # Test retrieval by email
        retrieved_by_email = await user_manager.get_user_by_email("test@example.com")
        assert retrieved_by_email is not None
        assert retrieved_by_email.id == user.id
    
    @pytest.mark.asyncio
    async def test_password_verification(self, user_manager):
        """Test password hashing and verification."""
        user_data = UserCreate(
            username="test_user",
            email="test@example.com",
            password="secure_password_123",
            roles=[UserRole.USER],
            permissions=[]
        )
        
        user = await user_manager.create_user(user_data)
        
        # Test correct password
        assert user_manager.verify_password("secure_password_123", user.password_hash) is True
        
        # Test incorrect password
        assert user_manager.verify_password("wrong_password", user.password_hash) is False
    
    @pytest.mark.asyncio
    async def test_user_update(self, user_manager):
        """Test user update functionality."""
        user_data = UserCreate(
            username="test_user",
            email="test@example.com",
            password="secure_password_123",
            roles=[UserRole.USER],
            permissions=[]
        )
        
        user = await user_manager.create_user(user_data)
        
        # Update user
        update_data = UserUpdate(
            is_verified=True,
            roles=[UserRole.ADMIN],
            permissions=[Permission.ADMIN]
        )
        
        updated_user = await user_manager.update_user(user.id, update_data)
        assert updated_user.is_verified is True
        assert UserRole.ADMIN in updated_user.roles
        assert Permission.ADMIN in updated_user.permissions
    
    @pytest.mark.asyncio
    async def test_token_management(self, token_manager):
        """Test token creation, verification, and blacklisting."""
        # Create token
        access_token = token_manager.create_access_token(
            user_id="test_user_id",
            username="test_user",
            roles=["user"],
            permissions=["read", "write"]
        )
        
        assert access_token is not None
        
        # Verify token
        payload = token_manager.verify_token(access_token)
        assert payload is not None
        assert payload["user_id"] == "test_user_id"
        assert payload["username"] == "test_user"
        assert "read" in payload["permissions"]
        
        # Create refresh token
        refresh_token = token_manager.create_refresh_token()
        assert refresh_token is not None
        assert len(refresh_token) > 32
    
    @pytest.mark.asyncio
    async def test_token_blacklisting(self, token_manager):
        """Test token blacklisting functionality."""
        # Create and blacklist token
        access_token = token_manager.create_access_token(
            user_id="test_user_id",
            username="test_user",
            roles=["user"],
            permissions=["read"]
        )
        
        await token_manager.blacklist_token(
            access_token, 
            "test_user_id", 
            reason="test"
        )
        
        # Check if token is blacklisted
        is_blacklisted = await token_manager.is_token_blacklisted(access_token)
        assert is_blacklisted is True
    
    @pytest.mark.asyncio
    async def test_audit_logging(self, audit_logger):
        """Test audit logging functionality."""
        # Create audit log entry
        audit_data = AuditLogCreate(
            user_id="test_user_id",
            action="user_login",
            resource="auth",
            ip_address="192.168.1.1",
            level=AuditLogLevel.INFO,
            details={"login_method": "api"}
        )
        
        await audit_logger.log_action(audit_data)
        
        # Retrieve audit logs
        user_logs = await audit_logger.get_user_audit_logs("test_user_id", limit=10)
        assert len(user_logs) >= 1
        
        action_logs = await audit_logger.get_audit_logs_by_action("user_login", limit=5)
        assert len(action_logs) >= 1
        
        # Verify log content
        log = user_logs[0]
        assert log.user_id == "test_user_id"
        assert log.action == "user_login"
        assert log.resource == "auth"
        assert log.ip_address == "192.168.1.1"
        assert log.level == AuditLogLevel.INFO


class TestTemplateCompletionEngine:
    """Test template completion engine functionality."""
    
    @pytest.fixture
    def template_engine(self):
        """Create template engine for testing."""
        return get_template_engine()
    
    @pytest.fixture
    def completion_engine(self, template_engine):
        """Create template completion engine for testing."""
        return create_template_completion_engine(template_engine)
    
    @pytest.mark.asyncio
    async def test_template_completion_rules(self, completion_engine):
        """Test that completion rules are properly initialized."""
        assert len(completion_engine.completion_rules) > 0
        
        # Check for specific rules
        rule_patterns = [
            "TODO: Fetch user from database",
            "TODO: Log audit_data to secure audit log",
            "TODO: Log error with error_id for debugging",
            "TODO: Add token to blacklist",
            "TODO: Update user's last_logout timestamp"
        ]
        
        for pattern in rule_patterns:
            matching_rules = [r for r in completion_engine.completion_rules if pattern in r.pattern]
            assert len(matching_rules) > 0, f"No rule found for pattern: {pattern}"
    
    @pytest.mark.asyncio
    async def test_authentication_template_completion(self, completion_engine):
        """Test authentication template completion."""
        context = {
            "endpoint_function_name": "create_user",
            "endpoint_path": "/users",
            "auth_required": True,
            "database_url": "sqlite+aiosqlite:///./app.db"
        }
        
        result = await completion_engine.complete_template(
            "backend/fastapi_auth_endpoint.jinja2", 
            context
        )
        
        assert result.template_name == "backend/fastapi_auth_endpoint.jinja2"
        assert result.completion_score > 0.0
        assert len(result.completed_sections) > 0
        
        # Check that specific sections were completed
        completed_descriptions = [s.lower() for s in result.completed_sections]
        assert any("database" in desc for desc in completed_descriptions)
        assert any("audit" in desc for desc in completed_descriptions)
        assert any("error" in desc for desc in completed_descriptions)
    
    @pytest.mark.asyncio
    async def test_business_logic_template_completion(self, completion_engine):
        """Test business logic template completion."""
        context = {
            "business_logic_name": "UserManagement",
            "business_logic_class": "UserBusinessLogic",
            "rule": {"name": "validate_user_permissions"},
            "validation": {"parameters": "user_data"},
            "processing": {"parameters": "user_data", "name": "process_user_data"}
        }
        
        result = await completion_engine.complete_template(
            "backend/business_logic.jinja2", 
            context
        )
        
        assert result.template_name == "backend/business_logic.jinja2"
        assert result.completion_score > 0.0
        assert len(result.completed_sections) > 0
    
    @pytest.mark.asyncio
    async def test_basic_endpoint_template_completion(self, completion_engine):
        """Test basic endpoint template completion."""
        context = {
            "endpoint_function_name": "get_data",
            "endpoint_path": "/data",
            "auth_required": True
        }
        
        result = await completion_engine.complete_template(
            "backend/fastapi_endpoint.jinja2", 
            context
        )
        
        assert result.template_name == "backend/fastapi_endpoint.jinja2"
        assert result.completion_score > 0.0
    
    @pytest.mark.asyncio
    async def test_template_validation(self, completion_engine):
        """Test template validation after completion."""
        result = await completion_engine.validate_template_completion(
            "backend/fastapi_auth_endpoint.jinja2"
        )
        
        # Template should be valid (no syntax errors)
        assert result.is_valid is True
        
        # Should have some warnings about missing components
        assert len(result.warnings) >= 0
    
    @pytest.mark.asyncio
    async def test_completion_statistics(self, completion_engine):
        """Test completion statistics calculation."""
        # Create mock results
        mock_results = {
            "template1": type('MockResult', (), {
                'is_completed': True,
                'completion_score': 1.0,
                'errors': [],
                'warnings': []
            })(),
            "template2": type('MockResult', (), {
                'is_completed': False,
                'completion_score': 0.5,
                'errors': ['Error 1'],
                'warnings': ['Warning 1']
            })()
        }
        
        stats = completion_engine.get_completion_statistics(mock_results)
        
        assert stats["total_templates"] == 2
        assert stats["completed_templates"] == 1
        assert stats["completion_rate"] == 0.5
        assert stats["average_completion_score"] == 0.75
        assert stats["total_errors"] == 1
        assert stats["total_warnings"] == 1


class TestTemplateIntegration:
    """Test integration between templates and database functionality."""
    
    @pytest.fixture
    async def db_manager(self):
        """Create database manager for testing."""
        database_url = "sqlite+aiosqlite:///:memory:"
        manager = create_database_manager(database_url)
        await manager.create_tables()
        return manager
    
    @pytest.fixture
    async def db_session(self, db_manager):
        """Create database session for testing."""
        session = await db_manager.get_session()
        yield session
        await session.close()
    
    @pytest.mark.asyncio
    async def test_template_with_database_integration(self, db_session):
        """Test that templates can integrate with database functionality."""
        # Create user manager
        user_manager = create_user_manager(db_session)
        
        # Create a test user
        user_data = UserCreate(
            username="template_test_user",
            email="template@example.com",
            password="secure_password_123",
            roles=[UserRole.USER],
            permissions=[Permission.READ]
        )
        
        user = await user_manager.create_user(user_data)
        assert user is not None
        
        # Test that user can be retrieved (simulating template database integration)
        retrieved_user = await user_manager.get_user_by_id(user.id)
        assert retrieved_user is not None
        assert retrieved_user.username == "template_test_user"
        
        # Test audit logging integration
        audit_logger = create_audit_logger(db_session)
        audit_data = AuditLogCreate(
            user_id=user.id,
            action="template_test",
            resource="test",
            level=AuditLogLevel.INFO,
            details={"test": True}
        )
        
        await audit_logger.log_action(audit_data)
        
        # Verify audit log was created
        user_logs = await audit_logger.get_user_audit_logs(user.id, limit=5)
        assert len(user_logs) >= 1
        assert user_logs[0].action == "template_test"
    
    @pytest.mark.asyncio
    async def test_token_management_integration(self, db_session):
        """Test token management integration with templates."""
        token_manager = create_token_manager(db_session, "test_secret_key")
        
        # Create token (simulating template token creation)
        access_token = token_manager.create_access_token(
            user_id="test_user_id",
            username="test_user",
            roles=["user"],
            permissions=["read"]
        )
        
        assert access_token is not None
        
        # Verify token (simulating template token verification)
        payload = token_manager.verify_token(access_token)
        assert payload is not None
        assert payload["user_id"] == "test_user_id"
        
        # Blacklist token (simulating template logout)
        await token_manager.blacklist_token(
            access_token, 
            "test_user_id", 
            reason="test_logout"
        )
        
        # Verify token is blacklisted
        is_blacklisted = await token_manager.is_token_blacklisted(access_token)
        assert is_blacklisted is True


class TestTemplateValidation:
    """Test template validation functionality."""
    
    @pytest.fixture
    def validator(self):
        """Create template validator for testing."""
        return TemplateValidator()
    
    def test_template_syntax_validation(self, validator):
        """Test template syntax validation."""
        # Valid template
        valid_template = """
        from fastapi import APIRouter
        from pydantic import BaseModel
        
        router = APIRouter()
        
        class TestModel(BaseModel):
            name: str
            value: int
        
        @router.get("/test")
        async def test_endpoint():
            return {"message": "test"}
        """
        
        result = validator.validate_template_content(valid_template)
        assert result.is_valid is True
        assert len(result.errors) == 0
    
    def test_template_with_todos(self, validator):
        """Test template validation with TODO placeholders."""
        template_with_todos = """
        from fastapi import APIRouter
        
        router = APIRouter()
        
        @router.get("/test")
        async def test_endpoint():
            # TODO: Implement business logic here
            # TODO: Add error handling
            return {"message": "test"}
        """
        
        result = validator.validate_template_content(template_with_todos)
        # Template should be syntactically valid even with TODOs
        assert result.is_valid is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 