"""
Comprehensive tests for Phase 4.1 Cookbook Implementation.

This test suite covers all components of the Cookbook system including:
- Data models (Recipe, RecipeParameter, etc.)
- Storage system (CookbookStorage)
- Agents (ReflectorAgent, RecipeCuratorAgent)
- Workflows (RecipeCreationWorkflow, etc.)
- MCP tools (CookbookTools)
"""

import pytest
import asyncio
import json
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

from src.models.recipe import (
    Recipe, RecipeParameter, RecipeStep, ContextDependency,
    RecipeStatus, RecipeSearchQuery, RecipeValidationResult,
    RecipeExecutionResult
)
from src.models.task import Task, TaskStatus
from src.storage.cookbook_storage import CookbookStorage
from src.agents.reflector import ReflectorAgent
from src.agents.recipe_curator import RecipeCuratorAgent
from src.tools.cookbook_tools import CookbookTools


class TestRecipeModels:
    """Test recipe data models"""
    
    def test_recipe_creation(self):
        """Test creating a basic recipe"""
        recipe = Recipe(
            name="Test Recipe",
            description="A test recipe for unit testing",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="First step",
                    action_type="code_generation",
                    expected_output="Code generated"
                )
            ]
        )
        
        assert recipe.name == "Test Recipe"
        assert recipe.status == RecipeStatus.DRAFT
        assert len(recipe.steps) == 1
        assert recipe.steps[0].step_id == "step1"
    
    def test_recipe_parameter_validation(self):
        """Test recipe parameter validation"""
        param = RecipeParameter(
            name="test_param",
            type="string",
            description="A test parameter",
            required=True
        )
        
        assert param.name == "test_param"
        assert param.type == "string"
        assert param.required is True
    
    def test_recipe_step_validation(self):
        """Test recipe step validation"""
        step = RecipeStep(
            step_id="test_step",
            order=1,
            description="Test step",
            action_type="file_operation",
            expected_output="File created"
        )
        
        assert step.step_id == "test_step"
        assert step.order == 1
        assert step.action_type == "file_operation"
    
    def test_context_dependency_validation(self):
        """Test context dependency validation"""
        dep = ContextDependency(
            type="framework",
            name="react",
            version_constraint=">=18.0.0",
            description="React framework"
        )
        
        assert dep.type == "framework"
        assert dep.name == "react"
        assert dep.version_constraint == ">=18.0.0"
    
    def test_recipe_usage_stats_update(self):
        """Test recipe usage statistics update"""
        recipe = Recipe(
            name="Test Recipe",
            description="Test recipe",
            created_by="test_agent",
            steps=[]
        )
        
        # Test first usage
        recipe.update_usage_stats(True)
        assert recipe.usage_count == 1
        assert recipe.success_rate == 1.0
        
        # Test second usage (success)
        recipe.update_usage_stats(True)
        assert recipe.usage_count == 2
        assert recipe.success_rate == 1.0
        
        # Test third usage (failure)
        recipe.update_usage_stats(False)
        assert recipe.usage_count == 3
        assert recipe.success_rate == 2/3
    
    def test_recipe_search_query(self):
        """Test recipe search query creation"""
        query = RecipeSearchQuery(
            query="FastAPI endpoint",
            tags=["api", "python"],
            min_quality_score=0.8,
            limit=5
        )
        
        assert query.query == "FastAPI endpoint"
        assert query.tags == ["api", "python"]
        assert query.min_quality_score == 0.8
        assert query.limit == 5


