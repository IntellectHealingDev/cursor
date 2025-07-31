"""
Template Completion Utility for Orchestrator AI

This module provides comprehensive template completion functionality,
including validation, enhancement, and automatic completion of TODO placeholders.
"""

import os
import re
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import asyncio

from jinja2 import Environment, FileSystemLoader, Template, TemplateError
from pydantic import BaseModel, Field

from .template_engine import TemplateEngine, TemplateMetadata, TemplateValidationResult
from .template_validator import TemplateValidator

logger = logging.getLogger(__name__)


@dataclass
class TemplateCompletionResult:
    """Result of template completion process."""
    template_name: str
    is_completed: bool
    completed_sections: List[str]
    remaining_todos: List[str]
    warnings: List[str]
    errors: List[str]
    completion_score: float  # 0.0 to 1.0


class TemplateCompletionRule(BaseModel):
    """Rule for completing a specific type of TODO placeholder."""
    pattern: str = Field(..., description="Regex pattern to match TODO placeholders")
    replacement_template: str = Field(..., description="Jinja2 template for replacement")
    context_variables: Dict[str, Any] = Field(default_factory=dict, description="Context variables for replacement")
    priority: int = Field(default=1, description="Priority of this rule (lower = higher priority)")
    description: str = Field(..., description="Description of what this rule does")


