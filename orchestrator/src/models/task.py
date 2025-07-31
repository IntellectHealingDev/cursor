from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


class TaskComplexity(str, Enum):
    TRIVIAL = "trivial"
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"
    VERY_COMPLEX = "very_complex"


class TaskType(str, Enum):
    TEMPLATE_GENERATION = "template_generation"
    CODE_GENERATION = "code_generation"
    PLANNING = "planning"
    TESTING = "testing"
    REVIEW = "review"
    INTEGRATION = "integration"
    DEPLOYMENT = "deployment"
    ANALYSIS = "analysis"
    RESEARCH = "research"


class CostMetrics(BaseModel):
    """Cost tracking for task execution"""
    llm_tokens_used: int = 0
    estimated_cost_usd: float = 0.0
    execution_time_seconds: float = 0.0
    resource_usage: Dict[str, float] = Field(default_factory=dict)
    model_used: Optional[str] = None


class AttemptRecord(BaseModel):
    """Record of a task attempt, including any failures."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    status: TaskStatus
    error_message: Optional[str] = None
    error_details: Optional[Dict] = None
    agent_id: Optional[str] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    cost_metrics: Optional[CostMetrics] = None


class Task(BaseModel):
    """Core Task model representing a unit of work in the system."""
    id: str
    description: str
    expected_outputs: List[str] = Field(description="List of tangible artifacts or results the task should produce")
    success_criteria: List[str] = Field(description="Detailed, verifiable conditions for task completion")
    context: Dict = Field(
        default_factory=dict,
        description="Environmental or historical information (e.g., parent_task_id, github_repo_url)"
    )
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    attempt_history: List[AttemptRecord] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    parent_task_id: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    
    # Phase 7.1 additions
    complexity: TaskComplexity = Field(default=TaskComplexity.MODERATE)
    task_type: TaskType = Field(default=TaskType.CODE_GENERATION)
    estimated_completion_time_minutes: Optional[int] = None
    priority: int = Field(default=5, ge=1, le=10, description="Priority from 1 (highest) to 10 (lowest)")
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    total_cost_metrics: CostMetrics = Field(default_factory=CostMetrics)
    requires_orchestration: bool = Field(default=True, description="Whether task requires full orchestration")
    recommended_model: Optional[str] = None
    budget_limit_usd: Optional[float] = None

    def add_attempt(self, status: TaskStatus, error_message: Optional[str] = None,
                   error_details: Optional[Dict] = None, agent_id: Optional[str] = None,
                   confidence_score: Optional[float] = None, cost_metrics: Optional[CostMetrics] = None) -> None:
        """Add a new attempt record to the task's history."""
        attempt = AttemptRecord(
            status=status,
            error_message=error_message,
            error_details=error_details,
            agent_id=agent_id,
            confidence_score=confidence_score,
            cost_metrics=cost_metrics
        )
        self.attempt_history.append(attempt)
        self.status = status
        self.updated_at = datetime.utcnow()
        
        # Update total cost metrics
        if cost_metrics:
            self.total_cost_metrics.llm_tokens_used += cost_metrics.llm_tokens_used
            self.total_cost_metrics.estimated_cost_usd += cost_metrics.estimated_cost_usd
            self.total_cost_metrics.execution_time_seconds += cost_metrics.execution_time_seconds
            for resource, usage in cost_metrics.resource_usage.items():
                self.total_cost_metrics.resource_usage[resource] = (
                    self.total_cost_metrics.resource_usage.get(resource, 0) + usage
                )

    def mark_complete(self, agent_id: Optional[str] = None, confidence_score: Optional[float] = None,
                     cost_metrics: Optional[CostMetrics] = None) -> None:
        """Mark the task as completed."""
        self.add_attempt(TaskStatus.COMPLETED, agent_id=agent_id, confidence_score=confidence_score,
                        cost_metrics=cost_metrics)

    def mark_failed(self, error_message: str, error_details: Optional[Dict] = None,
                   agent_id: Optional[str] = None, confidence_score: Optional[float] = None,
                   cost_metrics: Optional[CostMetrics] = None) -> None:
        """Mark the task as failed with error information."""
        self.add_attempt(
            TaskStatus.FAILED,
            error_message=error_message,
            error_details=error_details,
            agent_id=agent_id,
            confidence_score=confidence_score,
            cost_metrics=cost_metrics
        )
    
    def is_within_budget(self) -> bool:
        """Check if task is within budget limits."""
        if self.budget_limit_usd is None:
            return True
        return self.total_cost_metrics.estimated_cost_usd <= self.budget_limit_usd
    
    def get_total_cost_usd(self) -> float:
        """Get total cost of all attempts."""
        return self.total_cost_metrics.estimated_cost_usd 