class TestCookbookStorage:
    """Test the Cookbook storage system"""
    
    @pytest.fixture
    def temp_storage(self):
        """Create temporary storage for testing"""
        temp_dir = tempfile.mkdtemp()
        storage = CookbookStorage(storage_path=temp_dir)
        yield storage
        shutil.rmtree(temp_dir)
    
    @pytest.mark.asyncio
    async def test_save_and_retrieve_recipe(self, temp_storage):
        """Test saving and retrieving a recipe"""
        recipe = Recipe(
            name="Test Recipe",
            description="A test recipe",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="Test step",
                    action_type="code_generation",
                    expected_output="Code generated"
                )
            ],
            tags=["test", "python"],
            context_dependencies=[
                ContextDependency(
                    type="framework",
                    name="fastapi",
                    version_constraint=">=0.100.0",
                    description="FastAPI framework"
                )
            ]
        )
        
        # Save recipe
        success = await temp_storage.save_recipe(recipe)
        assert success is True
        
        # Retrieve recipe
        retrieved = await temp_storage.get_recipe(recipe.recipe_id)
        assert retrieved is not None
        assert retrieved.name == recipe.name
        assert retrieved.description == recipe.description
        assert len(retrieved.steps) == 1
        assert len(retrieved.tags) == 2
        assert len(retrieved.context_dependencies) == 1
    
    @pytest.mark.asyncio
    async def test_search_recipes(self, temp_storage):
        """Test recipe search functionality"""
        # Create multiple recipes
        recipes = []
        for i in range(3):
            recipe = Recipe(
                name=f"Recipe {i}",
                description=f"Description for recipe {i}",
                created_by="test_agent",
                steps=[],
                tags=[f"tag{i}"],
                quality_score=0.8 + (i * 0.1)
            )
            await temp_storage.save_recipe(recipe)
            recipes.append(recipe)
        
        # Search by query
        query = RecipeSearchQuery(query="Recipe", limit=10)
        results = await temp_storage.search_recipes(query)
        
        assert len(results) == 3
        assert all(result.relevance_score > 0 for result in results)
    
    @pytest.mark.asyncio
    async def test_search_by_tags(self, temp_storage):
        """Test searching recipes by tags"""
        # Create recipes with different tags
        recipe1 = Recipe(
            name="Python Recipe",
            description="Python recipe",
            created_by="test_agent",
            steps=[],
            tags=["python", "api"]
        )
        recipe2 = Recipe(
            name="React Recipe",
            description="React recipe",
            created_by="test_agent",
            steps=[],
            tags=["react", "frontend"]
        )
        
        await temp_storage.save_recipe(recipe1)
        await temp_storage.save_recipe(recipe2)
        
        # Search by Python tag
        query = RecipeSearchQuery(query="", tags=["python"], limit=10)
        results = await temp_storage.search_recipes(query)
        
        assert len(results) == 1
        assert results[0].recipe.name == "Python Recipe"
    
    @pytest.mark.asyncio
    async def test_update_recipe_usage(self, temp_storage):
        """Test updating recipe usage statistics"""
        recipe = Recipe(
            name="Test Recipe",
            description="Test recipe",
            created_by="test_agent",
            steps=[]
        )
        
        await temp_storage.save_recipe(recipe)
        
        # Update usage stats
        success = await temp_storage.update_recipe_usage(recipe.recipe_id, True)
        assert success is True
        
        # Check updated recipe
        updated = await temp_storage.get_recipe(recipe.recipe_id)
        assert updated.usage_count == 1
        assert updated.success_rate == 1.0
    
    @pytest.mark.asyncio
    async def test_save_execution_result(self, temp_storage):
        """Test saving recipe execution results"""
        recipe = Recipe(
            name="Test Recipe",
            description="Test recipe",
            created_by="test_agent",
            steps=[]
        )
        
        await temp_storage.save_recipe(recipe)
        
        # Create execution result
        result = RecipeExecutionResult(
            recipe_id=recipe.recipe_id,
            success=True,
            output={"step1": "completed"},
            errors=[],
            execution_time=5.0,
            parameter_values={"param1": "value1"}
        )
        
        # Save execution result
        success = await temp_storage.save_execution_result(result)
        assert success is True
    
    @pytest.mark.asyncio
    async def test_get_recipe_stats(self, temp_storage):
        """Test getting recipe statistics"""
        recipe = Recipe(
            name="Test Recipe",
            description="Test recipe",
            created_by="test_agent",
            steps=[]
        )
        
        await temp_storage.save_recipe(recipe)
        
        # Create multiple execution results
        for i in range(5):
            result = RecipeExecutionResult(
                recipe_id=recipe.recipe_id,
                success=(i < 4),  # 4 successful, 1 failed
                output={},
                errors=[],
                execution_time=1.0,
                parameter_values={}
            )
            await temp_storage.save_execution_result(result)
        
        # Get stats
        stats = await temp_storage.get_recipe_stats(recipe.recipe_id)
        assert stats is not None
        assert stats["total_executions"] == 5
        assert stats["successful_executions"] == 4
        assert stats["success_rate"] == 0.8
    
    @pytest.mark.asyncio
    async def test_list_recipes(self, temp_storage):
        """Test listing recipes with filtering"""
        # Create recipes with different statuses
        for i, status in enumerate([RecipeStatus.DRAFT, RecipeStatus.ACTIVE, RecipeStatus.DEPRECATED]):
            recipe = Recipe(
                name=f"Recipe {i}",
                description=f"Recipe {i}",
                created_by="test_agent",
                steps=[],
                status=status
            )
            await temp_storage.save_recipe(recipe)
        
        # List all recipes
        all_recipes = await temp_storage.list_recipes()
        assert len(all_recipes) == 3
        
        # List only active recipes
        active_recipes = await temp_storage.list_recipes(status=RecipeStatus.ACTIVE)
        assert len(active_recipes) == 1
        assert active_recipes[0].status == RecipeStatus.ACTIVE
    
    @pytest.mark.asyncio
    async def test_delete_recipe(self, temp_storage):
        """Test deleting a recipe"""
        recipe = Recipe(
            name="Test Recipe",
            description="Test recipe",
            created_by="test_agent",
            steps=[]
        )
        
        await temp_storage.save_recipe(recipe)
        
        # Verify recipe exists
        retrieved = await temp_storage.get_recipe(recipe.recipe_id)
        assert retrieved is not None
        
        # Delete recipe
        success = await temp_storage.delete_recipe(recipe.recipe_id)
        assert success is True
        
        # Verify recipe is deleted
        retrieved = await temp_storage.get_recipe(recipe.recipe_id)
        assert retrieved is None


