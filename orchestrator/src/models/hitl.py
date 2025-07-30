"""
Human-in-the-Loop (HITL) System Models for Phase 6.1.

This module defines the data models for the comprehensive HITL system
that enables human interaction with autonomous agents.
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field
from dataclasses import dataclass, field


class HITLRequestType(str, Enum):
    """Types of HITL requests"""
    APPROVAL = "approval"
    DECISION = "decision"
    CLARIFICATION = "clarification"
    REVIEW = "review"
    CONFIGURATION = "configuration"
    EMERGENCY = "emergency"


class HITLRequestStatus(str, Enum):
    """Status of HITL requests"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    ESCALATED = "escalated"


class HITLRequestSeverity(str, Enum):
    """Severity levels for HITL requests"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class HITLRequestUrgency(str, Enum):
    """Urgency levels for HITL requests"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class HITLResponseType(str, Enum):
    """Types of HITL responses"""
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFIED = "modified"
    DEFERRED = "deferred"
    ESCALATED = "escalated"


class HITLRequest(BaseModel):
    """HITL request model"""
    id: str = Field(description="Unique request identifier")
    type: HITLRequestType = Field(description="Type of request")
    status: HITLRequestStatus = Field(default=HITLRequestStatus.PENDING, description="Current request status")
    severity: HITLRequestSeverity = Field(description="Request severity level")
    urgency: HITLRequestUrgency = Field(description="Request urgency level")
    
    # Request content
    title: str = Field(description="Request title")
    description: str = Field(description="Detailed request description")
    context: Dict[str, Any] = Field(default_factory=dict, description="Request context and metadata")
    
    # Agent information
    source_agent_id: str = Field(description="ID of the agent making the request")
    source_task_id: Optional[str] = Field(default=None, description="Associated task ID")
    source_workflow_id: Optional[str] = Field(default=None, description="Associated workflow ID")
    
    # Timing
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Request creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    timeout_at: Optional[datetime] = Field(default=None, description="Request timeout timestamp")
    completed_at: Optional[datetime] = Field(default=None, description="Request completion timestamp")
    
    # Human interaction
    assigned_to: Optional[str] = Field(default=None, description="Human operator assigned to the request")
    priority_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Calculated priority score")
    
    # Default actions
    default_action: Optional[str] = Field(default=None, description="Default action if timeout occurs")
    default_action_confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confidence in default action")
    
    # Additional metadata
    tags: List[str] = Field(default_factory=list, description="Request tags for categorization")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional request metadata")


class HITLResponse(BaseModel):
    """HITL response model"""
    id: str = Field(description="Unique response identifier")
    request_id: str = Field(description="Associated request ID")
    type: HITLResponseType = Field(description="Type of response")
    
    # Response content
    decision: str = Field(description="Human decision or response")
    reasoning: Optional[str] = Field(default=None, description="Reasoning behind the decision")
    modifications: Optional[Dict[str, Any]] = Field(default=None, description="Any modifications to the original request")
    
    # Human information
    responder_id: str = Field(description="ID of the human responder")
    responder_name: Optional[str] = Field(default=None, description="Name of the human responder")
    
    # Timing
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Response creation timestamp")
    response_time: Optional[float] = Field(default=None, description="Time taken to respond in seconds")
    
    # Additional metadata
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence in the response")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional response metadata")


class HITLRequestTemplate(BaseModel):
    """Template for HITL requests"""
    id: str = Field(description="Unique template identifier")
    name: str = Field(description="Template name")
    description: str = Field(description="Template description")
    type: HITLRequestType = Field(description="Request type")
    
    # Template content
    title_template: str = Field(description="Title template with placeholders")
    description_template: str = Field(description="Description template with placeholders")
    context_schema: Dict[str, Any] = Field(default_factory=dict, description="Schema for context data")
    
    # Default settings
    default_severity: HITLRequestSeverity = Field(description="Default severity level")
    default_urgency: HITLRequestUrgency = Field(description="Default urgency level")
    default_timeout: timedelta = Field(description="Default timeout duration")
    default_action: Optional[str] = Field(default=None, description="Default action")
    
    # Validation
    required_context_fields: List[str] = Field(default_factory=list, description="Required context fields")
    tags: List[str] = Field(default_factory=list, description="Default tags")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional template metadata")


