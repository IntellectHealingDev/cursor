"""
Standardized error handling and reporting utilities.
"""
from enum import Enum
from typing import Any, Dict, Optional
from datetime import datetime
from pydantic import BaseModel, Field

class ErrorCode(str, Enum):
    """Standardized error codes for the system"""
    API_ERROR = "API_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    TOOL_EXECUTION_FAILED = "TOOL_EXECUTION_FAILED"
    LOGIC_ERROR = "LOGIC_ERROR"
    SECURITY_ERROR = "SECURITY_ERROR"
    RESOURCE_ERROR = "RESOURCE_ERROR"
    TIMEOUT_ERROR = "TIMEOUT_ERROR"
    UNKNOWN_ERROR = "UNKNOWN_ERROR"

class ErrorSeverity(str, Enum):
    """Error severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class Error(BaseModel):
    """Standardized error object for reporting and tracking"""
    error_code: ErrorCode
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    severity: ErrorSeverity
    source_agent_id: str
    task_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    stack_trace: Optional[str] = None
    recovery_attempted: bool = False
    recovery_successful: Optional[bool] = None

class ErrorHandler:
    """Central error handling and reporting utility"""
    
    def __init__(self):
        self.errors: Dict[str, list[Error]] = {}
        
    def record_error(self, error: Error) -> None:
        """Record an error in the central log"""
        if error.task_id not in self.errors:
            self.errors[error.task_id] = []
        self.errors[error.task_id].append(error)
        
    def get_task_errors(self, task_id: str) -> list[Error]:
        """Get all errors for a specific task"""
        return self.errors.get(task_id, [])
        
    def get_agent_errors(self, agent_id: str) -> list[Error]:
        """Get all errors from a specific agent"""
        agent_errors = []
        for errors in self.errors.values():
            agent_errors.extend([e for e in errors if e.source_agent_id == agent_id])
        return agent_errors
        
    def get_errors_by_severity(self, severity: ErrorSeverity) -> list[Error]:
        """Get all errors of a specific severity"""
        severity_errors = []
        for errors in self.errors.values():
            severity_errors.extend([e for e in errors if e.severity == severity])
        return severity_errors

# Global error handler instance
error_handler = ErrorHandler()

def create_error(
    error_code: ErrorCode,
    message: str,
    severity: ErrorSeverity,
    source_agent_id: str,
    task_id: str,
    **kwargs
) -> Error:
    """Create and record a new error"""
    error = Error(
        error_code=error_code,
        message=message,
        severity=severity,
        source_agent_id=source_agent_id,
        task_id=task_id,
        **kwargs
    )
    error_handler.record_error(error)
    return error

def should_retry(error: Error) -> bool:
    """Determine if an error should trigger a retry attempt"""
    # Don't retry if recovery was already attempted and failed
    if error.recovery_attempted and not error.recovery_successful:
        return False
        
    # Always retry transient errors
    if error.error_code in [
        ErrorCode.API_ERROR,
        ErrorCode.TIMEOUT_ERROR,
        ErrorCode.RESOURCE_ERROR
    ]:
        return True
        
    # Never retry security errors
    if error.error_code == ErrorCode.SECURITY_ERROR:
        return False
        
    # For other errors, retry only if severity is not critical
    return error.severity != ErrorSeverity.CRITICAL

def get_retry_delay(error: Error, attempt: int) -> float:
    """Calculate retry delay with exponential backoff and jitter"""
    base_delay = 1.0  # Base delay in seconds
    
    # Exponential backoff: 2^attempt
    exponential_delay = base_delay * (2 ** attempt)
    
    # Add jitter (±25% random variation)
    import random
    jitter = exponential_delay * 0.25 * random.uniform(-1, 1)
    
    # Cap maximum delay at 60 seconds
    max_delay = 60.0
    delay = min(exponential_delay + jitter, max_delay)
    
    return max(delay, 0.1)  # Minimum 0.1 seconds

def is_transient_error(error: Error) -> bool:
    """Determine if an error is transient and likely to resolve itself"""
    transient_codes = [
        ErrorCode.API_ERROR,
        ErrorCode.TIMEOUT_ERROR,
        ErrorCode.RESOURCE_ERROR
    ]
    
    transient_messages = [
        "timeout",
        "connection",
        "network",
        "temporary",
        "rate limit",
        "quota exceeded",
        "service unavailable"
    ]
    
    # Check error code
    if error.error_code in transient_codes:
        return True
    
    # Check error message for transient indicators
    error_message = error.message.lower()
    return any(indicator in error_message for indicator in transient_messages)

def should_escalate_to_human(error: Error, attempt_count: int = 0) -> bool:
    """Determine if an error should be escalated to human intervention"""
    # Always escalate critical errors
    if error.severity == ErrorSeverity.CRITICAL:
        return True
    
    # Escalate security errors
    if error.error_code == ErrorCode.SECURITY_ERROR:
        return True
    
    # Escalate after too many attempts
    if attempt_count >= 5:
        return True
    
    # Escalate high severity errors after multiple attempts
    if error.severity == ErrorSeverity.HIGH and attempt_count >= 3:
        return True
    
    # Escalate non-transient errors after a few attempts
    if not is_transient_error(error) and attempt_count >= 2:
        return True
    
    return False