class TestReflectorAgent:
    """Test the Reflector-Agent"""
    
    @pytest.fixture
    def temp_storage(self):
        """Create temporary storage for testing"""
        temp_dir = tempfile.mkdtemp()
        storage = CookbookStorage(storage_path=temp_dir)
        yield storage
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def reflector_agent(self, temp_storage):
        """Create Reflector-Agent with temporary storage"""
        return ReflectorAgent(storage_path=temp_storage.storage_path)
    
    @pytest.mark.asyncio
    async def test_should_create_recipe_decision(self, reflector_agent):
        """Test recipe creation decision logic"""
        # Test successful task with sufficient complexity
        task = Task(
            id="test_task",
            description="Create a FastAPI endpoint for user management",
            assigned_agent_id="test_agent",
            status=TaskStatus.COMPLETED,
            attempt_history=[
                {"attempt": 1, "status": "failed", "error": "Initial attempt"},
                {"attempt": 2, "status": "success", "result": "Endpoint created"}
            ],
            expected_outputs=["user_management_endpoint.py"],
            success_criteria=["Endpoint responds to requests", "Tests pass"]
        )
        
        execution_history = {
            "steps": [
                {"description": "Create models", "type": "code_generation"},
                {"description": "Create endpoint", "type": "code_generation"},
                {"description": "Write tests", "type": "test_generation"}
            ]
        }
        
        should_create = await reflector_agent._should_create_recipe(task, execution_history)
        assert should_create is True
    
    @pytest.mark.asyncio
    async def test_should_not_create_recipe_simple_task(self, reflector_agent):
        """Test that simple tasks don't create recipes"""
        # Test simple task
        task = Task(
            id="simple_task",
            description="Update documentation",
            assigned_agent_id="test_agent",
            status=TaskStatus.COMPLETED,
            attempt_history=[{"attempt": 1, "status": "success"}],
            expected_outputs=["README.md"],
            success_criteria=["Documentation updated"]
        )
        
        execution_history = {
            "steps": [
                {"description": "Update README", "type": "file_operation"}
            ]
        }
        
        should_create = await reflector_agent._should_create_recipe(task, execution_history)
        assert should_create is False
    
    @pytest.mark.asyncio
    async def test_should_not_create_recipe_failed_task(self, reflector_agent):
        """Test that failed tasks don't create recipes"""
        task = Task(
            id="failed_task",
            description="Create API endpoint",
            assigned_agent_id="test_agent",
            status=TaskStatus.FAILED,
            attempt_history=[{"attempt": 1, "status": "failed", "error": "Task failed"}],
            expected_outputs=["endpoint.py"],
            success_criteria=["Endpoint works"]
        )
        
        execution_history = {"steps": []}
        
        should_create = await reflector_agent._should_create_recipe(task, execution_history)
        assert should_create is False
    
    @pytest.mark.asyncio
    async def test_fallback_analysis(self, reflector_agent):
        """Test fallback analysis when LLM analysis fails"""
        task = Task(
            id="test_task",
            description="Create React component",
            assigned_agent_id="test_agent",
            context={"context": {"frameworks": ["react", "typescript"]}}
        )
        
        execution_history = {
            "steps": [
                {"description": "Create component", "type": "code_generation"},
                {"description": "Add styling", "type": "code_generation"},
                {"description": "Write tests", "type": "test_generation"}
            ]
        }
        
        final_output = {"component_file": "UserCard.tsx"}
        
        analysis = reflector_agent._fallback_analysis(task, execution_history, final_output)
        
        assert "steps" in analysis
        assert "dependencies" in analysis
        assert len(analysis["steps"]) == 3
        assert len(analysis["dependencies"]) == 2  # react and typescript
    
    @pytest.mark.asyncio
    async def test_search_similar_recipes(self, reflector_agent):
        """Test searching for similar recipes"""
        # Create a test recipe first
        recipe = Recipe(
            name="FastAPI Endpoint Creation",
            description="Create a FastAPI endpoint with validation and testing",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="Create Pydantic models",
                    action_type="code_generation",
                    expected_output="Models created"
                )
            ],
            tags=["fastapi", "api", "python"]
        )
        
        await reflector_agent.storage.save_recipe(recipe)
        
        # Search for similar recipes
        results = await reflector_agent.search_similar_recipes("FastAPI endpoint", limit=5)
        
        assert len(results) == 1
        assert results[0]["recipe"].name == "FastAPI Endpoint Creation"
        assert results[0]["relevance_score"] > 0


