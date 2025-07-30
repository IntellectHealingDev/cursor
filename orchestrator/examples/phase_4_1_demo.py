"""
Phase 4.1 Cookbook Implementation Demo

This demo showcases the complete Cookbook system including:
- Recipe creation from task analysis
- Recipe validation and quality assessment
- Recipe search and discovery
- Recipe execution with parameters
- MCP tools integration
"""

import asyncio
import json
import tempfile
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

from src.models.recipe import (
    Recipe, RecipeParameter, RecipeStep, ContextDependency,
    RecipeStatus, RecipeSearchQuery
)
from src.models.task import Task, TaskStatus
from src.storage.cookbook_storage import CookbookStorage
from src.agents.reflector import ReflectorAgent
from src.agents.recipe_curator import RecipeCuratorAgent
from src.tools.cookbook_tools import CookbookTools


class CookbookDemo:
    """Demo class for showcasing the Cookbook system"""
    
    def __init__(self):
        self.temp_dir = tempfile.mkdtemp()
        self.storage = CookbookStorage(storage_path=self.temp_dir)
        self.reflector = ReflectorAgent(storage_path=self.temp_dir)
        self.curator = RecipeCuratorAgent(storage_path=self.temp_dir)
        self.tools = CookbookTools(storage_path=self.temp_dir)
    
    def cleanup(self):
        """Clean up temporary files"""
        shutil.rmtree(self.temp_dir)
    
    async def demo_recipe_creation(self):
        """Demo recipe creation from task analysis"""
        print("\n" + "="*60)
        print("DEMO 1: Recipe Creation from Task Analysis")
        print("="*60)
        
        # Create a realistic task that would generate a recipe
        task = Task(
            id="demo_task_001",
            description="Create a FastAPI endpoint for user authentication with JWT tokens",
            assigned_agent_id="backend_dev_agent",
            status=TaskStatus.COMPLETED,
            attempt_history=[
                {
                    "attempt": 1,
                    "status": "failed",
                    "error": "Missing JWT dependency",
                    "timestamp": datetime.utcnow().isoformat()
                },
                {
                    "attempt": 2,
                    "status": "failed",
                    "error": "Password hashing not implemented",
                    "timestamp": datetime.utcnow().isoformat()
                },
                {
                    "attempt": 3,
                    "status": "success",
                    "result": "Authentication endpoint created successfully",
                    "timestamp": datetime.utcnow().isoformat()
                }
            ],
            expected_outputs=[
                "auth_models.py",
                "auth_endpoint.py", 
                "auth_utils.py",
                "test_auth.py"
            ],
            success_criteria=[
                "POST /auth/register creates new user",
                "POST /auth/login returns JWT token",
                "GET /auth/me validates token",
                "All tests pass",
                "Password is properly hashed"
            ],
            context={
                "frameworks": ["fastapi", "pydantic"],
                "libraries": ["python-jose", "passlib", "bcrypt"],
                "database": "postgresql"
            }
        )
        
        execution_history = {
            "steps": [
                {
                    "description": "Create Pydantic models for User and Token",
                    "type": "code_generation",
                    "parameters": {"file_type": "models.py"},
                    "output": "Created User and TokenResponse models",
                    "verification": "python -c 'from auth_models import *'"
                },
                {
                    "description": "Implement password hashing utilities",
                    "type": "code_generation",
                    "parameters": {"file_type": "utils.py"},
                    "output": "Created hash_password and verify_password functions",
                    "verification": "python -c 'from auth_utils import *'"
                },
                {
                    "description": "Create JWT token utilities",
                    "type": "code_generation",
                    "parameters": {"file_type": "jwt_utils.py"},
                    "output": "Created create_token and verify_token functions",
                    "verification": "python -c 'from jwt_utils import *'"
                },
                {
                    "description": "Implement authentication endpoints",
                    "type": "code_generation",
                    "parameters": {"file_type": "endpoints.py"},
                    "output": "Created /auth/register, /auth/login, /auth/me endpoints",
                    "verification": "python -c 'from auth_endpoint import *'"
                },
                {
                    "description": "Write comprehensive unit tests",
                    "type": "test_generation",
                    "parameters": {"file_type": "test_auth.py"},
                    "output": "Created tests for all endpoints and utilities",
                    "verification": "pytest test_auth.py -v"
                },
                {
                    "description": "Run tests and verify functionality",
                    "type": "verification",
                    "parameters": {"command": "pytest"},
                    "output": "All tests passed",
                    "verification": "pytest test_auth.py -v"
                }
            ],
            "total_time": 45.5,
            "llm_calls": 12,
            "files_created": 4,
            "tests_written": 8
        }
        
        final_output = {
            "auth_models.py": "Pydantic models for User and TokenResponse",
            "auth_utils.py": "Password hashing and verification utilities",
            "jwt_utils.py": "JWT token creation and validation utilities",
            "auth_endpoint.py": "FastAPI endpoints for authentication",
            "test_auth.py": "Comprehensive unit tests",
            "requirements.txt": "Updated with new dependencies",
            "test_results": "All 8 tests passed",
            "api_docs": "Generated OpenAPI documentation"
        }
        
        print(f"Task: {task.description}")
        print(f"Status: {task.status}")
        print(f"Attempts: {len(task.attempt_history)}")
        print(f"Expected Outputs: {len(task.expected_outputs)} files")
        print(f"Success Criteria: {len(task.success_criteria)} items")
        
        # Analyze task and create recipe
        print("\nAnalyzing task execution and creating recipe...")
        recipe = await self.reflector.analyze_task_execution(task, execution_history, final_output)
        
        if recipe:
            print(f"✅ Recipe created successfully!")
            print(f"   Recipe ID: {recipe.recipe_id}")
            print(f"   Name: {recipe.name}")
            print(f"   Steps: {len(recipe.steps)}")
            print(f"   Parameters: {len(recipe.parameters)}")
            print(f"   Dependencies: {len(recipe.context_dependencies)}")
            print(f"   Tags: {recipe.tags}")
            
            return recipe
        else:
            print("❌ No recipe created (task may not meet criteria)")
            return None
    
    async def demo_recipe_validation(self, recipe: Recipe):
        """Demo recipe validation"""
        print("\n" + "="*60)
        print("DEMO 2: Recipe Validation and Quality Assessment")
        print("="*60)
        
        print(f"Validating recipe: {recipe.name}")
        print("Performing comprehensive validation...")
        
        validation_result = await self.curator.validate_recipe(recipe)
        
        print(f"✅ Validation completed!")
        print(f"   Status: {validation_result.validation_status}")
        print(f"   Quality Score: {validation_result.quality_score:.2f}")
        print(f"   Issues Found: {len(validation_result.issues)}")
        print(f"   Recommendations: {len(validation_result.recommendations)}")
        
        if validation_result.issues:
            print("\nIssues found:")
            for i, issue in enumerate(validation_result.issues, 1):
                print(f"   {i}. {issue}")
        
        if validation_result.recommendations:
            print("\nRecommendations:")
            for i, rec in enumerate(validation_result.recommendations, 1):
                print(f"   {i}. {rec}")
        
        return validation_result
    
    async def demo_recipe_search(self):
        """Demo recipe search functionality"""
        print("\n" + "="*60)
        print("DEMO 3: Recipe Search and Discovery")
        print("="*60)
        
        # Create multiple recipes for search demo
        recipes_data = [
            {
                "name": "React Component Creation",
                "description": "Create a new React component with TypeScript and styling",
                "tags": ["react", "typescript", "frontend", "component"],
                "context_dependencies": [
                    {"type": "framework", "name": "react", "version_constraint": ">=18.0.0"},
                    {"type": "language", "name": "typescript", "version_constraint": ">=4.9.0"}
                ]
            },
            {
                "name": "Database Migration Script",
                "description": "Create and run database migration scripts",
                "tags": ["database", "migration", "sql", "backend"],
                "context_dependencies": [
                    {"type": "database", "name": "postgresql", "version_constraint": ">=13.0"},
                    {"type": "tool", "name": "alembic", "version_constraint": ">=1.8.0"}
                ]
            },
            {
                "name": "API Documentation Generation",
                "description": "Generate comprehensive API documentation",
                "tags": ["api", "documentation", "swagger", "openapi"],
                "context_dependencies": [
                    {"type": "tool", "name": "swagger-ui", "version_constraint": ">=4.0.0"}
                ]
            }
        ]
        
        print("Creating sample recipes for search demo...")
        for recipe_data in recipes_data:
            recipe = Recipe(
                name=recipe_data["name"],
                description=recipe_data["description"],
                created_by="demo_agent",
                steps=[
                    RecipeStep(
                        step_id="step1",
                        order=1,
                        description="Sample step",
                        action_type="code_generation",
                        expected_output="Sample output"
                    )
                ],
                tags=recipe_data["tags"],
                context_dependencies=[
                    ContextDependency(**dep) for dep in recipe_data["context_dependencies"]
                ]
            )
            await self.storage.save_recipe(recipe)
            print(f"   Created: {recipe.name}")
        
        # Demo different search scenarios
        search_scenarios = [
            {
                "name": "Search by technology",
                "query": "React component",
                "description": "Finding React-related recipes"
            },
            {
                "name": "Search by tags",
                "query": "",
                "tags": ["api", "documentation"],
                "description": "Finding API documentation recipes"
            },
            {
                "name": "Search by dependency",
                "query": "postgresql",
                "description": "Finding PostgreSQL-related recipes"
            }
        ]
        
        for scenario in search_scenarios:
            print(f"\n{scenario['name']}: {scenario['description']}")
            
            query = RecipeSearchQuery(
                query=scenario["query"],
                tags=scenario.get("tags"),
                limit=5
            )
            
            results = await self.storage.search_recipes(query)
            
            if results:
                print(f"   Found {len(results)} recipes:")
                for i, result in enumerate(results, 1):
                    print(f"   {i}. {result.recipe.name} (Score: {result.relevance_score:.2f})")
                    if result.match_reasons:
                        print(f"      Matches: {', '.join(result.match_reasons)}")
            else:
                print("   No recipes found")
    
    async def demo_recipe_execution(self, recipe: Recipe):
        """Demo recipe execution"""
        print("\n" + "="*60)
        print("DEMO 4: Recipe Execution with Parameters")
        print("="*60)
        
        print(f"Executing recipe: {recipe.name}")
        
        # Prepare parameters for execution
        parameters = {
            "endpoint_name": "product_management",
            "http_method": "POST",
            "include_validation": True,
            "include_tests": True
        }
        
        task_context = {
            "project_path": "/tmp/demo_project",
            "frameworks": ["fastapi", "pydantic"],
            "database": "postgresql"
        }
        
        print(f"Parameters: {json.dumps(parameters, indent=2)}")
        print(f"Context: {json.dumps(task_context, indent=2)}")
        
        # Execute recipe
        from src.workflows.cookbook_workflow import execute_recipe
        
        print("\nExecuting recipe steps...")
        result = await execute_recipe(recipe, parameters, task_context)
        
        print(f"✅ Execution completed!")
        print(f"   Success: {result.success}")
        print(f"   Execution Time: {result.execution_time:.2f}s")
        print(f"   Steps Executed: {len(result.output)}")
        print(f"   Errors: {len(result.errors)}")
        
        if result.output:
            print("\nStep outputs:")
            for step_id, output in result.output.items():
                print(f"   {step_id}: {output}")
        
        if result.errors:
            print("\nErrors encountered:")
            for error in result.errors:
                print(f"   - {error}")
        
        return result
    
    async def demo_mcp_tools(self):
        """Demo MCP tools integration"""
        print("\n" + "="*60)
        print("DEMO 5: MCP Tools Integration")
        print("="*60)
        
        print("Demonstrating MCP tools for recipe management...")
        
        # Demo save_recipe tool
        print("\n1. Saving recipe via MCP tool:")
        recipe_data = {
            "name": "MCP Demo Recipe",
            "description": "Recipe created via MCP tool",
            "created_by": "mcp_demo_agent",
            "steps": [
                {
                    "step_id": "mcp_step1",
                    "order": 1,
                    "description": "MCP demo step",
                    "action_type": "code_generation",
                    "expected_output": "Demo code generated"
                }
            ],
            "tags": ["mcp", "demo", "tool"],
            "parameters": [
                {
                    "name": "demo_param",
                    "type": "string",
                    "description": "Demo parameter",
                    "required": True
                }
            ]
        }
        
        save_result = await self.tools.save_recipe(recipe_data)
        print(f"   Save result: {save_result['success']}")
        if save_result['success']:
            recipe_id = save_result['recipe_id']
            print(f"   Recipe ID: {recipe_id}")
        
        # Demo find_recipe tool
        print("\n2. Finding recipes via MCP tool:")
        search_result = await self.tools.find_recipe(
            query="demo",
            tags=["demo"],
            limit=5
        )
        
        print(f"   Search result: {search_result['success']}")
        if search_result['success']:
            print(f"   Found {search_result['total_results']} recipes")
            for recipe_info in search_result['results']:
                print(f"   - {recipe_info['name']} (Score: {recipe_info['relevance_score']:.2f})")
        
        # Demo get_recipe tool
        if save_result['success']:
            print(f"\n3. Getting recipe details via MCP tool:")
            get_result = await self.tools.get_recipe(recipe_id)
            
            print(f"   Get result: {get_result['success']}")
            if get_result['success']:
                recipe_info = get_result['recipe']
                print(f"   Recipe: {recipe_info['name']}")
                print(f"   Steps: {len(recipe_info['steps'])}")
                print(f"   Parameters: {len(recipe_info['parameters'])}")
        
        # Demo list_recipes tool
        print("\n4. Listing recipes via MCP tool:")
        list_result = await self.tools.list_recipes(status="active", limit=10)
        
        print(f"   List result: {list_result['success']}")
        if list_result['success']:
            print(f"   Total recipes: {list_result['total_recipes']}")
            for recipe_info in list_result['recipes'][:3]:  # Show first 3
                print(f"   - {recipe_info['name']} ({recipe_info['status']})")
    
    async def demo_recipe_maintenance(self):
        """Demo recipe maintenance features"""
        print("\n" + "="*60)
        print("DEMO 6: Recipe Maintenance and Quality Management")
        print("="*60)
        
        # Create recipes that need maintenance
        print("Creating recipes for maintenance demo...")
        
        # Recipe that needs re-validation
        old_recipe = Recipe(
            name="Old Recipe Needing Re-validation",
            description="This recipe was created a long time ago",
            created_by="demo_agent",
            steps=[],
            last_validated=datetime(2023, 1, 1),  # Very old
            quality_score=0.7
        )
        await self.storage.save_recipe(old_recipe)
        
        # Recipe that should be deprecated
        deprecated_recipe = Recipe(
            name="Deprecated Recipe",
            description="This recipe is outdated and should be deprecated",
            created_by="demo_agent",
            steps=[],
            status=RecipeStatus.ACTIVE,
            quality_score=0.3,  # Low quality
            usage_count=0  # Never used
        )
        await self.storage.save_recipe(deprecated_recipe)
        
        print(f"   Created: {old_recipe.name}")
        print(f"   Created: {deprecated_recipe.name}")
        
        # Demo getting recipes needing re-validation
        print("\n1. Finding recipes needing re-validation:")
        needing_revalidation = await self.curator.get_recipes_needing_revalidation(days_threshold=30)
        
        print(f"   Found {len(needing_revalidation)} recipes needing re-validation:")
        for recipe in needing_revalidation:
            print(f"   - {recipe.name} (Last validated: {recipe.last_validated})")
        
        # Demo re-validation
        if needing_revalidation:
            print(f"\n2. Re-validating recipe: {needing_revalidation[0].name}")
            revalidation_result = await self.curator.revalidate_recipe(needing_revalidation[0].recipe_id)
            
            print(f"   Re-validation status: {revalidation_result.validation_status}")
            print(f"   New quality score: {revalidation_result.quality_score:.2f}")
        
        # Demo deprecation
        print(f"\n3. Deprecating low-quality recipe: {deprecated_recipe.name}")
        deprecation_success = await self.curator.deprecate_recipe(
            deprecated_recipe.recipe_id,
            "Low quality score and no usage"
        )
        
        print(f"   Deprecation success: {deprecation_success}")
        
        # Show updated recipe status
        updated_recipe = await self.storage.get_recipe(deprecated_recipe.recipe_id)
        if updated_recipe:
            print(f"   Updated status: {updated_recipe.status}")
    
    async def run_full_demo(self):
        """Run the complete demo"""
        print("🚀 Starting Phase 4.1 Cookbook Implementation Demo")
        print("This demo showcases the complete Cookbook system for knowledge reuse")
        
        try:
            # Demo 1: Recipe Creation
            recipe = await self.demo_recipe_creation()
            
            if recipe:
                # Demo 2: Recipe Validation
                await self.demo_recipe_validation(recipe)
                
                # Demo 3: Recipe Search
                await self.demo_recipe_search()
                
                # Demo 4: Recipe Execution
                await self.demo_recipe_execution(recipe)
            
            # Demo 5: MCP Tools
            await self.demo_mcp_tools()
            
            # Demo 6: Recipe Maintenance
            await self.demo_recipe_maintenance()
            
            print("\n" + "="*60)
            print("🎉 Demo completed successfully!")
            print("="*60)
            print("\nKey features demonstrated:")
            print("✅ Recipe creation from task analysis")
            print("✅ Comprehensive recipe validation")
            print("✅ Semantic recipe search")
            print("✅ Parameterized recipe execution")
            print("✅ MCP tools integration")
            print("✅ Recipe maintenance and quality management")
            print("\nThe Cookbook system enables:")
            print("• Knowledge reuse across projects")
            print("• Quality assurance for recipes")
            print("• Easy discovery of existing solutions")
            print("• Automated recipe maintenance")
            print("• Integration with existing MCP infrastructure")
            
        except Exception as e:
            print(f"\n❌ Demo failed with error: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            self.cleanup()


async def main():
    """Main function to run the demo"""
    demo = CookbookDemo()
    await demo.run_full_demo()


if __name__ == "__main__":
    asyncio.run(main()) 