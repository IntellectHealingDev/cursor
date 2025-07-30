"""
Reflector-Agent for Phase 4.1 Cookbook Implementation.

This agent analyzes successful task executions and creates reusable recipes
for the Cookbook system, enabling knowledge reuse across projects.
"""

import asyncio
import json
import re
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from loguru import logger

from mcp_agent.workflows.llm.augmented_llm import RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..agents.base import BaseDevAgent
from ..models.recipe import (
    Recipe, RecipeParameter, RecipeStep, ContextDependency,
    RecipeStatus
)
from ..models.task import Task, TaskStatus
from ..storage.cookbook_storage import CookbookStorage


class ReflectorAgent(BaseDevAgent):
    """Agent that analyzes successful task executions and creates recipes.
    
    This agent is automatically invoked by parent orchestrators after complex
    tasks are successfully completed and verified. It analyzes the execution
    history and creates structured recipes for future reuse.
    """
    
    def __init__(self, storage_path: str = "data/cookbook"):
        super().__init__(
            name="reflector_agent",
            capabilities=[
                "task_analysis",
                "recipe_generation", 
                "pattern_extraction",
                "knowledge_generalization",
                "code_analysis"
            ],
            instruction="""You are a Reflector-Agent responsible for analyzing successful task executions 
            and creating reusable recipes for the Cookbook system. Your role is to:
            
            1. Analyze task execution history and identify successful patterns
            2. Extract reusable steps and parameters from completed tasks
            3. Generate structured recipes with clear steps and verification commands
            4. Identify context dependencies and requirements
            5. Create high-quality, reusable knowledge artifacts
            
            Always focus on creating recipes that are:
            - Generalizable across different contexts
            - Well-documented with clear parameters
            - Include proper verification steps
            - Have appropriate context dependencies
            """,
            server_names=["zen", "dockashell", "github"]
        )
        
        self.storage = CookbookStorage(storage_path)
        self.llm = AnthropicAugmentedLLM()
    
    async def analyze_task_execution(
        self, 
        task: Task, 
        execution_history: Dict[str, Any],
        final_output: Dict[str, Any]
    ) -> Optional[Recipe]:
        """Analyze a completed task and create a recipe if appropriate.
        
        Args:
            task: The completed task
            execution_history: Detailed execution history from Temporal
            final_output: Final output and artifacts from the task
            
        Returns:
            Recipe if analysis suggests creating one, None otherwise
        """
        try:
            # Determine if this task is worth creating a recipe for
            if not await self._should_create_recipe(task, execution_history):
                logger.info(f"Task {task.id} not suitable for recipe creation")
                return None
            
            # Analyze the task execution
            analysis = await self._analyze_execution(task, execution_history, final_output)
            
            # Generate recipe using LLM
            recipe = await self._generate_recipe(task, analysis)
            
            if recipe:
                # Save recipe to storage
                success = await self.storage.save_recipe(recipe)
                if success:
                    logger.info(f"Created recipe {recipe.recipe_id} from task {task.id}")
                    return recipe
                else:
                    logger.error(f"Failed to save recipe for task {task.id}")
            
            return None
            
        except Exception as e:
            logger.exception(f"Error analyzing task execution {task.id}: {e}")
            return None
    
    async def _should_create_recipe(self, task: Task, execution_history: Dict[str, Any]) -> bool:
        """Determine if a task is worth creating a recipe for."""
        
        # Check if task was successful
        if task.status != TaskStatus.COMPLETED:
            return False
        
        # Check if task has sufficient complexity
        if len(task.attempt_history) < 2:  # Too simple
            return False
        
        # Check if task has clear steps and outputs
        if not task.expected_outputs or not task.success_criteria:
            return False
        
        # Check if task involves code generation or complex operations
        task_description = task.description.lower()
        code_keywords = [
            "generate", "create", "implement", "build", "develop", 
            "api", "endpoint", "component", "function", "class",
            "database", "model", "test", "validation"
        ]
        
        has_code_operations = any(keyword in task_description for keyword in code_keywords)
        if not has_code_operations:
            return False
        
        # Check if task has reusable patterns
        if len(execution_history.get("steps", [])) < 3:
            return False
        
        return True
    
    async def _analyze_execution(
        self, 
        task: Task, 
        execution_history: Dict[str, Any],
        final_output: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze the execution history and extract patterns."""
        
        analysis_prompt = f"""
        Analyze this successful task execution and extract reusable patterns:
        
        Task: {task.description}
        Expected Outputs: {task.expected_outputs}
        Success Criteria: {task.success_criteria}
        Attempt History: {json.dumps(task.attempt_history, indent=2)}
        Execution History: {json.dumps(execution_history, indent=2)}
        Final Output: {json.dumps(final_output, indent=2)}
        
        Extract the following information:
        1. Key steps that were performed
        2. Parameters that could be made configurable
        3. Dependencies and requirements
        4. Verification commands or checks
        5. Common patterns that could be reused
        6. Context dependencies (frameworks, libraries, etc.)
        
        Return your analysis as a structured JSON object.
        """
        
        try:
            result = await self.llm.generate_str(
                message=analysis_prompt,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.3
                )
            )
            
            # Parse the JSON response
            analysis = json.loads(result)
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing execution: {e}")
            # Fallback analysis
            return self._fallback_analysis(task, execution_history, final_output)
    
    def _fallback_analysis(
        self, 
        task: Task, 
        execution_history: Dict[str, Any],
        final_output: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Fallback analysis when LLM analysis fails."""
        
        # Extract basic information
        steps = []
        for i, step in enumerate(execution_history.get("steps", [])):
            steps.append({
                "step_id": f"step_{i+1}",
                "order": i + 1,
                "description": step.get("description", f"Step {i+1}"),
                "action_type": step.get("type", "unknown"),
                "parameters": step.get("parameters", {}),
                "expected_output": step.get("output", "Step completed"),
                "verification_command": step.get("verification", None)
            })
        
        # Extract dependencies from context
        dependencies = []
        if "context" in task.context:
            context = task.context["context"]
            if "frameworks" in context:
                for framework in context["frameworks"]:
                    dependencies.append({
                        "type": "framework",
                        "name": framework,
                        "version_constraint": None,
                        "description": f"Required framework: {framework}"
                    })
        
        return {
            "steps": steps,
            "parameters": [],
            "dependencies": dependencies,
            "verification_commands": [],
            "patterns": [],
            "context_dependencies": dependencies
        }
    
    async def _generate_recipe(self, task: Task, analysis: Dict[str, Any]) -> Optional[Recipe]:
        """Generate a recipe from the analysis."""
        
        recipe_prompt = f"""
        Create a structured recipe from this task analysis:
        
        Task: {task.description}
        Analysis: {json.dumps(analysis, indent=2)}
        
        Create a recipe with the following structure:
        1. A clear, descriptive name
        2. A detailed description of what the recipe does
        3. Configurable parameters with types and descriptions
        4. Ordered steps with clear descriptions and expected outputs
        5. Verification commands to ensure success
        6. Context dependencies (frameworks, libraries, versions)
        7. Relevant tags for categorization
        
        The recipe should be:
        - Generalizable (not specific to the original task)
        - Well-documented with clear parameters
        - Include proper verification steps
        - Have appropriate context dependencies
        
        Return the recipe as a JSON object matching the Recipe model structure.
        """
        
        try:
            result = await self.llm.generate_str(
                message=recipe_prompt,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.4
                )
            )
            
            # Parse and validate the recipe
            recipe_data = json.loads(result)
            recipe = Recipe.from_dict(recipe_data)
            
            # Set metadata
            recipe.created_by = self.name
            recipe.source_task_id = task.id
            recipe.source_agent_id = task.assigned_agent_id
            recipe.status = RecipeStatus.DRAFT
            
            return recipe
            
        except Exception as e:
            logger.error(f"Error generating recipe: {e}")
            return None
    
    async def create_recipe_from_template(
        self, 
        template_name: str,
        parameters: Dict[str, Any]
    ) -> Optional[Recipe]:
        """Create a recipe from a template with parameters."""
        
        # Get template
        template = await self._get_recipe_template(template_name)
        if not template:
            return None
        
        # Apply parameters to template
        recipe = await self._apply_template_parameters(template, parameters)
        
        if recipe:
            # Save recipe
            success = await self.storage.save_recipe(recipe)
            if success:
                logger.info(f"Created recipe {recipe.recipe_id} from template {template_name}")
                return recipe
        
        return None
    
    async def _get_recipe_template(self, template_name: str) -> Optional[Dict[str, Any]]:
        """Get a recipe template by name."""
        
        # Common recipe templates
        templates = {
            "fastapi_endpoint": {
                "name": "FastAPI Endpoint Creation",
                "description": "Create a new FastAPI endpoint with proper structure, validation, and testing",
                "parameters": [
                    {
                        "name": "endpoint_name",
                        "type": "string",
                        "description": "Name of the endpoint (e.g., 'user_management')",
                        "required": True
                    },
                    {
                        "name": "http_method",
                        "type": "string",
                        "description": "HTTP method (GET, POST, PUT, DELETE)",
                        "required": True,
                        "default_value": "GET"
                    },
                    {
                        "name": "include_validation",
                        "type": "boolean",
                        "description": "Include Pydantic validation models",
                        "required": False,
                        "default_value": True
                    },
                    {
                        "name": "include_tests",
                        "type": "boolean",
                        "description": "Include unit tests",
                        "required": False,
                        "default_value": True
                    }
                ],
                "steps": [
                    {
                        "step_id": "create_models",
                        "order": 1,
                        "description": "Create Pydantic models for request/response validation",
                        "action_type": "code_generation",
                        "parameters": {"file_type": "models.py"},
                        "expected_output": "Pydantic models file created",
                        "verification_command": "python -c 'from models import *'"
                    },
                    {
                        "step_id": "create_endpoint",
                        "order": 2,
                        "description": "Create the FastAPI endpoint with proper routing",
                        "action_type": "code_generation",
                        "parameters": {"file_type": "endpoints.py"},
                        "expected_output": "Endpoint file created with proper FastAPI structure",
                        "verification_command": "python -c 'from endpoints import *'"
                    },
                    {
                        "step_id": "create_tests",
                        "order": 3,
                        "description": "Create comprehensive unit tests",
                        "action_type": "test_generation",
                        "parameters": {"file_type": "test_endpoints.py"},
                        "expected_output": "Test file created with proper test cases",
                        "verification_command": "pytest test_endpoints.py -v"
                    }
                ],
                "context_dependencies": [
                    {
                        "type": "framework",
                        "name": "fastapi",
                        "version_constraint": ">=0.100.0",
                        "description": "FastAPI web framework"
                    },
                    {
                        "type": "library",
                        "name": "pydantic",
                        "version_constraint": ">=2.0.0",
                        "description": "Data validation library"
                    }
                ],
                "tags": ["fastapi", "endpoint", "api", "python", "backend"]
            },
            "react_component": {
                "name": "React Component Creation",
                "description": "Create a new React component with TypeScript, styling, and testing",
                "parameters": [
                    {
                        "name": "component_name",
                        "type": "string",
                        "description": "Name of the component (e.g., 'UserCard')",
                        "required": True
                    },
                    {
                        "name": "component_type",
                        "type": "string",
                        "description": "Type of component (functional, class)",
                        "required": False,
                        "default_value": "functional"
                    },
                    {
                        "name": "include_styling",
                        "type": "boolean",
                        "description": "Include CSS/styled-components",
                        "required": False,
                        "default_value": True
                    },
                    {
                        "name": "include_tests",
                        "type": "boolean",
                        "description": "Include unit tests",
                        "required": False,
                        "default_value": True
                    }
                ],
                "steps": [
                    {
                        "step_id": "create_component",
                        "order": 1,
                        "description": "Create the React component file",
                        "action_type": "code_generation",
                        "parameters": {"file_type": "tsx"},
                        "expected_output": "React component file created",
                        "verification_command": "npx tsc --noEmit"
                    },
                    {
                        "step_id": "create_styles",
                        "order": 2,
                        "description": "Create styling file",
                        "action_type": "code_generation",
                        "parameters": {"file_type": "css"},
                        "expected_output": "CSS file created",
                        "verification_command": "npm run lint"
                    },
                    {
                        "step_id": "create_tests",
                        "order": 3,
                        "description": "Create unit tests",
                        "action_type": "test_generation",
                        "parameters": {"file_type": "test.tsx"},
                        "expected_output": "Test file created",
                        "verification_command": "npm test"
                    }
                ],
                "context_dependencies": [
                    {
                        "type": "framework",
                        "name": "react",
                        "version_constraint": ">=18.0.0",
                        "description": "React library"
                    },
                    {
                        "type": "language",
                        "name": "typescript",
                        "version_constraint": ">=4.9.0",
                        "description": "TypeScript language"
                    }
                ],
                "tags": ["react", "component", "typescript", "frontend", "ui"]
            }
        }
        
        return templates.get(template_name)
    
    async def _apply_template_parameters(
        self, 
        template: Dict[str, Any], 
        parameters: Dict[str, Any]
    ) -> Optional[Recipe]:
        """Apply parameters to a template to create a recipe."""
        
        try:
            # Create recipe from template
            recipe = Recipe(
                name=template["name"],
                description=template["description"],
                created_by=self.name,
                steps=[
                    RecipeStep(**step) for step in template["steps"]
                ],
                context_dependencies=[
                    ContextDependency(**dep) for dep in template["context_dependencies"]
                ],
                tags=template["tags"]
            )
            
            # Add parameters
            for param_data in template["parameters"]:
                param = RecipeParameter(**param_data)
                recipe.parameters.append(param)
            
            return recipe
            
        except Exception as e:
            logger.error(f"Error applying template parameters: {e}")
            return None
    
    async def search_similar_recipes(self, task_description: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search for similar recipes that might be relevant to a task."""
        
        from ..models.recipe import RecipeSearchQuery
        
        query = RecipeSearchQuery(
            query=task_description,
            limit=limit
        )
        
        results = await self.storage.search_recipes(query)
        return [
            {
                "recipe": result.recipe,
                "relevance_score": result.relevance_score,
                "match_reasons": result.match_reasons
            }
            for result in results
        ]
    
    async def get_recipe_recommendations(self, task: Task) -> List[Dict[str, Any]]:
        """Get recipe recommendations for a task."""
        
        # Search for similar recipes
        similar_recipes = await self.search_similar_recipes(task.description)
        
        # Filter by context compatibility
        recommendations = []
        for result in similar_recipes:
            recipe = result["recipe"]
            
            # Check if recipe dependencies are compatible
            compatible = await self._check_recipe_compatibility(recipe, task)
            if compatible:
                recommendations.append({
                    "recipe": recipe,
                    "relevance_score": result["relevance_score"],
                    "match_reasons": result["match_reasons"],
                    "compatibility_score": 1.0
                })
        
        return recommendations
    
    async def _check_recipe_compatibility(self, recipe: Recipe, task: Task) -> bool:
        """Check if a recipe is compatible with the current task context."""
        
        # Check context dependencies
        task_context = task.context.get("context", {})
        
        for dep in recipe.context_dependencies:
            if dep.type == "framework":
                if "frameworks" not in task_context:
                    return False
                if dep.name not in task_context["frameworks"]:
                    return False
        
        return True 