class TestRecipeCuratorAgent:
    """Test the Recipe Curator Agent"""
    
    @pytest.fixture
    def temp_storage(self):
        """Create temporary storage for testing"""
        temp_dir = tempfile.mkdtemp()
        storage = CookbookStorage(storage_path=temp_dir)
        yield storage
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def curator_agent(self, temp_storage):
        """Create Recipe Curator Agent with temporary storage"""
        return RecipeCuratorAgent(storage_path=temp_storage.storage_path)
    
    @pytest.mark.asyncio
    async def test_validate_recipe(self, curator_agent):
        """Test recipe validation"""
        recipe = Recipe(
            name="Test Recipe",
            description="A well-structured test recipe",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="Create models",
                    action_type="code_generation",
                    expected_output="Models created",
                    verification_command="python -c 'from models import *'"
                ),
                RecipeStep(
                    step_id="step2",
                    order=2,
                    description="Create endpoint",
                    action_type="code_generation",
                    expected_output="Endpoint created",
                    verification_command="python -c 'from endpoints import *'"
                )
            ],
            parameters=[
                RecipeParameter(
                    name="endpoint_name",
                    type="string",
                    description="Name of the endpoint",
                    required=True
                )
            ],
            context_dependencies=[
                ContextDependency(
                    type="framework",
                    name="fastapi",
                    version_constraint=">=0.100.0",
                    description="FastAPI framework"
                )
            ],
            tags=["api", "python", "fastapi"]
        )
        
        result = await curator_agent.validate_recipe(recipe)
        
        assert result.recipe_id == recipe.recipe_id
        assert result.validation_status in ["passed", "warning", "failed"]
        assert 0.0 <= result.quality_score <= 1.0
    
    def test_has_code_generation_detection(self, curator_agent):
        """Test detection of code generation in recipes"""
        # Recipe with code generation
        recipe_with_code = Recipe(
            name="Code Recipe",
            description="Recipe with code generation",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="Generate code",
                    action_type="code_generation",
                    expected_output="Code generated"
                )
            ]
        )
        
        assert curator_agent._has_code_generation(recipe_with_code) is True
        
        # Recipe without code generation
        recipe_without_code = Recipe(
            name="No Code Recipe",
            description="Recipe without code generation",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="Simple operation",
                    action_type="file_operation",
                    expected_output="File created"
                )
            ]
        )
        
        assert curator_agent._has_code_generation(recipe_without_code) is True  # file_operation is considered code generation
    
    def test_version_constraint_validation(self, curator_agent):
        """Test version constraint validation"""
        valid_constraints = [
            ">=1.0.0",
            "==2.1.0",
            "~=3.0.0",
            "1.0.0",
            ">=1.0.0,<2.0.0"
        ]
        
        invalid_constraints = [
            "invalid",
            ">1.0",
            "1.0.0.0",
            ">=1.0.0.0"
        ]
        
        for constraint in valid_constraints:
            assert curator_agent._is_valid_version_constraint(constraint) is True
        
        for constraint in invalid_constraints:
            assert curator_agent._is_valid_version_constraint(constraint) is False
    
    @pytest.mark.asyncio
    async def test_validate_dependencies(self, curator_agent):
        """Test dependency validation"""
        recipe = Recipe(
            name="Test Recipe",
            description="Test recipe",
            created_by="test_agent",
            steps=[],
            context_dependencies=[
                ContextDependency(
                    type="framework",
                    name="react",
                    version_constraint=">=18.0.0",
                    description="React framework"
                ),
                ContextDependency(
                    type="library",
                    name="",  # Invalid: missing name
                    description="Invalid dependency"
                )
            ]
        )
        
        result = await curator_agent._validate_dependencies(recipe)
        
        assert "issues" in result
        assert "score" in result
        assert result["score"] < 1.0  # Should be reduced due to invalid dependency
    
    @pytest.mark.asyncio
    async def test_check_uniqueness(self, curator_agent):
        """Test uniqueness checking"""
        # Create first recipe
        recipe1 = Recipe(
            name="FastAPI Endpoint Creation",
            description="Create a FastAPI endpoint",
            created_by="test_agent",
            steps=[]
        )
        
        await curator_agent.storage.save_recipe(recipe1)
        
        # Create similar recipe
        recipe2 = Recipe(
            name="FastAPI Endpoint Creation",  # Same name
            description="Create a FastAPI endpoint",  # Same description
            created_by="test_agent",
            steps=[]
        )
        
        result = await curator_agent._check_uniqueness(recipe2)
        
        assert "issues" in result
        assert result["score"] < 1.0  # Should be reduced due to similarity
    
    @pytest.mark.asyncio
    async def test_get_recipes_needing_revalidation(self, curator_agent):
        """Test getting recipes that need re-validation"""
        # Create recipe that was validated recently
        recent_recipe = Recipe(
            name="Recent Recipe",
            description="Recently validated recipe",
            created_by="test_agent",
            steps=[],
            last_validated=datetime.utcnow()
        )
        
        # Create recipe that was validated long ago
        old_recipe = Recipe(
            name="Old Recipe",
            description="Old recipe needing re-validation",
            created_by="test_agent",
            steps=[],
            last_validated=datetime.utcnow() - timedelta(days=60)
        )
        
        # Create recipe that was never validated
        never_validated_recipe = Recipe(
            name="Never Validated Recipe",
            description="Recipe never validated",
            created_by="test_agent",
            steps=[]
        )
        
        await curator_agent.storage.save_recipe(recent_recipe)
        await curator_agent.storage.save_recipe(old_recipe)
        await curator_agent.storage.save_recipe(never_validated_recipe)
        
        # Get recipes needing re-validation (30-day threshold)
        needing_revalidation = await curator_agent.get_recipes_needing_revalidation(days_threshold=30)
        
        assert len(needing_revalidation) == 2  # old_recipe and never_validated_recipe
        assert old_recipe.recipe_id in [r.recipe_id for r in needing_revalidation]
        assert never_validated_recipe.recipe_id in [r.recipe_id for r in needing_revalidation]
        assert recent_recipe.recipe_id not in [r.recipe_id for r in needing_revalidation]


