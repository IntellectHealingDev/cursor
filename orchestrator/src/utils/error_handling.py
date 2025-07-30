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