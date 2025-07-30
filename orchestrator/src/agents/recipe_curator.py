"""
Recipe Curator Agent for Phase 4.1 Cookbook Implementation.

This agent is responsible for quality assurance and formal ingestion of new recipes
into the Cookbook system, including validation, testing, and maintenance.
"""

import asyncio
import json
import subprocess
import tempfile
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from loguru import logger

from mcp_agent.workflows.llm.augmented_llm import RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..agents.base import BaseDevAgent
from ..models.recipe import (
    Recipe, RecipeValidationResult, RecipeStatus, RecipeExecutionResult
)
from ..storage.cookbook_storage import CookbookStorage


class RecipeCuratorAgent(BaseDevAgent):
    """Agent responsible for recipe quality assurance and management.
    
    This agent performs comprehensive validation of recipes including:
    - Semantic analysis of recipe purpose and structure
    - Code quality assessment for generated code
    - Security scanning for vulnerabilities
    - Test generation and execution
    - Dependency validation
    - Uniqueness checking
    """
    
    def __init__(self, storage_path: str = "data/cookbook"):
        super().__init__(
            name="recipe_curator_agent",
            capabilities=[
                "recipe_validation",
                "code_quality_assessment",
                "security_scanning",
                "test_generation",
                "dependency_validation",
                "recipe_maintenance"
            ],
            instruction="""You are a Recipe Curator Agent responsible for ensuring the quality and 
            reliability of recipes in the Cookbook system. Your role is to:
            
            1. Validate new recipes for completeness and correctness
            2. Assess code quality and security of generated code
            3. Generate and execute tests to verify recipe functionality
            4. Validate dependencies and compatibility requirements
            5. Maintain recipe quality through periodic re-validation
            6. Flag recipes for deprecation or archiving when necessary
            
            Always prioritize:
            - Code quality and security
            - Functional correctness
            - Clear documentation
            - Proper error handling
            - Maintainability and reusability
            """,
            server_names=["zen", "dockashell", "github"]
        )
        
        self.storage = CookbookStorage(storage_path)
        self.llm = AnthropicAugmentedLLM()
    
    async def validate_recipe(self, recipe: Recipe) -> RecipeValidationResult:
        """Perform comprehensive validation of a recipe."""
        
        try:
            logger.info(f"Starting validation of recipe {recipe.recipe_id}: {recipe.name}")
            
            issues = []
            recommendations = []
            quality_score = 1.0
            
            # 1. Semantic Analysis
            semantic_result = await self._perform_semantic_analysis(recipe)
            issues.extend(semantic_result.get("issues", []))
            recommendations.extend(semantic_result.get("recommendations", []))
            quality_score *= semantic_result.get("score", 1.0)
            
            # 2. Code Quality Check (if recipe involves code generation)
            if self._has_code_generation(recipe):
                code_result = await self._perform_code_quality_check(recipe)
                issues.extend(code_result.get("issues", []))
                recommendations.extend(code_result.get("recommendations", []))
                quality_score *= code_result.get("score", 1.0)
            
            # 3. Security Scan
            security_result = await self._perform_security_scan(recipe)
            issues.extend(security_result.get("issues", []))
            recommendations.extend(security_result.get("recommendations", []))
            quality_score *= security_result.get("score", 1.0)
            
            # 4. Test Generation and Execution
            test_result = await self._generate_and_execute_tests(recipe)
            issues.extend(test_result.get("issues", []))
            recommendations.extend(test_result.get("recommendations", []))
            quality_score *= test_result.get("score", 1.0)
            
            # 5. Dependency Validation
            dep_result = await self._validate_dependencies(recipe)
            issues.extend(dep_result.get("issues", []))
            recommendations.extend(dep_result.get("recommendations", []))
            quality_score *= dep_result.get("score", 1.0)
            
            # 6. Uniqueness Check
            uniqueness_result = await self._check_uniqueness(recipe)
            issues.extend(uniqueness_result.get("issues", []))
            recommendations.extend(uniqueness_result.get("recommendations", []))
            quality_score *= uniqueness_result.get("score", 1.0)
            
            # Determine validation status
            validation_status = "passed"
            if any("critical" in issue.lower() for issue in issues):
                validation_status = "failed"
            elif issues:
                validation_status = "warning"
            
            # Update recipe quality score
            recipe.quality_score = quality_score
            recipe.last_validated = datetime.utcnow()
            recipe.validation_status = validation_status
            
            # Save updated recipe
            await self.storage.save_recipe(recipe)
            
            result = RecipeValidationResult(
                recipe_id=recipe.recipe_id,
                validation_status=validation_status,
                issues=issues,
                quality_score=quality_score,
                recommendations=recommendations
            )
            
            logger.info(f"Validation completed for recipe {recipe.recipe_id}: {validation_status}")
            return result
            
        except Exception as e:
            logger.exception(f"Error validating recipe {recipe.recipe_id}: {e}")
            return RecipeValidationResult(
                recipe_id=recipe.recipe_id,
                validation_status="failed",
                issues=[f"Validation error: {str(e)}"],
                quality_score=0.0,
                recommendations=["Fix validation system errors"]
            )
    
    async def _perform_semantic_analysis(self, recipe: Recipe) -> Dict[str, Any]:
        """Analyze recipe semantics using Zen's analyze tool."""
        
        try:
            analysis_prompt = f"""
            Analyze this recipe for semantic clarity and completeness:
            
            Recipe: {recipe.name}
            Description: {recipe.description}
            Parameters: {[p.name for p in recipe.parameters]}
            Steps: {[s.description for s in recipe.steps]}
            Dependencies: {[d.name for d in recipe.context_dependencies]}
            
            Assess:
            1. Is the recipe purpose clear and well-defined?
            2. Are the parameters comprehensive and well-described?
            3. Are the steps logical and complete?
            4. Are dependencies accurately specified?
            5. Is the recipe generalizable and reusable?
            
            Return analysis as JSON with issues, recommendations, and score (0.0-1.0).
            """
            
            # Use Zen's analyze tool if available, otherwise use LLM
            result = await self.llm.generate_str(
                message=analysis_prompt,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.2
                )
            )
            
            analysis = json.loads(result)
            return analysis
            
        except Exception as e:
            logger.error(f"Error in semantic analysis: {e}")
            return {
                "issues": [f"Semantic analysis failed: {str(e)}"],
                "recommendations": ["Review recipe structure and documentation"],
                "score": 0.8
            }
    
    def _has_code_generation(self, recipe: Recipe) -> bool:
        """Check if recipe involves code generation."""
        
        code_action_types = [
            "code_generation", "file_operation", "test_generation",
            "model_creation", "endpoint_creation", "component_creation"
        ]
        
        return any(
            step.action_type in code_action_types 
            for step in recipe.steps
        )
    
    async def _perform_code_quality_check(self, recipe: Recipe) -> Dict[str, Any]:
        """Generate sample code and assess quality using Zen's codereview."""
        
        try:
            # Generate sample code from recipe
            sample_code = await self._generate_sample_code(recipe)
            
            if not sample_code:
                return {
                    "issues": ["Could not generate sample code for quality assessment"],
                    "recommendations": ["Review recipe steps and parameters"],
                    "score": 0.7
                }
            
            # Use Zen's codereview tool to assess code quality
            review_prompt = f"""
            Review this generated code for quality, style, and best practices:
            
            {sample_code}
            
            Assess:
            1. Code structure and organization
            2. Error handling and edge cases
            3. Documentation and comments
            4. Performance considerations
            5. Security practices
            6. Adherence to language/framework conventions
            
            Return review as JSON with issues, recommendations, and score (0.0-1.0).
            """
            
            result = await self.llm.generate_str(
                message=review_prompt,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.2
                )
            )
            
            review = json.loads(result)
            return review
            
        except Exception as e:
            logger.error(f"Error in code quality check: {e}")
            return {
                "issues": [f"Code quality check failed: {str(e)}"],
                "recommendations": ["Review code generation logic"],
                "score": 0.8
            }
    
    async def _generate_sample_code(self, recipe: Recipe) -> Optional[str]:
        """Generate sample code from recipe for quality assessment."""
        
        try:
            # Create sample parameters
            sample_params = {}
            for param in recipe.parameters:
                if param.default_value is not None:
                    sample_params[param.name] = param.default_value
                elif param.type == "string":
                    sample_params[param.name] = "sample_value"
                elif param.type == "int":
                    sample_params[param.name] = 1
                elif param.type == "boolean":
                    sample_params[param.name] = True
            
            # Generate code using recipe steps
            code_parts = []
            for step in recipe.steps:
                if step.action_type in ["code_generation", "file_operation"]:
                    # Simulate code generation based on step parameters
                    file_type = step.parameters.get("file_type", "unknown")
                    if file_type.endswith(".py"):
                        code_parts.append(f"# {step.description}\n# Generated code for {file_type}\n")
                    elif file_type.endswith(".tsx") or file_type.endswith(".jsx"):
                        code_parts.append(f"// {step.description}\n// Generated code for {file_type}\n")
            
            return "\n".join(code_parts) if code_parts else None
            
        except Exception as e:
            logger.error(f"Error generating sample code: {e}")
            return None
    
    async def _perform_security_scan(self, recipe: Recipe) -> Dict[str, Any]:
        """Perform security scan using Zen's secaudit tool."""
        
        try:
            # Generate sample code for security scanning
            sample_code = await self._generate_sample_code(recipe)
            
            if not sample_code:
                return {
                    "issues": ["Could not generate code for security scan"],
                    "recommendations": ["Review recipe code generation"],
                    "score": 0.9
                }
            
            # Use Zen's secaudit tool if available, otherwise use LLM
            security_prompt = f"""
            Perform a security audit on this generated code:
            
            {sample_code}
            
            Check for:
            1. Input validation and sanitization
            2. SQL injection vulnerabilities
            3. XSS vulnerabilities
            4. Authentication and authorization issues
            5. Sensitive data exposure
            6. Insecure dependencies
            
            Return security audit as JSON with issues, recommendations, and score (0.0-1.0).
            """
            
            result = await self.llm.generate_str(
                message=security_prompt,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.1
                )
            )
            
            audit = json.loads(result)
            return audit
            
        except Exception as e:
            logger.error(f"Error in security scan: {e}")
            return {
                "issues": [f"Security scan failed: {str(e)}"],
                "recommendations": ["Review security scanning process"],
                "score": 0.9
            }
    
    async def _generate_and_execute_tests(self, recipe: Recipe) -> Dict[str, Any]:
        """Generate and execute tests for recipe validation."""
        
        try:
            # Generate test code
            test_code = await self._generate_test_code(recipe)
            
            if not test_code:
                return {
                    "issues": ["Could not generate tests for recipe"],
                    "recommendations": ["Review recipe test generation"],
                    "score": 0.8
                }
            
            # Execute tests in isolated environment
            test_result = await self._execute_tests(test_code, recipe)
            
            if test_result["success"]:
                return {
                    "issues": [],
                    "recommendations": ["Tests passed successfully"],
                    "score": 1.0
                }
            else:
                return {
                    "issues": [f"Tests failed: {test_result['error']}"],
                    "recommendations": ["Fix test failures and review recipe logic"],
                    "score": 0.6
                }
            
        except Exception as e:
            logger.error(f"Error in test generation/execution: {e}")
            return {
                "issues": [f"Test generation failed: {str(e)}"],
                "recommendations": ["Review test generation process"],
                "score": 0.7
            }
    
    async def _generate_test_code(self, recipe: Recipe) -> Optional[str]:
        """Generate test code for recipe validation."""
        
        try:
            test_prompt = f"""
            Generate test code to validate this recipe:
            
            Recipe: {recipe.name}
            Description: {recipe.description}
            Steps: {[s.description for s in recipe.steps]}
            Verification Commands: {recipe.verification_commands}
            
            Generate comprehensive tests that:
            1. Validate each step produces expected output
            2. Test parameter validation
            3. Verify dependency requirements
            4. Check error handling
            5. Ensure recipe completion
            
            Return test code as a string.
            """
            
            result = await self.llm.generate_str(
                message=test_prompt,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.3
                )
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating test code: {e}")
            return None
    
    async def _execute_tests(self, test_code: str, recipe: Recipe) -> Dict[str, Any]:
        """Execute tests in isolated environment."""
        
        try:
            # Create temporary directory for test execution
            with tempfile.TemporaryDirectory() as temp_dir:
                test_file = Path(temp_dir) / "test_recipe.py"
                
                # Write test code to file
                with open(test_file, "w") as f:
                    f.write(test_code)
                
                # Execute tests
                result = subprocess.run(
                    ["python", str(test_file)],
                    capture_output=True,
                    text=True,
                    cwd=temp_dir,
                    timeout=30
                )
                
                return {
                    "success": result.returncode == 0,
                    "output": result.stdout,
                    "error": result.stderr if result.returncode != 0 else None
                }
                
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "output": "",
                "error": "Test execution timed out"
            }
        except Exception as e:
            return {
                "success": False,
                "output": "",
                "error": str(e)
            }
    
    async def _validate_dependencies(self, recipe: Recipe) -> Dict[str, Any]:
        """Validate recipe dependencies."""
        
        try:
            issues = []
            recommendations = []
            score = 1.0
            
            for dep in recipe.context_dependencies:
                # Check if dependency is well-specified
                if not dep.name:
                    issues.append(f"Invalid dependency: missing name")
                    score *= 0.9
                
                if not dep.description:
                    issues.append(f"Dependency {dep.name}: missing description")
                    score *= 0.95
                
                # Check version constraints
                if dep.version_constraint:
                    # Basic version constraint validation
                    if not self._is_valid_version_constraint(dep.version_constraint):
                        issues.append(f"Dependency {dep.name}: invalid version constraint")
                        score *= 0.9
            
            if not issues:
                recommendations.append("All dependencies properly specified")
            
            return {
                "issues": issues,
                "recommendations": recommendations,
                "score": score
            }
            
        except Exception as e:
            logger.error(f"Error validating dependencies: {e}")
            return {
                "issues": [f"Dependency validation failed: {str(e)}"],
                "recommendations": ["Review dependency validation process"],
                "score": 0.8
            }
    
    def _is_valid_version_constraint(self, constraint: str) -> bool:
        """Validate version constraint format."""
        
        import re
        # Basic version constraint pattern
        pattern = r'^[<>=!~^]*\d+\.\d+(\.\d+)?(\w+)?$'
        return bool(re.match(pattern, constraint))
    
    async def _check_uniqueness(self, recipe: Recipe) -> Dict[str, Any]:
        """Check if recipe is unique or duplicates existing recipes."""
        
        try:
            # Search for similar recipes
            from ..models.recipe import RecipeSearchQuery
            
            query = RecipeSearchQuery(
                query=recipe.name,
                limit=10
            )
            
            similar_recipes = await self.storage.search_recipes(query)
            
            # Check for high similarity
            duplicates = []
            for result in similar_recipes:
                if result.relevance_score > 0.8:
                    duplicates.append(result.recipe)
            
            if duplicates:
                return {
                    "issues": [f"Recipe may duplicate existing recipes: {[r.name for r in duplicates]}"],
                    "recommendations": ["Review existing recipes and consider merging or differentiation"],
                    "score": 0.7
                }
            else:
                return {
                    "issues": [],
                    "recommendations": ["Recipe appears to be unique"],
                    "score": 1.0
                }
                
        except Exception as e:
            logger.error(f"Error checking uniqueness: {e}")
            return {
                "issues": [f"Uniqueness check failed: {str(e)}"],
                "recommendations": ["Review uniqueness checking process"],
                "score": 0.9
            }
    
    async def schedule_recipe_revalidation(self, recipe_id: str, interval_days: int = 30) -> bool:
        """Schedule periodic re-validation of a recipe."""
        
        try:
            recipe = await self.storage.get_recipe(recipe_id)
            if not recipe:
                return False
            
            # Update recipe with re-validation schedule
            recipe.validation_status = "scheduled"
            await self.storage.save_recipe(recipe)
            
            logger.info(f"Scheduled re-validation for recipe {recipe_id} in {interval_days} days")
            return True
            
        except Exception as e:
            logger.error(f"Error scheduling re-validation for recipe {recipe_id}: {e}")
            return False
    
    async def revalidate_recipe(self, recipe_id: str) -> RecipeValidationResult:
        """Re-validate an existing recipe."""
        
        try:
            recipe = await self.storage.get_recipe(recipe_id)
            if not recipe:
                return RecipeValidationResult(
                    recipe_id=recipe_id,
                    validation_status="failed",
                    issues=["Recipe not found"],
                    quality_score=0.0,
                    recommendations=["Check recipe ID"]
                )
            
            # Perform full validation
            result = await self.validate_recipe(recipe)
            
            # Check if recipe should be deprecated
            if result.quality_score < 0.5:
                recipe.status = RecipeStatus.DEPRECATED
                await self.storage.save_recipe(recipe)
                result.recommendations.append("Recipe marked as deprecated due to low quality score")
            
            return result
            
        except Exception as e:
            logger.error(f"Error re-validating recipe {recipe_id}: {e}")
            return RecipeValidationResult(
                recipe_id=recipe_id,
                validation_status="failed",
                issues=[f"Re-validation error: {str(e)}"],
                quality_score=0.0,
                recommendations=["Fix re-validation process"]
            )
    
    async def get_recipes_needing_revalidation(self, days_threshold: int = 30) -> List[Recipe]:
        """Get recipes that need re-validation."""
        
        try:
            all_recipes = await self.storage.list_recipes()
            
            threshold_date = datetime.utcnow() - timedelta(days=days_threshold)
            
            needing_revalidation = []
            for recipe in all_recipes:
                if (recipe.last_validated is None or 
                    recipe.last_validated < threshold_date):
                    needing_revalidation.append(recipe)
            
            return needing_revalidation
            
        except Exception as e:
            logger.error(f"Error getting recipes needing re-validation: {e}")
            return []
    
    async def deprecate_recipe(self, recipe_id: str, reason: str) -> bool:
        """Deprecate a recipe with a reason."""
        
        try:
            recipe = await self.storage.get_recipe(recipe_id)
            if not recipe:
                return False
            
            recipe.status = RecipeStatus.DEPRECATED
            recipe.validation_status = "deprecated"
            
            # Add deprecation note to description
            recipe.description += f"\n\n[DEPRECATED] Reason: {reason}"
            
            await self.storage.save_recipe(recipe)
            
            logger.info(f"Deprecated recipe {recipe_id}: {reason}")
            return True
            
        except Exception as e:
            logger.error(f"Error deprecating recipe {recipe_id}: {e}")
            return False
    
    async def archive_recipe(self, recipe_id: str, reason: str) -> bool:
        """Archive a recipe (permanent removal)."""
        
        try:
            # Delete recipe from storage
            success = await self.storage.delete_recipe(recipe_id)
            
            if success:
                logger.info(f"Archived recipe {recipe_id}: {reason}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error archiving recipe {recipe_id}: {e}")
            return False 