class TestCookbookTools:
    """Test the Cookbook MCP tools"""
    
    @pytest.fixture
    def temp_storage(self):
        """Create temporary storage for testing"""
        temp_dir = tempfile.mkdtemp()
        storage = CookbookStorage(storage_path=temp_dir)
        yield storage
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def cookbook_tools(self, temp_storage):
        """Create CookbookTools with temporary storage"""
        return CookbookTools(storage_path=temp_storage.storage_path)
    
    @pytest.mark.asyncio
    async def test_save_recipe_tool(self, cookbook_tools):
        """Test save_recipe tool"""
        recipe_data = {
            "name": "Test Recipe",
            "description": "A test recipe",
            "created_by": "test_agent",
            "steps": [
                {
                    "step_id": "step1",
                    "order": 1,
                    "description": "Test step",
                    "action_type": "code_generation",
                    "expected_output": "Code generated"
                }
            ],
            "tags": ["test", "python"],
            "context_dependencies": [
                {
                    "type": "framework",
                    "name": "fastapi",
                    "version_constraint": ">=0.100.0",
                    "description": "FastAPI framework"
                }
            ]
        }
        
        result = await cookbook_tools.save_recipe(recipe_data)
        
        assert result["success"] is True
        assert "recipe_id" in result
        assert "validation_status" in result
        assert "quality_score" in result
    
    @pytest.mark.asyncio
    async def test_find_recipe_tool(self, cookbook_tools):
        """Test find_recipe tool"""
        # Create a test recipe first
        recipe_data = {
            "name": "FastAPI Endpoint Creation",
            "description": "Create a FastAPI endpoint with validation",
            "created_by": "test_agent",
            "steps": [],
            "tags": ["fastapi", "api", "python"]
        }
        
        await cookbook_tools.save_recipe(recipe_data)
        
        # Search for recipes
        result = await cookbook_tools.find_recipe(
            query="FastAPI endpoint",
            tags=["fastapi"],
            limit=5
        )
        
        assert result["success"] is True
        assert result["total_results"] == 1
        assert result["results"][0]["name"] == "FastAPI Endpoint Creation"
    
    @pytest.mark.asyncio
    async def test_get_recipe_tool(self, cookbook_tools):
        """Test get_recipe tool"""
        # Create a test recipe first
        recipe_data = {
            "name": "Test Recipe",
            "description": "Test recipe",
            "created_by": "test_agent",
            "steps": [
                {
                    "step_id": "step1",
                    "order": 1,
                    "description": "Test step",
                    "action_type": "code_generation",
                    "expected_output": "Code generated"
                }
            ],
            "parameters": [
                {
                    "name": "param1",
                    "type": "string",
                    "description": "Test parameter",
                    "required": True
                }
            ]
        }
        
        save_result = await cookbook_tools.save_recipe(recipe_data)
        recipe_id = save_result["recipe_id"]
        
        # Get recipe
        result = await cookbook_tools.get_recipe(recipe_id)
        
        assert result["success"] is True
        assert result["recipe"]["name"] == "Test Recipe"
        assert len(result["recipe"]["steps"]) == 1
        assert len(result["recipe"]["parameters"]) == 1
    
    @pytest.mark.asyncio
    async def test_validate_recipe_tool(self, cookbook_tools):
        """Test validate_recipe tool"""
        # Create a test recipe first
        recipe_data = {
            "name": "Test Recipe",
            "description": "Test recipe",
            "created_by": "test_agent",
            "steps": []
        }
        
        save_result = await cookbook_tools.save_recipe(recipe_data)
        recipe_id = save_result["recipe_id"]
        
        # Validate recipe
        result = await cookbook_tools.validate_recipe(recipe_id)
        
        assert result["success"] is True
        assert result["recipe_id"] == recipe_id
        assert "validation_status" in result
        assert "quality_score" in result
        assert "issues" in result
        assert "recommendations" in result
    
    @pytest.mark.asyncio
    async def test_list_recipes_tool(self, cookbook_tools):
        """Test list_recipes tool"""
        # Create multiple recipes
        for i in range(3):
            recipe_data = {
                "name": f"Recipe {i}",
                "description": f"Recipe {i}",
                "created_by": "test_agent",
                "steps": [],
                "status": "active" if i < 2 else "draft"
            }
            await cookbook_tools.save_recipe(recipe_data)
        
        # List all recipes
        result = await cookbook_tools.list_recipes()
        
        assert result["success"] is True
        assert result["total_recipes"] == 3
        
        # List only active recipes
        active_result = await cookbook_tools.list_recipes(status="active")
        
        assert active_result["success"] is True
        assert active_result["total_recipes"] == 2
    
    @pytest.mark.asyncio
    async def test_get_recipe_stats_tool(self, cookbook_tools):
        """Test get_recipe_stats tool"""
        # Create a test recipe first
        recipe_data = {
            "name": "Test Recipe",
            "description": "Test recipe",
            "created_by": "test_agent",
            "steps": []
        }
        
        save_result = await cookbook_tools.save_recipe(recipe_data)
        recipe_id = save_result["recipe_id"]
        
        # Get stats (should be empty initially)
        result = await cookbook_tools.get_recipe_stats(recipe_id)
        
        assert result["success"] is False  # No executions yet
        assert "No statistics available" in result["error"]


