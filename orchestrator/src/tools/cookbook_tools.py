"""
MCP Tools for the Cookbook system - Phase 4.1 implementation.

This module provides MCP tools for recipe management that can be exposed
through the Zen server, enabling agents to save and find recipes.
"""

import asyncio
import json
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp import StdioServerParameters
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolRequest, CallToolResult, ListToolsRequest, ListToolsResult,
    Tool, TextContent, ImageContent, EmbeddedResource
)

from ..models.recipe import (
    Recipe, RecipeSearchQuery, RecipeStatus, RecipeValidationResult
)
from ..storage.cookbook_storage import CookbookStorage
from ..agents.reflector import ReflectorAgent
from ..agents.recipe_curator import RecipeCuratorAgent


class CookbookTools:
    """MCP tools for Cookbook system management"""
    
    def __init__(self, storage_path: str = "data/cookbook"):
        self.storage = CookbookStorage(storage_path)
        self.reflector = ReflectorAgent(storage_path)
        self.curator = RecipeCuratorAgent(storage_path)
    
    async def save_recipe(self, recipe_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save a recipe to the Cookbook system.
        
        Args:
            recipe_data: Recipe data in JSON format
            
        Returns:
            Result of the save operation
        """
        try:
            # Parse recipe data
            recipe = Recipe.from_dict(recipe_data)
            
            # Save to storage
            success = await self.storage.save_recipe(recipe)
            
            if success:
                # Validate recipe
                validation_result = await self.curator.validate_recipe(recipe)
                
                return {
                    "success": True,
                    "recipe_id": recipe.recipe_id,
                    "message": f"Recipe '{recipe.name}' saved successfully",
                    "validation_status": validation_result.validation_status,
                    "quality_score": validation_result.quality_score
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to save recipe to storage"
                }
                
        except Exception as e:
            logger.error(f"Error saving recipe: {e}")
            return {
                "success": False,
                "error": f"Error saving recipe: {str(e)}"
            }
    
    async def find_recipe(
        self, 
        query: str,
        tags: Optional[List[str]] = None,
        context_dependencies: Optional[List[str]] = None,
        min_quality_score: Optional[float] = None,
        min_success_rate: Optional[float] = None,
        status: Optional[str] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Find recipes matching the search criteria.
        
        Args:
            query: Natural language search query
            tags: Filter by tags
            context_dependencies: Filter by context dependencies
            min_quality_score: Minimum quality score (0.0-1.0)
            min_success_rate: Minimum success rate (0.0-1.0)
            status: Filter by status (draft, active, deprecated, archived)
            limit: Maximum number of results
            
        Returns:
            Search results with recipes and relevance scores
        """
        try:
            # Parse status
            recipe_status = None
            if status:
                try:
                    recipe_status = RecipeStatus(status)
                except ValueError:
                    return {
                        "success": False,
                        "error": f"Invalid status: {status}. Valid values: draft, active, deprecated, archived"
                    }
            
            # Create search query
            search_query = RecipeSearchQuery(
                query=query,
                tags=tags,
                context_dependencies=context_dependencies,
                min_quality_score=min_quality_score,
                min_success_rate=min_success_rate,
                status=recipe_status,
                limit=limit
            )
            
            # Search recipes
            results = await self.storage.search_recipes(search_query)
            
            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "recipe_id": result.recipe.recipe_id,
                    "name": result.recipe.name,
                    "description": result.recipe.description,
                    "version": result.recipe.version,
                    "status": result.recipe.status.value,
                    "quality_score": result.recipe.quality_score,
                    "success_rate": result.recipe.success_rate,
                    "usage_count": result.recipe.usage_count,
                    "tags": result.recipe.tags,
                    "context_dependencies": [
                        {
                            "name": dep.name,
                            "type": dep.type,
                            "version_constraint": dep.version_constraint
                        }
                        for dep in result.recipe.context_dependencies
                    ],
                    "relevance_score": result.relevance_score,
                    "match_reasons": result.match_reasons
                })
            
            return {
                "success": True,
                "query": query,
                "total_results": len(formatted_results),
                "results": formatted_results
            }
            
        except Exception as e:
            logger.error(f"Error finding recipes: {e}")
            return {
                "success": False,
                "error": f"Error finding recipes: {str(e)}"
            }
    
    async def get_recipe(self, recipe_id: str) -> Dict[str, Any]:
        """Get a specific recipe by ID.
        
        Args:
            recipe_id: The recipe ID to retrieve
            
        Returns:
            Recipe data or error
        """
        try:
            recipe = await self.storage.get_recipe(recipe_id)
            
            if recipe:
                return {
                    "success": True,
                    "recipe": {
                        "recipe_id": recipe.recipe_id,
                        "name": recipe.name,
                        "description": recipe.description,
                        "version": recipe.version,
                        "status": recipe.status.value,
                        "parameters": [
                            {
                                "name": param.name,
                                "type": param.type,
                                "description": param.description,
                                "required": param.required,
                                "default_value": param.default_value
                            }
                            for param in recipe.parameters
                        ],
                        "steps": [
                            {
                                "step_id": step.step_id,
                                "order": step.order,
                                "description": step.description,
                                "action_type": step.action_type,
                                "parameters": step.parameters,
                                "expected_output": step.expected_output,
                                "verification_command": step.verification_command
                            }
                            for step in recipe.steps
                        ],
                        "verification_commands": recipe.verification_commands,
                        "context_dependencies": [
                            {
                                "type": dep.type,
                                "name": dep.name,
                                "version_constraint": dep.version_constraint,
                                "description": dep.description
                            }
                            for dep in recipe.context_dependencies
                        ],
                        "tags": recipe.tags,
                        "quality_score": recipe.quality_score,
                        "success_rate": recipe.success_rate,
                        "usage_count": recipe.usage_count,
                        "created_by": recipe.created_by,
                        "created_at": recipe.created_at.isoformat(),
                        "updated_at": recipe.updated_at.isoformat()
                    }
                }
            else:
                return {
                    "success": False,
                    "error": f"Recipe not found: {recipe_id}"
                }
                
        except Exception as e:
            logger.error(f"Error getting recipe {recipe_id}: {e}")
            return {
                "success": False,
                "error": f"Error getting recipe: {str(e)}"
            }
    
    async def validate_recipe(self, recipe_id: str) -> Dict[str, Any]:
        """Validate a recipe using the Recipe Curator Agent.
        
        Args:
            recipe_id: The recipe ID to validate
            
        Returns:
            Validation result
        """
        try:
            recipe = await self.storage.get_recipe(recipe_id)
            
            if not recipe:
                return {
                    "success": False,
                    "error": f"Recipe not found: {recipe_id}"
                }
            
            # Validate recipe
            result = await self.curator.validate_recipe(recipe)
            
            return {
                "success": True,
                "recipe_id": recipe_id,
                "validation_status": result.validation_status,
                "quality_score": result.quality_score,
                "issues": result.issues,
                "recommendations": result.recommendations,
                "validation_timestamp": result.validation_timestamp.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error validating recipe {recipe_id}: {e}")
            return {
                "success": False,
                "error": f"Error validating recipe: {str(e)}"
            }
    
    async def execute_recipe(
        self, 
        recipe_id: str, 
        parameters: Dict[str, Any],
        task_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Execute a recipe with given parameters.
        
        Args:
            recipe_id: The recipe ID to execute
            parameters: Parameter values for the recipe
            task_context: Optional task context
            
        Returns:
            Execution result
        """
        try:
            recipe = await self.storage.get_recipe(recipe_id)
            
            if not recipe:
                return {
                    "success": False,
                    "error": f"Recipe not found: {recipe_id}"
                }
            
            # Validate parameters
            missing_params = []
            for param in recipe.parameters:
                if param.required and param.name not in parameters:
                    missing_params.append(param.name)
            
            if missing_params:
                return {
                    "success": False,
                    "error": f"Missing required parameters: {', '.join(missing_params)}"
                }
            
            # Execute recipe
            from ..workflows.cookbook_workflow import execute_recipe
            
            result = await execute_recipe(recipe, parameters, task_context or {})
            
            return {
                "success": True,
                "execution_id": result.execution_id,
                "recipe_id": recipe_id,
                "execution_success": result.success,
                "execution_time": result.execution_time,
                "output": result.output,
                "errors": result.errors,
                "parameter_values": result.parameter_values,
                "executed_at": result.executed_at.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error executing recipe {recipe_id}: {e}")
            return {
                "success": False,
                "error": f"Error executing recipe: {str(e)}"
            }
    
    async def list_recipes(
        self, 
        status: Optional[str] = None, 
        limit: int = 100
    ) -> Dict[str, Any]:
        """List recipes with optional filtering.
        
        Args:
            status: Filter by status (draft, active, deprecated, archived)
            limit: Maximum number of results
            
        Returns:
            List of recipes
        """
        try:
            # Parse status
            recipe_status = None
            if status:
                try:
                    recipe_status = RecipeStatus(status)
                except ValueError:
                    return {
                        "success": False,
                        "error": f"Invalid status: {status}. Valid values: draft, active, deprecated, archived"
                    }
            
            # List recipes
            recipes = await self.storage.list_recipes(recipe_status, limit)
            
            # Format results
            formatted_recipes = []
            for recipe in recipes:
                formatted_recipes.append({
                    "recipe_id": recipe.recipe_id,
                    "name": recipe.name,
                    "description": recipe.description,
                    "version": recipe.version,
                    "status": recipe.status.value,
                    "quality_score": recipe.quality_score,
                    "success_rate": recipe.success_rate,
                    "usage_count": recipe.usage_count,
                    "tags": recipe.tags,
                    "created_by": recipe.created_by,
                    "created_at": recipe.created_at.isoformat(),
                    "updated_at": recipe.updated_at.isoformat()
                })
            
            return {
                "success": True,
                "total_recipes": len(formatted_recipes),
                "recipes": formatted_recipes
            }
            
        except Exception as e:
            logger.error(f"Error listing recipes: {e}")
            return {
                "success": False,
                "error": f"Error listing recipes: {str(e)}"
            }
    
    async def get_recipe_stats(self, recipe_id: str) -> Dict[str, Any]:
        """Get statistics for a recipe.
        
        Args:
            recipe_id: The recipe ID to get stats for
            
        Returns:
            Recipe statistics
        """
        try:
            stats = await self.storage.get_recipe_stats(recipe_id)
            
            if stats:
                return {
                    "success": True,
                    "recipe_id": recipe_id,
                    "stats": stats
                }
            else:
                return {
                    "success": False,
                    "error": f"No statistics available for recipe: {recipe_id}"
                }
                
        except Exception as e:
            logger.error(f"Error getting recipe stats {recipe_id}: {e}")
            return {
                "success": False,
                "error": f"Error getting recipe stats: {str(e)}"
            }


# MCP Server implementation
async def create_cookbook_mcp_server() -> Server:
    """Create the Cookbook MCP server"""
    
    # Initialize tools
    tools = CookbookTools()
    
    # Create server
    server = Server("cookbook-mcp-server")
    
    @server.list_tools()
    async def handle_list_tools() -> ListToolsResult:
        """List available tools"""
        return ListToolsResult(
            tools=[
                Tool(
                    name="save_recipe",
                    description="Save a recipe to the Cookbook system",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "recipe_data": {
                                "type": "object",
                                "description": "Recipe data in JSON format"
                            }
                        },
                        "required": ["recipe_data"]
                    }
                ),
                Tool(
                    name="find_recipe",
                    description="Find recipes matching search criteria",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Natural language search query"
                            },
                            "tags": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Filter by tags"
                            },
                            "context_dependencies": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Filter by context dependencies"
                            },
                            "min_quality_score": {
                                "type": "number",
                                "minimum": 0.0,
                                "maximum": 1.0,
                                "description": "Minimum quality score"
                            },
                            "min_success_rate": {
                                "type": "number",
                                "minimum": 0.0,
                                "maximum": 1.0,
                                "description": "Minimum success rate"
                            },
                            "status": {
                                "type": "string",
                                "enum": ["draft", "active", "deprecated", "archived"],
                                "description": "Filter by status"
                            },
                            "limit": {
                                "type": "integer",
                                "minimum": 1,
                                "maximum": 100,
                                "default": 10,
                                "description": "Maximum number of results"
                            }
                        },
                        "required": ["query"]
                    }
                ),
                Tool(
                    name="get_recipe",
                    description="Get a specific recipe by ID",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "recipe_id": {
                                "type": "string",
                                "description": "The recipe ID to retrieve"
                            }
                        },
                        "required": ["recipe_id"]
                    }
                ),
                Tool(
                    name="validate_recipe",
                    description="Validate a recipe using the Recipe Curator Agent",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "recipe_id": {
                                "type": "string",
                                "description": "The recipe ID to validate"
                            }
                        },
                        "required": ["recipe_id"]
                    }
                ),
                Tool(
                    name="execute_recipe",
                    description="Execute a recipe with given parameters",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "recipe_id": {
                                "type": "string",
                                "description": "The recipe ID to execute"
                            },
                            "parameters": {
                                "type": "object",
                                "description": "Parameter values for the recipe"
                            },
                            "task_context": {
                                "type": "object",
                                "description": "Optional task context"
                            }
                        },
                        "required": ["recipe_id", "parameters"]
                    }
                ),
                Tool(
                    name="list_recipes",
                    description="List recipes with optional filtering",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "status": {
                                "type": "string",
                                "enum": ["draft", "active", "deprecated", "archived"],
                                "description": "Filter by status"
                            },
                            "limit": {
                                "type": "integer",
                                "minimum": 1,
                                "maximum": 1000,
                                "default": 100,
                                "description": "Maximum number of results"
                            }
                        }
                    }
                ),
                Tool(
                    name="get_recipe_stats",
                    description="Get statistics for a recipe",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "recipe_id": {
                                "type": "string",
                                "description": "The recipe ID to get stats for"
                            }
                        },
                        "required": ["recipe_id"]
                    }
                )
            ]
        )
    
    @server.call_tool()
    async def handle_call_tool(name: str, arguments: Dict[str, Any]) -> CallToolResult:
        """Handle tool calls"""
        try:
            if name == "save_recipe":
                result = await tools.save_recipe(arguments["recipe_data"])
            elif name == "find_recipe":
                result = await tools.find_recipe(
                    query=arguments["query"],
                    tags=arguments.get("tags"),
                    context_dependencies=arguments.get("context_dependencies"),
                    min_quality_score=arguments.get("min_quality_score"),
                    min_success_rate=arguments.get("min_success_rate"),
                    status=arguments.get("status"),
                    limit=arguments.get("limit", 10)
                )
            elif name == "get_recipe":
                result = await tools.get_recipe(arguments["recipe_id"])
            elif name == "validate_recipe":
                result = await tools.validate_recipe(arguments["recipe_id"])
            elif name == "execute_recipe":
                result = await tools.execute_recipe(
                    recipe_id=arguments["recipe_id"],
                    parameters=arguments["parameters"],
                    task_context=arguments.get("task_context")
                )
            elif name == "list_recipes":
                result = await tools.list_recipes(
                    status=arguments.get("status"),
                    limit=arguments.get("limit", 100)
                )
            elif name == "get_recipe_stats":
                result = await tools.get_recipe_stats(arguments["recipe_id"])
            else:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Unknown tool: {name}")]
                )
            
            # Return result as JSON
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps(result, indent=2))]
            )
            
        except Exception as e:
            logger.error(f"Error in tool call {name}: {e}")
            return CallToolResult(
                content=[TextContent(type="text", text=f"Error: {str(e)}")]
            )
    
    return server


async def main():
    """Main function to run the Cookbook MCP server"""
    server = await create_cookbook_mcp_server()
    
    # Run server
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="cookbook-mcp-server",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=None,
                    experimental_capabilities=None
                )
            )
        )


if __name__ == "__main__":
    asyncio.run(main()) 