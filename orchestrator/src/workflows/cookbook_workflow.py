"""
Cookbook Workflow for Phase 4.1 implementation.

This module provides workflows for recipe creation, validation, and management
in the Cookbook system, integrating with the existing Temporal workflow system.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..models.recipe import (
    Recipe, RecipeSearchQuery, RecipeValidationResult, 
    RecipeExecutionResult, RecipeStatus
)
from ..agents.reflector import ReflectorAgent
from ..agents.recipe_curator import RecipeCuratorAgent
from ..storage.cookbook_storage import CookbookStorage
from .agent_workflows import AgentWorkflow, SignalType, WorkflowSignal, WorkflowState


@activity.defn
async def create_reflector_agent() -> ReflectorAgent:
    """Activity to create a Reflector-Agent instance"""
    try:
        agent = ReflectorAgent()
        return agent
    except Exception as e:
        logger.error(f"Error creating Reflector-Agent: {e}")
        raise


@activity.defn
async def create_recipe_curator_agent() -> RecipeCuratorAgent:
    """Activity to create a Recipe Curator Agent instance"""
    try:
        agent = RecipeCuratorAgent()
        return agent
    except Exception as e:
        logger.error(f"Error creating Recipe Curator Agent: {e}")
        raise


@activity.defn
async def analyze_task_for_recipe(
    agent: ReflectorAgent,
    task: Task,
    execution_history: Dict[str, Any],
    final_output: Dict[str, Any]
) -> Optional[Recipe]:
    """Activity to analyze a task and create a recipe"""
    try:
        recipe = await agent.analyze_task_execution(task, execution_history, final_output)
        return recipe
    except Exception as e:
        logger.error(f"Error analyzing task for recipe: {e}")
        raise


@activity.defn
async def validate_recipe(agent: RecipeCuratorAgent, recipe: Recipe) -> RecipeValidationResult:
    """Activity to validate a recipe"""
    try:
        result = await agent.validate_recipe(recipe)
        return result
    except Exception as e:
        logger.error(f"Error validating recipe: {e}")
        raise


@activity.defn
async def search_recipes(query: RecipeSearchQuery) -> List[Dict[str, Any]]:
    """Activity to search for recipes"""
    try:
        storage = CookbookStorage()
        results = await storage.search_recipes(query)
        return [
            {
                "recipe": result.recipe,
                "relevance_score": result.relevance_score,
                "match_reasons": result.match_reasons
            }
            for result in results
        ]
    except Exception as e:
        logger.error(f"Error searching recipes: {e}")
        raise


@activity.defn
async def execute_recipe(
    recipe: Recipe,
    parameters: Dict[str, Any],
    task_context: Dict[str, Any]
) -> RecipeExecutionResult:
    """Activity to execute a recipe with given parameters"""
    try:
        start_time = datetime.utcnow()
        
        # Execute recipe steps
        output = {}
        errors = []
        
        for step in recipe.steps:
            try:
                step_result = await _execute_recipe_step(step, parameters, task_context)
                output[step.step_id] = step_result
            except Exception as e:
                error_msg = f"Step {step.step_id} failed: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        success = len(errors) == 0
        
        result = RecipeExecutionResult(
            recipe_id=recipe.recipe_id,
            success=success,
            output=output,
            errors=errors,
            execution_time=execution_time,
            parameter_values=parameters
        )
        
        # Save execution result
        storage = CookbookStorage()
        await storage.save_execution_result(result)
        
        return result
        
    except Exception as e:
        logger.error(f"Error executing recipe: {e}")
        raise


async def _execute_recipe_step(
    step: Any,
    parameters: Dict[str, Any],
    task_context: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute a single recipe step"""
    
    # This is a simplified implementation
    # In a full implementation, this would integrate with the actual development agents
    
    step_params = step.parameters.copy()
    
    # Substitute parameters
    for key, value in step_params.items():
        if isinstance(value, str) and value.startswith("{{") and value.endswith("}}"):
            param_name = value[2:-2]
            if param_name in parameters:
                step_params[key] = parameters[param_name]
    
    # Simulate step execution based on action type
    if step.action_type == "code_generation":
        return {
            "status": "completed",
            "output": f"Generated code for {step_params.get('file_type', 'unknown')}",
            "files_created": [step_params.get('file_type', 'unknown')]
        }
    elif step.action_type == "file_operation":
        return {
            "status": "completed",
            "output": f"Performed file operation: {step.description}",
            "files_modified": [step_params.get('file_path', 'unknown')]
        }
    elif step.action_type == "test_generation":
        return {
            "status": "completed",
            "output": f"Generated tests for {step_params.get('test_type', 'unit')}",
            "tests_created": [step_params.get('file_type', 'test.py')]
        }
    else:
        return {
            "status": "completed",
            "output": f"Executed step: {step.description}",
            "action_type": step.action_type
        }