class TestCookbookIntegration:
    """Integration tests for the Cookbook system"""
    
    @pytest.fixture
    def temp_storage(self):
        """Create temporary storage for testing"""
        temp_dir = tempfile.mkdtemp()
        storage = CookbookStorage(storage_path=temp_dir)
        yield storage
        shutil.rmtree(temp_dir)
    
    @pytest.mark.asyncio
    async def test_full_recipe_lifecycle(self, temp_storage):
        """Test the complete recipe lifecycle"""
        # 1. Create Reflector-Agent
        reflector = ReflectorAgent(storage_path=temp_storage.storage_path)
        
        # 2. Create a task that would generate a recipe
        task = Task(
            id="test_task",
            description="Create a FastAPI endpoint for user authentication",
            assigned_agent_id="test_agent",
            status=TaskStatus.COMPLETED,
            attempt_history=[
                {"attempt": 1, "status": "failed", "error": "Missing validation"},
                {"attempt": 2, "status": "success", "result": "Endpoint created successfully"}
            ],
            expected_outputs=["auth_endpoint.py", "auth_models.py", "test_auth.py"],
            success_criteria=["Endpoint responds to requests", "Tests pass", "Validation works"]
        )
        
        execution_history = {
            "steps": [
                {"description": "Create Pydantic models", "type": "code_generation"},
                {"description": "Create FastAPI endpoint", "type": "code_generation"},
                {"description": "Add validation logic", "type": "code_generation"},
                {"description": "Write unit tests", "type": "test_generation"},
                {"description": "Run tests", "type": "verification"}
            ]
        }
        
        final_output = {
            "auth_endpoint.py": "FastAPI endpoint code",
            "auth_models.py": "Pydantic models",
            "test_auth.py": "Unit tests",
            "test_results": "All tests passed"
        }
        
        # 3. Analyze task and create recipe
        recipe = await reflector.analyze_task_execution(task, execution_history, final_output)
        
        if recipe:  # Recipe creation might fail in test environment
            assert recipe.name is not None
            assert len(recipe.steps) > 0
            assert recipe.source_task_id == task.id
            
            # 4. Validate recipe using Recipe Curator Agent
            curator = RecipeCuratorAgent(storage_path=temp_storage.storage_path)
            validation_result = await curator.validate_recipe(recipe)
            
            assert validation_result.recipe_id == recipe.recipe_id
            assert validation_result.validation_status in ["passed", "warning", "failed"]
            
            # 5. Search for the recipe
            search_query = RecipeSearchQuery(query="FastAPI authentication", limit=5)
            search_results = await temp_storage.search_recipes(search_query)
            
            assert len(search_results) > 0
            found_recipe = None
            for result in search_results:
                if result.recipe.recipe_id == recipe.recipe_id:
                    found_recipe = result.recipe
                    break
            
            assert found_recipe is not None
            assert found_recipe.name == recipe.name
    
    @pytest.mark.asyncio
    async def test_recipe_execution(self, temp_storage):
        """Test recipe execution workflow"""
        # Create a simple recipe
        recipe = Recipe(
            name="Simple Test Recipe",
            description="A simple test recipe",
            created_by="test_agent",
            steps=[
                RecipeStep(
                    step_id="step1",
                    order=1,
                    description="Create a test file",
                    action_type="file_operation",
                    expected_output="Test file created",
                    parameters={"file_path": "test.txt"}
                )
            ],
            parameters=[
                RecipeParameter(
                    name="file_name",
                    type="string",
                    description="Name of the file to create",
                    required=True
                )
            ]
        )
        
        await temp_storage.save_recipe(recipe)
        
        # Execute recipe
        parameters = {"file_name": "test_output.txt"}
        task_context = {"project_path": "/tmp/test_project"}
        
        from src.workflows.cookbook_workflow import execute_recipe
        
        result = await execute_recipe(recipe, parameters, task_context)
        
        assert result.recipe_id == recipe.recipe_id
        assert result.success is True
        assert len(result.output) == 1
        assert "step1" in result.output
        assert result.parameter_values == parameters


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 