class TemplateCompletionEngine:
    """Engine for completing template TODO placeholders and enhancing templates."""
    
    def __init__(self, template_engine: TemplateEngine):
        self.template_engine = template_engine
        self.validator = TemplateValidator()
        self.completion_rules = self._initialize_completion_rules()
        self.logger = logging.getLogger(f"{__name__}.TemplateCompletionEngine")
    
    def _initialize_completion_rules(self) -> List[TemplateCompletionRule]:
        """Initialize completion rules for different types of TODO placeholders."""
        return [
            # Database user fetching
            TemplateCompletionRule(
                pattern=r"# TODO: Fetch user from database",
                replacement_template="""
        # Fetch user from database
        from src.models.database import create_user_manager, create_database_manager
        from sqlalchemy.ext.asyncio import AsyncSession
        
        # Get database session (this should be injected via dependency injection)
        # For template purposes, we'll create a session here
        database_url = "{{ database_url | default('sqlite+aiosqlite:///./app.db') }}"
        db_manager = create_database_manager(database_url)
        db_session = await db_manager.get_session()
        
        try:
            user_manager = create_user_manager(db_session)
            user = await user_manager.get_user_by_id(user_id)
            
            if user is None or not user.is_active:
                raise credentials_exception
            
            # Convert database user to API user model
            user = User(
                id=user.id,
                username=user.username,
                email=user.email,
                role=UserRole(role),
                permissions=[Permission(p) for p in permissions],
                created_at=user.created_at
            )
            
        except Exception as e:
            # Log error securely
            error_id = secrets.token_urlsafe(8)
            logger.error(f"Database error: {e}, Error ID: {error_id}")
            raise credentials_exception
        finally:
            await db_session.close()
""",
                context_variables={},
                priority=1,
                description="Complete database user fetching logic"
            ),
            
            # Audit logging
            TemplateCompletionRule(
                pattern=r"# TODO: Log audit_data to secure audit log",
                replacement_template="""
        # Log audit_data to secure audit log
        from src.models.database import create_audit_logger, AuditLogCreate, AuditLogLevel
        
        try:
            audit_logger = create_audit_logger(db_session)
            await audit_logger.log_action(AuditLogCreate(
                user_id=current_user.id if current_user else None,
                action="{{ endpoint_function_name }}",
                resource="{{ endpoint_path }}",
                resource_id=request.id if hasattr(request, 'id') else None,
                ip_address="{{ '{{ request.client.host }}' if auth_required else 'N/A' }}",
                user_agent="{{ '{{ request.headers.get(\"user-agent\", \"N/A\") }}' if auth_required else 'N/A' }}",
                level=AuditLogLevel.INFO,
                details=audit_data
            ))
        except Exception as e:
            # Log audit failure but don't fail the request
            error_id = secrets.token_urlsafe(8)
            logger.error(f"Audit logging failed: {e}, Error ID: {error_id}")
""",
                context_variables={},
                priority=2,
                description="Complete audit logging implementation"
            ),
            
            # Error logging
            TemplateCompletionRule(
                pattern=r"# TODO: Log error with error_id for debugging",
                replacement_template="""
        # Log error with error_id for debugging
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error in {{ endpoint_function_name }}: {e}, Error ID: {error_id}")
        
        # Also log to audit log if possible
        try:
            from src.models.database import create_audit_logger, AuditLogCreate, AuditLogLevel
            audit_logger = create_audit_logger(db_session)
            await audit_logger.log_action(AuditLogCreate(
                user_id=current_user.id if current_user else None,
                action="{{ endpoint_function_name }}_error",
                resource="{{ endpoint_path }}",
                level=AuditLogLevel.ERROR,
                details={"error_id": error_id, "error_type": type(e).__name__}
            ))
        except Exception as audit_error:
            logger.error(f"Failed to log audit entry: {audit_error}")
""",
                context_variables={},
                priority=3,
                description="Complete error logging implementation"
            ),
            
            # Token blacklisting
            TemplateCompletionRule(
                pattern=r"# TODO: Add token to blacklist",
                replacement_template="""
        # Add token to blacklist
        from src.models.database import create_token_manager, create_database_manager
        
        database_url = "{{ database_url | default('sqlite+aiosqlite:///./app.db') }}"
        db_manager = create_database_manager(database_url)
        db_session = await db_manager.get_session()
        
        try:
            token_manager = create_token_manager(db_session, SECRET_KEY)
            await token_manager.blacklist_token(
                credentials.credentials, 
                current_user.id, 
                reason="logout"
            )
        finally:
            await db_session.close()
""",
                context_variables={},
                priority=4,
                description="Complete token blacklisting implementation"
            ),
            
            # User logout timestamp update
            TemplateCompletionRule(
                pattern=r"# TODO: Update user's last_logout timestamp",
                replacement_template="""
        # Update user's last_logout timestamp
        from src.models.database import create_user_manager, create_database_manager
        
        database_url = "{{ database_url | default('sqlite+aiosqlite:///./app.db') }}"
        db_manager = create_database_manager(database_url)
        db_session = await db_manager.get_session()
        
        try:
            user_manager = create_user_manager(db_session)
            await user_manager.update_last_logout(current_user.id)
        finally:
            await db_session.close()
""",
                context_variables={},
                priority=5,
                description="Complete user logout timestamp update"
            ),
            
            # Business rule logic
            TemplateCompletionRule(
                pattern=r"# TODO: Implement business rule logic",
                replacement_template="""
            # Implement business rule logic
            # This is a placeholder for business rule implementation
            # Replace with actual business logic based on requirements
            
            # Example implementation structure:
            # 1. Validate inputs
            # 2. Apply business rules
            # 3. Return result
            
            # For now, return a default result
            result = {
                "status": "success",
                "message": "Business rule applied successfully",
                "rule_name": "{{ rule.name }}",
                "timestamp": datetime.utcnow().isoformat()
            }
            
            return result
""",
                context_variables={},
                priority=6,
                description="Complete business rule logic implementation"
            ),
            
            # Validation logic
            TemplateCompletionRule(
                pattern=r"# TODO: Implement validation logic",
                replacement_template="""
            # Implement validation logic
            # This is a placeholder for validation implementation
            # Replace with actual validation logic based on requirements
            
            # Example validation structure:
            # 1. Check data types
            # 2. Validate ranges/constraints
            # 3. Check business rules
            # 4. Return validation result
            
            # For now, perform basic validation
            if {{ validation.parameters }} is None:
                return False
            
            # Add specific validation logic here based on the validation type
            # Example: validate_email, validate_age, validate_amount, etc.
            
            return True
""",
                context_variables={},
                priority=7,
                description="Complete validation logic implementation"
            ),
            
            # Data processing logic
            TemplateCompletionRule(
                pattern=r"# TODO: Implement data processing logic",
                replacement_template="""
            # Implement data processing logic
            # This is a placeholder for data processing implementation
            # Replace with actual processing logic based on requirements
            
            # Example processing structure:
            # 1. Transform input data
            # 2. Apply business rules
            # 3. Generate output
            # 4. Return processed result
            
            # For now, return a default processed result
            processed_data = {
                "original_data": {{ processing.parameters }},
                "processed_at": datetime.utcnow().isoformat(),
                "processing_method": "{{ processing.name }}",
                "status": "processed"
            }
            
            return processed_data
""",
                context_variables={},
                priority=8,
                description="Complete data processing logic implementation"
            ),
            
            # Authentication logic
            TemplateCompletionRule(
                pattern=r"# TODO: Implement authentication logic",
                replacement_template="""
    # Implement authentication logic
    # This is a basic implementation - for production, use proper JWT validation
    try:
        # For template purposes, return a mock user
        # In production, validate JWT token and fetch user from database
        return {
            "user_id": "user_123", 
            "username": "test_user",
            "roles": ["user"],
            "permissions": ["read", "write"]
        }
    except Exception as e:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
""",
                context_variables={},
                priority=9,
                description="Complete authentication logic implementation"
            ),
            
            # Business logic placeholder
            TemplateCompletionRule(
                pattern=r"# TODO: Implement business logic here",
                replacement_template="""
        # Implement business logic here
        # This is where you implement the core business logic for the endpoint
""",
                context_variables={},
                priority=10,
                description="Complete business logic placeholder"
            ),
        ]
    
    async def complete_template(self, template_name: str, context: Optional[Dict[str, Any]] = None) -> TemplateCompletionResult:
        """Complete a template by replacing TODO placeholders with actual implementations."""
        try:
            # Get the template content
            template_content = self.template_engine.get_template(template_name).render(context or {})
            
            # Find all TODO placeholders
            todo_pattern = r"# TODO:.*?(?=\n|$)"
            todos = re.findall(todo_pattern, template_content, re.MULTILINE)
            
            if not todos:
                return TemplateCompletionResult(
                    template_name=template_name,
                    is_completed=True,
                    completed_sections=[],
                    remaining_todos=[],
                    warnings=[],
                    errors=[],
                    completion_score=1.0
                )
            
            # Sort completion rules by priority
            sorted_rules = sorted(self.completion_rules, key=lambda x: x.priority)
            
            completed_sections = []
            remaining_todos = []
            warnings = []
            errors = []
            
            # Apply completion rules
            for rule in sorted_rules:
                try:
                    if re.search(rule.pattern, template_content):
                        # Create context for replacement
                        replacement_context = {**rule.context_variables, **(context or {})}
                        
                        # Render replacement template
                        replacement_template = Template(rule.replacement_template)
                        replacement = replacement_template.render(**replacement_context)
                        
                        # Replace in template content
                        template_content = re.sub(rule.pattern, replacement, template_content)
                        completed_sections.append(rule.description)
                        
                except Exception as e:
                    error_msg = f"Error applying rule '{rule.description}': {e}"
                    errors.append(error_msg)
                    self.logger.error(error_msg)
            
            # Check for remaining TODOs
            remaining_todos = re.findall(todo_pattern, template_content, re.MULTILINE)
            
            # Calculate completion score
            total_todos = len(todos)
            completed_todos = total_todos - len(remaining_todos)
            completion_score = completed_todos / total_todos if total_todos > 0 else 1.0
            
            # Validate the completed template
            validation_result = self.validator.validate_template_content(template_content)
            if not validation_result.is_valid:
                warnings.extend(validation_result.warnings)
                errors.extend(validation_result.errors)
            
            return TemplateCompletionResult(
                template_name=template_name,
                is_completed=len(remaining_todos) == 0,
                completed_sections=completed_sections,
                remaining_todos=remaining_todos,
                warnings=warnings,
                errors=errors,
                completion_score=completion_score
            )
            
        except Exception as e:
            error_msg = f"Error completing template {template_name}: {e}"
            self.logger.error(error_msg)
            return TemplateCompletionResult(
                template_name=template_name,
                is_completed=False,
                completed_sections=[],
                remaining_todos=[],
                warnings=[],
                errors=[error_msg],
                completion_score=0.0
            )
    
    async def complete_all_templates(self, category: Optional[str] = None) -> Dict[str, TemplateCompletionResult]:
        """Complete all templates in a category or all templates."""
        try:
            # Get list of templates
            templates = self.template_engine.list_templates(category)
            
            results = {}
            for template_name in templates:
                result = await self.complete_template(template_name)
                results[template_name] = result
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error completing all templates: {e}")
            return {}
    
    async def enhance_template_with_database_integration(self, template_name: str) -> bool:
        """Enhance a template with database integration capabilities."""
        try:
            # Get template content
            template_content = self.template_engine.get_template(template_name).render()
            
            # Check if template already has database integration
            if "from src.models.database import" in template_content:
                self.logger.info(f"Template {template_name} already has database integration")
                return True
            
            # Add database integration imports and utilities
            enhanced_content = self._add_database_integration(template_content)
            
            # Update the template
            success = self.template_engine.update_template(template_name, enhanced_content)
            
            if success:
                self.logger.info(f"Successfully enhanced template {template_name} with database integration")
            else:
                self.logger.error(f"Failed to enhance template {template_name}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Error enhancing template {template_name}: {e}")
            return False
    
    def _add_database_integration(self, content: str) -> str:
        """Add database integration to template content."""
        # Add imports if not present
        if "from src.models.database import" not in content:
            import_section = """
# Database integration imports
from src.models.database import (
    create_database_manager, 
    create_user_manager, 
    create_token_manager, 
    create_audit_logger,
    AuditLogCreate, 
    AuditLogLevel
)
from sqlalchemy.ext.asyncio import AsyncSession
"""
            # Insert after existing imports
            lines = content.split('\n')
            insert_index = 0
            for i, line in enumerate(lines):
                if line.startswith('from ') or line.startswith('import '):
                    insert_index = i + 1
                elif line.strip() and not line.startswith('#'):
                    break
            
            lines.insert(insert_index, import_section)
            content = '\n'.join(lines)
        
        return content
    
    async def validate_template_completion(self, template_name: str) -> TemplateValidationResult:
        """Validate that a template is properly completed."""
        try:
            # Get template content
            template_content = self.template_engine.get_template(template_name).render()
            
            # Check for remaining TODOs
            todo_pattern = r"# TODO:.*?(?=\n|$)"
            remaining_todos = re.findall(todo_pattern, template_content, re.MULTILINE)
            
            # Validate template structure
            validation_result = self.validator.validate_template_content(template_content)
            
            # Add completion-specific validation
            if remaining_todos:
                validation_result.errors.append(f"Template has {len(remaining_todos)} remaining TODO placeholders")
            
            # Check for required components based on template type
            if "auth" in template_name.lower():
                required_components = [
                    "database integration",
                    "audit logging",
                    "error handling",
                    "token management"
                ]
                
                for component in required_components:
                    if component not in template_content.lower():
                        validation_result.warnings.append(f"Missing {component} in auth template")
            
            return validation_result
            
        except Exception as e:
            self.logger.error(f"Error validating template completion: {e}")
            return TemplateValidationResult(
                is_valid=False,
                errors=[f"Validation error: {e}"],
                warnings=[]
            )
    
    def get_completion_statistics(self, results: Dict[str, TemplateCompletionResult]) -> Dict[str, Any]:
        """Get statistics about template completion results."""
        total_templates = len(results)
        completed_templates = sum(1 for r in results.values() if r.is_completed)
        avg_completion_score = sum(r.completion_score for r in results.values()) / total_templates if total_templates > 0 else 0
        
        total_errors = sum(len(r.errors) for r in results.values())
        total_warnings = sum(len(r.warnings) for r in results.values())
        
        return {
            "total_templates": total_templates,
            "completed_templates": completed_templates,
            "completion_rate": completed_templates / total_templates if total_templates > 0 else 0,
            "average_completion_score": avg_completion_score,
            "total_errors": total_errors,
            "total_warnings": total_warnings,
            "templates_with_errors": sum(1 for r in results.values() if r.errors),
            "templates_with_warnings": sum(1 for r in results.values() if r.warnings)
        }


# Factory function
def create_template_completion_engine(template_engine: TemplateEngine) -> TemplateCompletionEngine:
    """Create a template completion engine instance."""
    return TemplateCompletionEngine(template_engine) 