class HITLWorkloadMetrics(BaseModel):
    """Workload metrics for human operators"""
    operator_id: str = Field(description="Human operator identifier")
    operator_name: Optional[str] = Field(default=None, description="Human operator name")
    
    # Current workload
    pending_requests: int = Field(description="Number of pending requests")
    in_progress_requests: int = Field(description="Number of in-progress requests")
    completed_today: int = Field(description="Number of requests completed today")
    
    # Performance metrics
    average_response_time: Optional[float] = Field(default=None, description="Average response time in seconds")
    response_time_24h: Optional[float] = Field(default=None, description="Average response time in last 24 hours")
    completion_rate: float = Field(default=0.0, ge=0.0, le=1.0, description="Request completion rate")
    
    # Availability
    is_available: bool = Field(default=True, description="Whether operator is currently available")
    last_activity: Optional[datetime] = Field(default=None, description="Last activity timestamp")
    availability_schedule: Optional[Dict[str, Any]] = Field(default=None, description="Availability schedule")
    
    # Specializations
    specializations: List[str] = Field(default_factory=list, description="Areas of specialization")
    max_concurrent_requests: int = Field(default=5, description="Maximum concurrent requests")
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metrics metadata")


class HITLSystemMetrics(BaseModel):
    """System-wide HITL metrics"""
    total_requests: int = Field(description="Total number of requests")
    active_requests: int = Field(description="Number of active requests")
    pending_requests: int = Field(description="Number of pending requests")
    completed_requests: int = Field(description="Number of completed requests")
    timed_out_requests: int = Field(description="Number of timed out requests")
    
    # Performance metrics
    average_response_time: Optional[float] = Field(default=None, description="Average response time")
    average_queue_time: Optional[float] = Field(default=None, description="Average time in queue")
    throughput_24h: float = Field(default=0.0, description="Requests per hour in last 24 hours")
    
    # Severity distribution
    severity_distribution: Dict[str, int] = Field(default_factory=dict, description="Requests by severity")
    urgency_distribution: Dict[str, int] = Field(default_factory=dict, description="Requests by urgency")
    type_distribution: Dict[str, int] = Field(default_factory=dict, description="Requests by type")
    
    # Human workload
    active_operators: int = Field(description="Number of active operators")
    total_operators: int = Field(description="Total number of operators")
    operator_utilization: float = Field(default=0.0, ge=0.0, le=1.0, description="Average operator utilization")
    
    # Timestamp
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Metrics timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metrics metadata")


class HITLConfiguration(BaseModel):
    """HITL system configuration"""
    enabled: bool = Field(default=True, description="Whether HITL system is enabled")
    
    # Timeout settings
    default_timeout: timedelta = Field(default=timedelta(minutes=15), description="Default request timeout")
    critical_timeout: timedelta = Field(default=timedelta(minutes=5), description="Timeout for critical requests")
    low_priority_timeout: timedelta = Field(default=timedelta(hours=1), description="Timeout for low priority requests")
    
    # Escalation settings
    escalation_enabled: bool = Field(default=True, description="Whether escalation is enabled")
    escalation_delay: timedelta = Field(default=timedelta(minutes=10), description="Delay before escalation")
    max_escalation_levels: int = Field(default=3, description="Maximum escalation levels")
    
    # Load balancing settings
    load_balancing_enabled: bool = Field(default=True, description="Whether load balancing is enabled")
    max_queue_size: int = Field(default=100, description="Maximum queue size")
    operator_overload_threshold: float = Field(default=0.8, ge=0.0, le=1.0, description="Operator overload threshold")
    
    # Notification settings
    notification_channels: List[str] = Field(default_factory=list, description="Notification channels")
    notification_templates: Dict[str, str] = Field(default_factory=dict, description="Notification templates")
    
    # Security settings
    require_authentication: bool = Field(default=True, description="Whether authentication is required")
    audit_logging_enabled: bool = Field(default=True, description="Whether audit logging is enabled")
    
    # Performance settings
    request_cleanup_interval: timedelta = Field(default=timedelta(hours=1), description="Request cleanup interval")
    metrics_collection_interval: timedelta = Field(default=timedelta(minutes=5), description="Metrics collection interval")
    
    # Additional settings
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional configuration metadata")


@dataclass
class HITLRequestContext:
    """Context for HITL request processing"""
    request: HITLRequest
    response: Optional[HITLResponse] = None
    workflow_state: Optional[Dict[str, Any]] = None
    agent_state: Optional[Dict[str, Any]] = None
    system_state: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class HITLRequestSummary(BaseModel):
    """Summary of HITL request processing"""
    request_id: str = Field(description="Request identifier")
    status: HITLRequestStatus = Field(description="Final request status")
    processing_time: Optional[float] = Field(default=None, description="Total processing time in seconds")
    human_interaction_time: Optional[float] = Field(default=None, description="Human interaction time in seconds")
    outcome: str = Field(description="Request outcome description")
    recommendations: List[str] = Field(default_factory=list, description="Recommendations for future requests")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional summary metadata") 