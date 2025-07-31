#!/usr/bin/env python3
"""
Phase 8.2 Template System Enhancement Demo

This demo showcases the enhanced template system with:
1. Authentication logic in FastAPI templates
2. Business logic templates
3. Security best practices
4. Complete template validation system
5. Template performance optimization

Usage:
    python phase_8_2_template_system_enhancement_demo.py
"""

import asyncio
import json
import time
from pathlib import Path
from typing import Dict, Any, List

# Add the src directory to the path
import sys
sys.path.append(str(Path(__file__).parent.parent / "src"))

from utils.template_engine import TemplateEngine, TemplateMetadata, TemplateContext
from utils.template_validator import TemplateValidator


class Phase82TemplateSystemDemo:
    """Demo class for Phase 8.2 Template System Enhancement."""
    
    def __init__(self):
        self.template_engine = TemplateEngine(
            max_cache_size=100,
            cache_ttl=1800,  # 30 minutes
            enable_compilation=True,
            enable_async=True
        )
        self.validator = TemplateValidator(self.template_engine)
        
    async def run_demo(self):
        """Run the complete Phase 8.2 demo."""
        print("🚀 Phase 8.2 Template System Enhancement Demo")
        print("=" * 60)
        
        # Demo 1: Authentication Logic in FastAPI Templates
        await self.demo_authentication_templates()
        
        # Demo 2: Business Logic Templates
        await self.demo_business_logic_templates()
        
        # Demo 3: Security Best Practices
        await self.demo_security_best_practices()
        
        # Demo 4: Complete Template Validation System
        await self.demo_validation_system()
        
        # Demo 5: Template Performance Optimization
        await self.demo_performance_optimization()
        
        print("\n✅ Phase 8.2 Template System Enhancement Demo Completed!")
    
    async def demo_authentication_templates(self):
        """Demo authentication logic in FastAPI templates."""
        print("\n🔐 Demo 1: Authentication Logic in FastAPI Templates")
        print("-" * 50)
        
        # Create authentication template context
        auth_context = {
            "endpoint_prefix": "/api/v1",
            "endpoint_tag": "users",
            "request_model": "UserUpdate",
            "response_model": "UserUpdate",
            "http_method": "put",
            "endpoint_path": "/users/{user_id}",
            "endpoint_function_name": "update_user",
            "auth_required": True,
            "endpoint_description": "Update user profile with authentication and authorization",
            "secret_key": "your-super-secret-key-here",
            "access_token_expire_minutes": 30,
            "rate_limit_max_requests": 50,
            "required_permission": "WRITE",
            "required_role": "USER",
            "request_fields": [
                {"name": "user_id", "type": "str", "description": "User ID from path parameter"},
                {"name": "username", "type": "str", "description": "New username"},
                {"name": "email", "type": "str", "description": "New email address"}
            ],
            "response_fields": [
                {"name": "user_id", "type": "str", "description": "Updated user ID"},
                {"name": "username", "type": "str", "description": "Updated username"},
                {"name": "email", "type": "str", "description": "Updated email"},
                {"name": "updated_at", "type": "str", "description": "Update timestamp"}
            ],
            "validation_rules": [
                {
                    "field": "email",
                    "validation_logic": "if not '@' in v: raise ValueError('Invalid email format')"
                }
            ],
            "input_validation": "# Validate user can only update their own profile\nif request.user_id != current_user.id and current_user.role != UserRole.ADMIN:\n    raise HTTPException(status_code=403, detail='Can only update own profile')",
            "business_logic": "# Update user in database\n# user = await update_user_in_database(request.user_id, request.dict())\n# result = user.dict()\n# result['updated_at'] = datetime.utcnow().isoformat()",
            "api_version": "1.0.0"
        }
        
        # Render the authentication template
        try:
            rendered_auth = self.template_engine.render_template("backend/fastapi_auth_endpoint.jinja2", auth_context)
            print("✅ Successfully rendered authentication template")
            print(f"📏 Template size: {len(rendered_auth)} characters")
            
            # Show key features
            auth_features = [
                "JWT token authentication",
                "Role-based access control (RBAC)",
                "Permission-based authorization",
                "Rate limiting",
                "Password hashing with bcrypt",
                "Secure token refresh",
                "Input validation and sanitization",
                "Audit logging",
                "Error handling with secure error IDs"
            ]
            
            print("🔑 Authentication Features:")
            for feature in auth_features:
                print(f"   • {feature}")
                
        except Exception as e:
            print(f"❌ Failed to render authentication template: {e}")
    
    async def demo_business_logic_templates(self):
        """Demo business logic templates."""
        print("\n💼 Demo 2: Business Logic Templates")
        print("-" * 40)
        
        # Create business logic template context
        business_logic_context = {
            "business_logic_name": "User Management",
            "business_logic_class": "UserBusinessLogic",
            "timestamp": "2025-01-27T10:00:00Z",
            "crud_operations": [
                {
                    "name": "create_user",
                    "parameters": "user_data: Dict[str, Any]",
                    "return_type": "User",
                    "description": "Create a new user with validation",
                    "parameters_list": [
                        {"name": "user_data", "type": "Dict[str, Any]", "description": "User data dictionary"}
                    ],
                    "return_description": "Created user object",
                    "entity_name": "user",
                    "validation": "self._validate_required_fields(user_data, ['username', 'email', 'password'])\nsanitized_data = self._sanitize_input(user_data)",
                    "business_rules": "# Check if username/email already exists\n# existing_user = await self._check_user_exists(user_data['username'], user_data['email'])\n# if existing_user:\n#     raise ValueError('User already exists')",
                    "database_operation": "# Create user in database\n# user = User(**sanitized_data)\n# self.db_session.add(user)\n# await self.db_session.commit()\n# await self.db_session.refresh(user)\n# result = user",
                    "post_processing": "# Send welcome email\n# await self._send_welcome_email(user.email)"
                }
            ],
            "business_rules": [
                {
                    "name": "validate_user_permissions",
                    "parameters": "user_id: str, required_permissions: List[str]",
                    "return_type": "bool",
                    "description": "Validate if user has required permissions",
                    "parameters_list": [
                        {"name": "user_id", "type": "str", "description": "User ID"},
                        {"name": "required_permissions", "type": "List[str]", "description": "List of required permissions"}
                    ],
                    "return_description": "True if user has all required permissions"
                }
            ],
            "validation_methods": [
                {
                    "name": "validate_email_format",
                    "parameters": "email: str",
                    "description": "Validate email format",
                    "parameters_list": [
                        {"name": "email", "type": "str", "description": "Email address to validate"}
                    ],
                    "implementation": "import re\nemail_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$'\nreturn bool(re.match(email_pattern, email))"
                }
            ],
            "caching": [
                {
                    "name": "get_user_cached",
                    "parameters": "user_id: str",
                    "return_type": "User",
                    "description": "Get user with caching",
                    "parameters_list": [
                        {"name": "user_id", "type": "str", "description": "User ID"}
                    ],
                    "return_description": "User object from cache or database",
                    "cache_check": "# Check Redis cache\n# cache_key = f'user:{user_id}'\n# cached_user = await redis.get(cache_key)\n# if cached_user:\n#     return User.parse_raw(cached_user)",
                    "source_fetch": "# Fetch from database\n# user = await self.get_user(user_id)",
                    "cache_store": "# Store in cache for 1 hour\n# await redis.setex(cache_key, 3600, user.json())"
                }
            ]
        }
        
        # Render the business logic template
        try:
            rendered_business_logic = self.template_engine.render_template("backend/business_logic.jinja2", business_logic_context)
            print("✅ Successfully rendered business logic template")
            print(f"📏 Template size: {len(rendered_business_logic)} characters")
            
            # Show key features
            business_features = [
                "CRUD operations with comprehensive error handling",
                "Business rule validation",
                "Input validation and sanitization",
                "Data processing methods",
                "Caching integration",
                "Batch processing capabilities",
                "Async/await support",
                "Comprehensive logging",
                "Database error handling",
                "Audit trail support"
            ]
            
            print("💼 Business Logic Features:")
            for feature in business_features:
                print(f"   • {feature}")
                
        except Exception as e:
            print(f"❌ Failed to render business logic template: {e}")
    
    async def demo_security_best_practices(self):
        """Demo security best practices in templates."""
        print("\n🛡️ Demo 3: Security Best Practices")
        print("-" * 40)
        
        # Create a template with security best practices
        security_template_content = """
# Secure Template Example
# This template demonstrates security best practices

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer
from pydantic import BaseModel, validator
import secrets
import hashlib

# Security configuration
SECRET_KEY = "{{ secret_key }}"  # Should be stored in environment variables
ALGORITHM = "HS256"

# Security scheme
security = HTTPBearer()

class {{ request_model }}Request(BaseModel):
    {% for field in request_fields %}
    {{ field.name }}: {{ field.type }}{% if field.description %}  # {{ field.description }}{% endif %}
    {% endfor %}
    
    @validator('{{ validation_field }}')
    def validate_{{ validation_field }}(cls, v):
        # Input validation and sanitization
        if not v or len(v.strip()) == 0:
            raise ValueError('{{ validation_field }} cannot be empty')
        return v.strip()

@router.{{ http_method }}("{{ endpoint_path }}")
async def {{ endpoint_function_name }}(request: {{ request_model }}Request):
    try:
        # Input validation
        {{ input_validation }}
        
        # Business logic with security considerations
        {{ business_logic }}
        
        # Secure response
        return {"status": "success", "data": result}
        
    except Exception as e:
        # Secure error handling - don't expose internal details
        error_id = secrets.token_urlsafe(8)
        logger.error(f"Error ID {error_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error. Error ID: {error_id}"
        )
"""
        
        # Create metadata for security template
        security_metadata = TemplateMetadata(
            name="secure_endpoint",
            description="Secure endpoint template with best practices",
            category="backend",
            tags=["security", "fastapi", "best-practices"],
            complexity="high",
            dependencies=["fastapi", "pydantic", "python-jose[cryptography]"],
            validation_rules={
                "required_variables": ["secret_key", "request_model", "validation_field"],
                "security_requirements": {
                    "secret_key": "Must be a strong, randomly generated key",
                    "input_validation": "Must include input validation",
                    "error_handling": "Must use secure error handling"
                }
            }
        )
        
        # Create the security template
        try:
            success = self.template_engine.create_template(
                "backend/secure_endpoint.jinja2",
                security_template_content,
                security_metadata
            )
            
            if success:
                print("✅ Successfully created security template")
                
                # Validate the template
                validation_result = self.validator.validate_template("backend/secure_endpoint.jinja2")
                print(f"🔍 Template validation: {'✅ Valid' if validation_result.is_valid else '❌ Invalid'}")
                
                if validation_result.warnings:
                    print("⚠️ Warnings:")
                    for warning in validation_result.warnings:
                        print(f"   • {warning}")
                        
            else:
                print("❌ Failed to create security template")
                
        except Exception as e:
            print(f"❌ Error in security template demo: {e}")
    
    async def demo_validation_system(self):
        """Demo the complete template validation system."""
        print("\n🔍 Demo 4: Complete Template Validation System")
        print("-" * 50)
        
        # Test validation on existing templates
        templates_to_validate = [
            "backend/fastapi_endpoint.jinja2",
            "backend/fastapi_auth_endpoint.jinja2",
            "backend/business_logic.jinja2"
        ]
        
        for template_name in templates_to_validate:
            try:
                print(f"\n📋 Validating: {template_name}")
                validation_result = self.validator.validate_template(template_name)
                
                print(f"   Status: {'✅ Valid' if validation_result.is_valid else '❌ Invalid'}")
                print(f"   Errors: {len(validation_result.errors)}")
                print(f"   Warnings: {len(validation_result.warnings)}")
                
                if validation_result.errors:
                    print("   ❌ Errors:")
                    for error in validation_result.errors[:3]:  # Show first 3 errors
                        print(f"      • {error}")
                
                if validation_result.warnings:
                    print("   ⚠️ Warnings:")
                    for warning in validation_result.warnings[:3]:  # Show first 3 warnings
                        print(f"      • {warning}")
                        
            except Exception as e:
                print(f"   ❌ Validation failed: {e}")
        
        # Test validation on content
        print("\n🧪 Testing content validation:")
        test_content = """
{{ user_input | safe }}  # This is a security risk
{% if user.is_admin %}
    {{ user.__dict__ }}  # This is dangerous
{% endif %}
"""
        
        validation_results = self.validator.validate_template_content(test_content)
        print(f"   Security issues found: {len([r for r in validation_results if r.severity == 'error'])}")
        
        for result in validation_results:
            if result.severity == "error":
                print(f"   ❌ {result.message}")
                if result.suggestion:
                    print(f"      💡 Suggestion: {result.suggestion}")
    
    async def demo_performance_optimization(self):
        """Demo template performance optimization."""
        print("\n⚡ Demo 5: Template Performance Optimization")
        print("-" * 50)
        
        # Test different rendering methods
        test_context = {
            "endpoint_prefix": "/api/v1",
            "endpoint_tag": "test",
            "request_model": "TestRequest",
            "response_model": "TestResponse",
            "http_method": "get",
            "endpoint_path": "/test",
            "endpoint_function_name": "test_endpoint",
            "auth_required": False,
            "endpoint_description": "Test endpoint",
            "request_fields": [{"name": "test", "type": "str", "description": "Test field"}],
            "response_fields": [{"name": "result", "type": "str", "description": "Test result"}]
        }
        
        template_name = "backend/fastapi_endpoint.jinja2"
        
        # Test 1: Standard rendering
        print("🔄 Testing standard rendering...")
        start_time = time.time()
        for i in range(10):
            result1 = self.template_engine.render_template(template_name, test_context)
        standard_time = time.time() - start_time
        print(f"   Standard rendering (10x): {standard_time:.4f}s")
        
        # Test 2: Compiled rendering
        print("⚡ Testing compiled rendering...")
        start_time = time.time()
        for i in range(10):
            result2 = self.template_engine.render_template_compiled(template_name, test_context)
        compiled_time = time.time() - start_time
        print(f"   Compiled rendering (10x): {compiled_time:.4f}s")
        
        # Test 3: Async rendering
        print("🚀 Testing async rendering...")
        start_time = time.time()
        async_tasks = []
        for i in range(10):
            task = self.template_engine.render_template_async(template_name, test_context)
            async_tasks.append(task)
        results = await asyncio.gather(*async_tasks)
        async_time = time.time() - start_time
        print(f"   Async rendering (10x): {async_time:.4f}s")
        
        # Performance comparison
        print("\n📊 Performance Comparison:")
        print(f"   Standard:  {standard_time:.4f}s")
        print(f"   Compiled:  {compiled_time:.4f}s ({(standard_time/compiled_time):.1f}x faster)")
        print(f"   Async:     {async_time:.4f}s ({(standard_time/async_time):.1f}x faster)")
        
        # Cache statistics
        print("\n📈 Cache Statistics:")
        cache_stats = self.template_engine.get_cache_stats()
        print(f"   Cache size: {cache_stats['cache_size']}")
        print(f"   Cache TTL: {cache_stats['cache_ttl']}s")
        print(f"   Cached templates: {len(cache_stats['cached_templates'])}")
        
        # Performance metrics
        print("\n📊 Performance Metrics:")
        metrics = self.template_engine.get_performance_metrics(template_name)
        if metrics:
            print(f"   Average render time: {metrics.get('average_render_time', 0):.4f}s")
            print(f"   Cache hit rate: {metrics.get('cache_hit_rate', 0):.1%}")
            print(f"   Access count: {metrics.get('access_count', 0)}")
        
        # Test cache optimization
        print("\n🔧 Testing cache optimization...")
        optimization_result = self.template_engine.optimize_cache()
        print(f"   Optimization result: {optimization_result['status']}")
        if optimization_result['status'] == 'optimized':
            print(f"   Templates removed: {optimization_result['removed_count']}")
            print(f"   Templates remaining: {optimization_result['remaining_count']}")


async def main():
    """Main demo function."""
    demo = Phase82TemplateSystemDemo()
    await demo.run_demo()


if __name__ == "__main__":
    asyncio.run(main()) 