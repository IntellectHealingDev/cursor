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


class AttemptRecord(BaseModel):
    """Record of a task attempt, including any failures."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    status: TaskStatus
    error_message: Optional[str] = None
    error_details: Optional[Dict] = None
    agent_id: Optional[str] = None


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

    def add_attempt(self, status: TaskStatus, error_message: Optional[str] = None,
                   error_details: Optional[Dict] = None, agent_id: Optional[str] = None) -> None:
        """Add a new attempt record to the task's history."""
        self.attempt_history.append(
            AttemptRecord(
                status=status,
                error_message=error_message,
                error_details=error_details,
                agent_id=agent_id
            )
        )
        self.status = status
        self.updated_at = datetime.utcnow()

    def mark_complete(self, agent_id: Optional[str] = None) -> None:
        """Mark the task as completed."""
        self.add_attempt(TaskStatus.COMPLETED, agent_id=agent_id)

    def mark_failed(self, error_message: str, error_details: Optional[Dict] = None,
                   agent_id: Optional[str] = None) -> None:
        """Mark the task as failed with error information."""
        self.add_attempt(
            TaskStatus.FAILED,
            error_message=error_message,
            error_details=error_details,
            agent_id=agent_id
        ) 