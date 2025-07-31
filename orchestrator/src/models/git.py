from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class BranchType(str, Enum):
    FEATURE = "feature"
    BUGFIX = "bugfix"
    HOTFIX = "hotfix"
    INTEGRATION = "integration"
    MAIN = "main"
    DEVELOPMENT = "development"


class PRStatus(str, Enum):
    DRAFT = "draft"
    OPEN = "open"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    MERGED = "merged"
    CLOSED = "closed"
    CONFLICT = "conflict"


class MergeConflictType(str, Enum):
    SIMPLE = "simple"  # Additive changes in different lines/sections
    COMPLEX = "complex"  # Semantic conflicts requiring human intervention
    UNRESOLVABLE = "unresolvable"  # Cannot be resolved automatically


class CodeReviewSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class GitCommit(BaseModel):
    """Represents a Git commit"""
    sha: str
    message: str
    author: str
    timestamp: datetime
    files_changed: List[str] = Field(default_factory=list)
    additions: int = 0
    deletions: int = 0


class GitBranch(BaseModel):
    """Represents a Git branch"""
    name: str
    branch_type: BranchType
    base_branch: str
    latest_commit: Optional[GitCommit] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    task_id: Optional[str] = None
    agent_id: Optional[str] = None


class PullRequest(BaseModel):
    """Represents a GitHub Pull Request"""
    number: int
    title: str
    description: str
    status: PRStatus = PRStatus.DRAFT
    source_branch: str
    target_branch: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    merged_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    
    # Task and agent information
    task_id: str
    agent_id: str
    
    # Review information
    review_status: Dict[str, str] = Field(default_factory=dict)  # reviewer -> status
    review_comments: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Quality checks
    code_review_passed: bool = False
    security_scan_passed: bool = False
    tests_passed: bool = False
    conflicts_detected: bool = False
    
    # Automated checks results
    linting_results: Optional[Dict[str, Any]] = None
    test_results: Optional[Dict[str, Any]] = None
    security_results: Optional[Dict[str, Any]] = None


class MergeConflict(BaseModel):
    """Represents a merge conflict"""
    conflict_type: MergeConflictType
    files_affected: List[str] = Field(default_factory=list)
    conflict_details: Dict[str, Any] = Field(default_factory=dict)
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    resolution_method: Optional[str] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)


class CodeReviewFinding(BaseModel):
    """Represents a finding from code review"""
    severity: CodeReviewSeverity
    category: str  # e.g., "security", "performance", "style", "bug"
    message: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    suggestion: Optional[str] = None
    confidence_score: float = Field(ge=0.0, le=1.0)


class IntegrationState(BaseModel):
    """Represents the state of code integration"""
    integration_branch: str = "integration"
    main_branch: str = "main"
    active_pull_requests: List[PullRequest] = Field(default_factory=list)
    pending_merges: List[PullRequest] = Field(default_factory=list)
    recent_merges: List[PullRequest] = Field(default_factory=list)
    conflicts: List[MergeConflict] = Field(default_factory=list)
    last_integration_check: Optional[datetime] = None
    integration_status: str = "healthy"  # healthy, warning, error


class GitWorkflowConfig(BaseModel):
    """Configuration for Git workflow"""
    # Branch naming conventions
    feature_branch_prefix: str = "feature"
    bugfix_branch_prefix: str = "bugfix"
    hotfix_branch_prefix: str = "hotfix"
    
    # Integration settings
    integration_branch: str = "integration"
    main_branch: str = "main"
    require_pr_review: bool = True
    auto_merge_on_approval: bool = True
    
    # Quality gates
    require_tests_passing: bool = True
    require_code_review: bool = True
    require_security_scan: bool = True
    require_linting_passing: bool = True
    
    # Conflict resolution
    auto_resolve_simple_conflicts: bool = True
    confidence_threshold_for_auto_resolution: float = 0.8
    max_auto_resolution_attempts: int = 3
    
    # HITL settings
    hitl_escalation_threshold: float = 0.7
    hitl_timeout_minutes: int = 15
    
    # Performance settings
    max_concurrent_integrations: int = 5
    integration_timeout_minutes: int = 30 