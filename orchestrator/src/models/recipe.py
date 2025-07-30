"""
Data models for the Cookbook system - Phase 4.1 implementation.

This module defines the structured data models for recipes, which are proven workflows
that can be reused across different parts of the application and in future projects.
"""

from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from enum import Enum
from pydantic import BaseModel, Field, validator
import uuid


class RecipeStatus(str, Enum):
    """Status of a recipe in the cookbook"""
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class RecipeParameter(BaseModel):
    """A parameter that can be customized when using a recipe"""
    name: str = Field(..., description="Parameter name")
    type: str = Field(..., description="Parameter type (string, int, bool, etc.)")
    description: str = Field(..., description="Human-readable description")
    required: bool = Field(default=True, description="Whether this parameter is required")
    default_value: Optional[Any] = Field(default=None, description="Default value if not required")
    validation_rules: Optional[Dict[str, Any]] = Field(default=None, description="Validation rules")


class RecipeStep(BaseModel):
    """A single step in a recipe workflow"""
    step_id: str = Field(..., description="Unique identifier for this step")
    order: int = Field(..., description="Order of execution")
    description: str = Field(..., description="Human-readable description of the step")
    action_type: str = Field(..., description="Type of action (code_generation, file_operation, etc.)")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Step-specific parameters")
    expected_output: str = Field(..., description="Expected output or result")
    verification_command: Optional[str] = Field(default=None, description="Command to verify step completion")
    dependencies: List[str] = Field(default_factory=list, description="Dependencies on other steps")


class ContextDependency(BaseModel):
    """A dependency that must be satisfied for the recipe to work"""
    type: str = Field(..., description="Type of dependency (framework, library, version, etc.)")
    name: str = Field(..., description="Name of the dependency")
    version_constraint: Optional[str] = Field(default=None, description="Version constraint (e.g., '>=1.0.0')")
    description: str = Field(..., description="Description of why this dependency is needed")


class Recipe(BaseModel):
    """A recipe representing a proven workflow that can be reused"""
    recipe_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique recipe identifier")
    name: str = Field(..., description="Human-readable name")
    description: str = Field(..., description="Detailed description of what the recipe does")
    version: str = Field(default="1.0.0", description="Recipe version")
    status: RecipeStatus = Field(default=RecipeStatus.DRAFT, description="Current status")
    
    # Core recipe data
    parameters: List[RecipeParameter] = Field(default_factory=list, description="Recipe parameters")
    steps: List[RecipeStep] = Field(..., description="Ordered list of steps to execute")
    verification_commands: List[str] = Field(default_factory=list, description="Commands to verify recipe success")
    
    # Context and dependencies
    context_dependencies: List[ContextDependency] = Field(default_factory=list, description="Required dependencies")
    tags: List[str] = Field(default_factory=list, description="Tags for categorization and search")
    
    # Metadata
    created_by: str = Field(..., description="Agent or user that created the recipe")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    usage_count: int = Field(default=0, description="Number of times this recipe has been used")
    success_rate: float = Field(default=1.0, ge=0.0, le=1.0, description="Success rate of recipe execution")
    
    # Quality metrics
    quality_score: float = Field(default=1.0, ge=0.0, le=1.0, description="Overall quality score")
    last_validated: Optional[datetime] = Field(default=None, description="Last validation timestamp")
    validation_status: str = Field(default="pending", description="Current validation status")
    
    # Source information
    source_task_id: Optional[str] = Field(default=None, description="ID of the task that generated this recipe")
    source_agent_id: Optional[str] = Field(default=None, description="ID of the agent that created this recipe")
    
    @validator('steps')
    def validate_steps_order(cls, v):
        """Ensure steps are properly ordered"""
        step_orders = [step.order for step in v]
        if len(step_orders) != len(set(step_orders)):
            raise ValueError("Step orders must be unique")
        if step_orders != sorted(step_orders):
            raise ValueError("Steps must be ordered sequentially")
        return v
    
    @validator('steps')
    def validate_step_ids(cls, v):
        """Ensure step IDs are unique"""
        step_ids = [step.step_id for step in v]
        if len(step_ids) != len(set(step_ids)):
            raise ValueError("Step IDs must be unique")
        return v
    
    def update_usage_stats(self, success: bool):
        """Update usage statistics"""
        self.usage_count += 1
        if self.usage_count > 1:
            # Update success rate
            current_successes = int(self.success_rate * (self.usage_count - 1))
            if success:
                current_successes += 1
            self.success_rate = current_successes / self.usage_count
        else:
            self.success_rate = 1.0 if success else 0.0
        self.updated_at = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert recipe to dictionary for storage"""
        return self.dict()
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Recipe':
        """Create recipe from dictionary"""
        return cls(**data)


class RecipeSearchQuery(BaseModel):
    """Query parameters for searching recipes"""
    query: str = Field(..., description="Natural language search query")
    tags: Optional[List[str]] = Field(default=None, description="Filter by tags")
    context_dependencies: Optional[List[str]] = Field(default=None, description="Filter by context dependencies")
    min_quality_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Minimum quality score")
    min_success_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Minimum success rate")
    status: Optional[RecipeStatus] = Field(default=None, description="Filter by status")
    limit: int = Field(default=10, ge=1, le=100, description="Maximum number of results")


class RecipeSearchResult(BaseModel):
    """Result of a recipe search"""
    recipe: Recipe = Field(..., description="The recipe")
    relevance_score: float = Field(..., ge=0.0, le=1.0, description="Relevance score for the query")
    match_reasons: List[str] = Field(default_factory=list, description="Reasons why this recipe matched")


class RecipeValidationResult(BaseModel):
    """Result of recipe validation"""
    recipe_id: str = Field(..., description="Recipe ID")
    validation_status: str = Field(..., description="Validation status (passed, failed, warning)")
    issues: List[str] = Field(default_factory=list, description="Validation issues found")
    quality_score: float = Field(..., ge=0.0, le=1.0, description="Updated quality score")
    recommendations: List[str] = Field(default_factory=list, description="Recommendations for improvement")
    validation_timestamp: datetime = Field(default_factory=datetime.utcnow, description="When validation was performed")


class RecipeExecutionResult(BaseModel):
    """Result of recipe execution"""
    recipe_id: str = Field(..., description="Recipe ID")
    execution_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique execution ID")
    success: bool = Field(..., description="Whether execution was successful")
    output: Dict[str, Any] = Field(default_factory=dict, description="Execution output")
    errors: List[str] = Field(default_factory=list, description="Errors encountered")
    execution_time: float = Field(..., description="Execution time in seconds")
    parameter_values: Dict[str, Any] = Field(default_factory=dict, description="Parameter values used")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="When execution started") 