@workflow.defn
class RecipeCreationWorkflow(AgentWorkflow):
    """Workflow for creating recipes from completed tasks"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        execution_history: Dict[str, Any],
        final_output: Dict[str, Any]
    ) -> Optional[Recipe]:
        """Main recipe creation workflow"""
        
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create Reflector-Agent
            reflector = await workflow.execute_activity(
                create_reflector_agent,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = reflector.name
            
            # Analyze task and create recipe
            recipe = await workflow.execute_activity(
                analyze_task_for_recipe,
                reflector,
                task,
                execution_history,
                final_output,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            if recipe:
                logger.info(f"Created recipe {recipe.recipe_id} from task {task.id}")
                
                # Send signal to parent workflow
                await self._send_signal(
                    SignalType.RECIPE_CREATED,
                    {
                        "recipe_id": recipe.recipe_id,
                        "recipe_name": recipe.name,
                        "task_id": task.id
                    }
                )
                
                return recipe
            else:
                logger.info(f"No recipe created for task {task.id}")
                return None
                
        except Exception as e:
            logger.exception(f"Error in recipe creation workflow: {e}")
            await self._send_signal(
                SignalType.ERROR,
                {
                    "error": str(e),
                    "task_id": task.id
                }
            )
            raise


@workflow.defn
class RecipeValidationWorkflow(AgentWorkflow):
    """Workflow for validating recipes"""
    
    @workflow.run
    async def run(self, recipe: Recipe) -> RecipeValidationResult:
        """Main recipe validation workflow"""
        
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=Task(
                id=f"validation_{recipe.recipe_id}",
                description=f"Validate recipe: {recipe.name}",
                assigned_agent_id="recipe_curator_agent"
            )
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create Recipe Curator Agent
            curator = await workflow.execute_activity(
                create_recipe_curator_agent,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = curator.name
            
            # Validate recipe
            result = await workflow.execute_activity(
                validate_recipe,
                curator,
                recipe,
                start_to_close_timeout=timedelta(minutes=15),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Send signal based on validation result
            if result.validation_status == "passed":
                await self._send_signal(
                    SignalType.RECIPE_VALIDATED,
                    {
                        "recipe_id": recipe.recipe_id,
                        "validation_status": "passed",
                        "quality_score": result.quality_score
                    }
                )
            elif result.validation_status == "failed":
                await self._send_signal(
                    SignalType.RECIPE_VALIDATION_FAILED,
                    {
                        "recipe_id": recipe.recipe_id,
                        "issues": result.issues,
                        "quality_score": result.quality_score
                    }
                )
            else:
                await self._send_signal(
                    SignalType.RECIPE_VALIDATION_WARNING,
                    {
                        "recipe_id": recipe.recipe_id,
                        "issues": result.issues,
                        "quality_score": result.quality_score
                    }
                )
            
            return result
            
        except Exception as e:
            logger.exception(f"Error in recipe validation workflow: {e}")
            await self._send_signal(
                SignalType.ERROR,
                {
                    "error": str(e),
                    "recipe_id": recipe.recipe_id
                }
            )
            raise


@workflow.defn
class RecipeSearchWorkflow(AgentWorkflow):
    """Workflow for searching recipes"""
    
    @workflow.run
    async def run(self, query: RecipeSearchQuery) -> List[Dict[str, Any]]:
        """Main recipe search workflow"""
        
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=Task(
                id=f"search_{datetime.utcnow().timestamp()}",
                description=f"Search recipes: {query.query}",
                assigned_agent_id="search_agent"
            )
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Search recipes
            results = await workflow.execute_activity(
                search_recipes,
                query,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Send signal with search results
            await self._send_signal(
                SignalType.RECIPE_SEARCH_COMPLETED,
                {
                    "query": query.query,
                    "result_count": len(results),
                    "results": results
                }
            )
            
            return results
            
        except Exception as e:
            logger.exception(f"Error in recipe search workflow: {e}")
            await self._send_signal(
                SignalType.ERROR,
                {
                    "error": str(e),
                    "query": query.query
                }
            )
            raise


@workflow.defn
class RecipeExecutionWorkflow(AgentWorkflow):
    """Workflow for executing recipes"""
    
    @workflow.run
    async def run(
        self,
        recipe: Recipe,
        parameters: Dict[str, Any],
        task_context: Dict[str, Any]
    ) -> RecipeExecutionResult:
        """Main recipe execution workflow"""
        
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=Task(
                id=f"execution_{recipe.recipe_id}_{datetime.utcnow().timestamp()}",
                description=f"Execute recipe: {recipe.name}",
                assigned_agent_id="execution_agent"
            )
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Execute recipe
            result = await workflow.execute_activity(
                execute_recipe,
                recipe,
                parameters,
                task_context,
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Send signal based on execution result
            if result.success:
                await self._send_signal(
                    SignalType.RECIPE_EXECUTION_COMPLETED,
                    {
                        "recipe_id": recipe.recipe_id,
                        "execution_id": result.execution_id,
                        "success": True,
                        "execution_time": result.execution_time
                    }
                )
            else:
                await self._send_signal(
                    SignalType.RECIPE_EXECUTION_FAILED,
                    {
                        "recipe_id": recipe.recipe_id,
                        "execution_id": result.execution_id,
                        "errors": result.errors,
                        "execution_time": result.execution_time
                    }
                )
            
            return result
            
        except Exception as e:
            logger.exception(f"Error in recipe execution workflow: {e}")
            await self._send_signal(
                SignalType.ERROR,
                {
                    "error": str(e),
                    "recipe_id": recipe.recipe_id
                }
            )
            raise


@workflow.defn
class CookbookMaintenanceWorkflow(AgentWorkflow):
    """Workflow for maintaining the Cookbook system"""
    
    @workflow.run
    async def run(self, maintenance_type: str, **kwargs) -> Dict[str, Any]:
        """Main cookbook maintenance workflow"""
        
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=Task(
                id=f"maintenance_{maintenance_type}_{datetime.utcnow().timestamp()}",
                description=f"Cookbook maintenance: {maintenance_type}",
                assigned_agent_id="maintenance_agent"
            )
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create Recipe Curator Agent
            curator = await workflow.execute_activity(
                create_recipe_curator_agent,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = curator.name
            
            if maintenance_type == "revalidation":
                # Re-validate recipes that need it
                days_threshold = kwargs.get("days_threshold", 30)
                recipes = await curator.get_recipes_needing_revalidation(days_threshold)
                
                results = []
                for recipe in recipes:
                    result = await curator.revalidate_recipe(recipe.recipe_id)
                    results.append(result)
                
                return {
                    "maintenance_type": "revalidation",
                    "recipes_processed": len(recipes),
                    "results": results
                }
                
            elif maintenance_type == "cleanup":
                # Clean up deprecated recipes
                storage = CookbookStorage()
                all_recipes = await storage.list_recipes()
                
                deprecated_recipes = [
                    recipe for recipe in all_recipes 
                    if recipe.status == RecipeStatus.DEPRECATED
                ]
                
                cleaned_count = 0
                for recipe in deprecated_recipes:
                    # Archive recipes that have been deprecated for more than 90 days
                    if (recipe.last_validated and 
                        (datetime.utcnow() - recipe.last_validated).days > 90):
                        success = await curator.archive_recipe(
                            recipe.recipe_id,
                            "Deprecated for more than 90 days"
                        )
                        if success:
                            cleaned_count += 1
                
                return {
                    "maintenance_type": "cleanup",
                    "deprecated_recipes_found": len(deprecated_recipes),
                    "recipes_archived": cleaned_count
                }
            
            else:
                raise ValueError(f"Unknown maintenance type: {maintenance_type}")
                
        except Exception as e:
            logger.exception(f"Error in cookbook maintenance workflow: {e}")
            await self._send_signal(
                SignalType.ERROR,
                {
                    "error": str(e),
                    "maintenance_type": maintenance_type
                }
            )
            raise


class CookbookWorkflowFactory:
    """Factory for creating cookbook workflows"""
    
    @staticmethod
    def create_workflow(workflow_type: str):
        """Create a workflow based on type"""
        workflows = {
            "recipe_creation": RecipeCreationWorkflow,
            "recipe_validation": RecipeValidationWorkflow,
            "recipe_search": RecipeSearchWorkflow,
            "recipe_execution": RecipeExecutionWorkflow,
            "cookbook_maintenance": CookbookMaintenanceWorkflow
        }
        
        workflow_class = workflows.get(workflow_type)
        if not workflow_class:
            raise ValueError(f"Unknown workflow type: {workflow_type}")
        
        return workflow_class 