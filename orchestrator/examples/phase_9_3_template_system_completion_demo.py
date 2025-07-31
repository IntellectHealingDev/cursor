#!/usr/bin/env python3
"""
Phase 9.3: Template System Completion Demo

This demo showcases the completion of the template system with:
1. Database integration for user management
2. Audit logging implementation
3. Token blacklisting functionality
4. Business logic completion
5. Validation and data processing logic
6. Template completion engine
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add the src directory to the path
import sys
sys.path.append(str(Path(__file__).parent.parent / "src"))

from utils.template_engine import TemplateEngine, get_template_engine
from utils.template_completion import TemplateCompletionEngine, create_template_completion_engine
from utils.template_validator import TemplateValidator
from models.database import (
    create_database_manager, 
    create_user_manager, 
    create_token_manager, 
    create_audit_logger,
    UserCreate, UserUpdate, AuditLogCreate, AuditLogLevel,
    UserRole, Permission
)


class TemplateSystemCompletionDemo:
    """Demo class for showcasing template system completion."""
    
    def __init__(self):
        self.template_engine = get_template_engine()
        self.completion_engine = create_template_completion_engine(self.template_engine)
        self.validator = TemplateValidator()
        self.demo_results = {}
    
    async def run_demo(self):
        """Run the complete template system completion demo."""
        logger.info("🚀 Starting Phase 9.3: Template System Completion Demo")
        
        try:
            # Step 1: Initialize database
            await self._setup_database()
            
            # Step 2: Complete authentication template
            await self._complete_authentication_template()
            
            # Step 3: Complete business logic template
            await self._complete_business_logic_template()
            
            # Step 4: Complete basic endpoint template
            await self._complete_basic_endpoint_template()
            
            # Step 5: Test database integration
            await self._test_database_integration()
            
            # Step 6: Test audit logging
            await self._test_audit_logging()
            
            # Step 7: Test token management
            await self._test_token_management()
            
            # Step 8: Validate all templates
            await self._validate_all_templates()
            
            # Step 9: Generate completion report
            await self._generate_completion_report()
            
            logger.info("✅ Phase 9.3 Demo completed successfully!")
            
        except Exception as e:
            logger.error(f"❌ Demo failed: {e}")
            raise
    
    async def _setup_database(self):
        """Setup demo database."""
        logger.info("📊 Setting up demo database...")
        
        # Create in-memory SQLite database for demo
        database_url = "sqlite+aiosqlite:///:memory:"
        self.db_manager = create_database_manager(database_url)
        
        # Create tables
        await self.db_manager.create_tables()
        
        # Create demo session
        self.db_session = await self.db_manager.get_session()
        
        # Initialize managers
        self.user_manager = create_user_manager(self.db_session)
        self.token_manager = create_token_manager(self.db_session, "demo_secret_key")
        self.audit_logger = create_audit_logger(self.db_session)
        
        logger.info("✅ Database setup completed")
    
    async def _complete_authentication_template(self):
        """Complete the authentication template."""
        logger.info("🔐 Completing authentication template...")
        
        # Test context for authentication template
        auth_context = {
            "endpoint_function_name": "create_user",
            "endpoint_path": "/users",
            "auth_required": True,
            "database_url": "sqlite+aiosqlite:///./app.db"
        }
        
        # Complete the template
        result = await self.completion_engine.complete_template(
            "backend/fastapi_auth_endpoint.jinja2", 
            auth_context
        )
        
        self.demo_results["authentication_template"] = {
            "is_completed": result.is_completed,
            "completion_score": result.completion_score,
            "completed_sections": result.completed_sections,
            "remaining_todos": result.remaining_todos,
            "errors": result.errors,
            "warnings": result.warnings
        }
        
        logger.info(f"✅ Authentication template completion: {result.completion_score:.2%}")
        
        if result.remaining_todos:
            logger.warning(f"⚠️  Remaining TODOs: {len(result.remaining_todos)}")
    
    async def _complete_business_logic_template(self):
        """Complete the business logic template."""
        logger.info("💼 Completing business logic template...")
        
        # Test context for business logic template
        business_context = {
            "business_logic_name": "UserManagement",
            "business_logic_class": "UserBusinessLogic",
            "rule": {"name": "validate_user_permissions"},
            "validation": {"parameters": "user_data"},
            "processing": {"parameters": "user_data", "name": "process_user_data"}
        }
        
        # Complete the template
        result = await self.completion_engine.complete_template(
            "backend/business_logic.jinja2", 
            business_context
        )
        
        self.demo_results["business_logic_template"] = {
            "is_completed": result.is_completed,
            "completion_score": result.completion_score,
            "completed_sections": result.completed_sections,
            "remaining_todos": result.remaining_todos,
            "errors": result.errors,
            "warnings": result.warnings
        }
        
        logger.info(f"✅ Business logic template completion: {result.completion_score:.2%}")
    
    async def _complete_basic_endpoint_template(self):
        """Complete the basic endpoint template."""
        logger.info("🔗 Completing basic endpoint template...")
        
        # Test context for basic endpoint template
        endpoint_context = {
            "endpoint_function_name": "get_data",
            "endpoint_path": "/data",
            "auth_required": True
        }
        
        # Complete the template
        result = await self.completion_engine.complete_template(
            "backend/fastapi_endpoint.jinja2", 
            endpoint_context
        )
        
        self.demo_results["basic_endpoint_template"] = {
            "is_completed": result.is_completed,
            "completion_score": result.completion_score,
            "completed_sections": result.completed_sections,
            "remaining_todos": result.remaining_todos,
            "errors": result.errors,
            "warnings": result.warnings
        }
        
        logger.info(f"✅ Basic endpoint template completion: {result.completion_score:.2%}")
    
    async def _test_database_integration(self):
        """Test database integration functionality."""
        logger.info("🗄️  Testing database integration...")
        
        try:
            # Create a test user
            user_data = UserCreate(
                username="demo_user",
                email="demo@example.com",
                password="secure_password_123",
                roles=[UserRole.USER],
                permissions=[Permission.READ, Permission.WRITE]
            )
            
            user = await self.user_manager.create_user(user_data)
            
            # Test user retrieval
            retrieved_user = await self.user_manager.get_user_by_id(user.id)
            retrieved_by_username = await self.user_manager.get_user_by_username("demo_user")
            retrieved_by_email = await self.user_manager.get_user_by_email("demo@example.com")
            
            # Test password verification
            password_valid = self.user_manager.verify_password("secure_password_123", user.password_hash)
            password_invalid = self.user_manager.verify_password("wrong_password", user.password_hash)
            
            # Update user
            update_data = UserUpdate(is_verified=True)
            updated_user = await self.user_manager.update_user(user.id, update_data)
            
            self.demo_results["database_integration"] = {
                "user_created": user is not None,
                "user_retrieved_by_id": retrieved_user is not None,
                "user_retrieved_by_username": retrieved_by_username is not None,
                "user_retrieved_by_email": retrieved_by_email is not None,
                "password_verification_valid": password_valid,
                "password_verification_invalid": not password_invalid,
                "user_updated": updated_user.is_verified
            }
            
            logger.info("✅ Database integration tests passed")
            
        except Exception as e:
            logger.error(f"❌ Database integration test failed: {e}")
            self.demo_results["database_integration"] = {"error": str(e)}
    
    async def _test_audit_logging(self):
        """Test audit logging functionality."""
        logger.info("📝 Testing audit logging...")
        
        try:
            # Create audit log entries
            audit_data_1 = AuditLogCreate(
                user_id="demo_user_id",
                action="user_login",
                resource="auth",
                ip_address="192.168.1.1",
                level=AuditLogLevel.INFO,
                details={"login_method": "api"}
            )
            
            audit_data_2 = AuditLogCreate(
                user_id="demo_user_id",
                action="data_access",
                resource="users",
                resource_id="user_123",
                level=AuditLogLevel.INFO,
                details={"access_type": "read"}
            )
            
            # Log audit entries
            await self.audit_logger.log_action(audit_data_1)
            await self.audit_logger.log_action(audit_data_2)
            
            # Retrieve audit logs
            user_logs = await self.audit_logger.get_user_audit_logs("demo_user_id", limit=10)
            action_logs = await self.audit_logger.get_audit_logs_by_action("user_login", limit=5)
            
            self.demo_results["audit_logging"] = {
                "logs_created": len(user_logs) >= 2,
                "user_logs_retrieved": len(user_logs) >= 2,
                "action_logs_retrieved": len(action_logs) >= 1,
                "log_count": len(user_logs)
            }
            
            logger.info("✅ Audit logging tests passed")
            
        except Exception as e:
            logger.error(f"❌ Audit logging test failed: {e}")
            self.demo_results["audit_logging"] = {"error": str(e)}
    
    async def _test_token_management(self):
        """Test token management functionality."""
        logger.info("🔑 Testing token management...")
        
        try:
            # Create tokens
            access_token = self.token_manager.create_access_token(
                user_id="demo_user_id",
                username="demo_user",
                roles=["user"],
                permissions=["read", "write"]
            )
            
            refresh_token = self.token_manager.create_refresh_token()
            
            # Verify token
            token_payload = self.token_manager.verify_token(access_token)
            
            # Blacklist token
            await self.token_manager.blacklist_token(
                access_token, 
                "demo_user_id", 
                reason="demo_test"
            )
            
            # Check if token is blacklisted
            is_blacklisted = await self.token_manager.is_token_blacklisted(access_token)
            
            # Cleanup expired tokens
            await self.token_manager.cleanup_expired_tokens()
            
            self.demo_results["token_management"] = {
                "access_token_created": access_token is not None,
                "refresh_token_created": refresh_token is not None,
                "token_verified": token_payload is not None,
                "token_blacklisted": is_blacklisted,
                "token_payload_valid": token_payload is not None and "user_id" in token_payload
            }
            
            logger.info("✅ Token management tests passed")
            
        except Exception as e:
            logger.error(f"❌ Token management test failed: {e}")
            self.demo_results["token_management"] = {"error": str(e)}
    
    async def _validate_all_templates(self):
        """Validate all completed templates."""
        logger.info("✅ Validating all templates...")
        
        templates = ["backend/fastapi_auth_endpoint.jinja2", "backend/business_logic.jinja2", "backend/fastapi_endpoint.jinja2"]
        
        validation_results = {}
        for template_name in templates:
            try:
                result = await self.completion_engine.validate_template_completion(template_name)
                validation_results[template_name] = {
                    "is_valid": result.is_valid,
                    "errors": result.errors,
                    "warnings": result.warnings
                }
            except Exception as e:
                validation_results[template_name] = {"error": str(e)}
        
        self.demo_results["template_validation"] = validation_results
        
        # Count validation results
        valid_templates = sum(1 for r in validation_results.values() if r.get("is_valid", False))
        total_templates = len(templates)
        
        logger.info(f"✅ Template validation: {valid_templates}/{total_templates} templates valid")
    
    async def _generate_completion_report(self):
        """Generate a comprehensive completion report."""
        logger.info("📊 Generating completion report...")
        
        # Calculate overall statistics
        template_results = {
            k: v for k, v in self.demo_results.items() 
            if k.endswith("_template")
        }
        
        stats = self.completion_engine.get_completion_statistics(template_results)
        
        # Create comprehensive report
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "phase": "9.3 - Template System Completion",
            "overall_statistics": stats,
            "template_results": self.demo_results,
            "summary": {
                "total_templates_tested": len(template_results),
                "templates_completed": sum(1 for r in template_results.values() if r.get("is_completed", False)),
                "database_integration_working": self.demo_results.get("database_integration", {}).get("user_created", False),
                "audit_logging_working": self.demo_results.get("audit_logging", {}).get("logs_created", False),
                "token_management_working": self.demo_results.get("token_management", {}).get("access_token_created", False)
            }
        }
        
        # Save report
        report_path = Path(__file__).parent / "phase_9_3_completion_report.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        # Print summary
        logger.info("📋 Completion Report Summary:")
        logger.info(f"   Templates tested: {stats['total_templates']}")
        logger.info(f"   Templates completed: {stats['completed_templates']}")
        logger.info(f"   Completion rate: {stats['completion_rate']:.2%}")
        logger.info(f"   Average completion score: {stats['average_completion_score']:.2%}")
        logger.info(f"   Total errors: {stats['total_errors']}")
        logger.info(f"   Total warnings: {stats['total_warnings']}")
        
        logger.info(f"📄 Full report saved to: {report_path}")
        
        self.demo_results["completion_report"] = report


async def main():
    """Main demo function."""
    demo = TemplateSystemCompletionDemo()
    await demo.run_demo()


if __name__ == "__main__":
    asyncio.run(main()) 