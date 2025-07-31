"""
Security models and data structures for Orchestrator AI.

This module defines all security-related models including:
- Credential management
- Authentication and authorization
- Security policies and permissions
- Audit logging
- Security incidents and violations
"""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Set, Any
from pydantic import BaseModel, Field, SecretStr
import hashlib
import secrets


class SecurityLevel(str, Enum):
    """Security levels for different operations"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PermissionType(str, Enum):
    """Types of permissions that can be granted"""
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    ADMIN = "admin"
    NETWORK = "network"
    FILE_SYSTEM = "file_system"
    API_ACCESS = "api_access"
    DOCKER = "docker"
    GITHUB = "github"
    ZEN_TOOLS = "zen_tools"


class ResourceType(str, Enum):
    """Types of resources that can be protected"""
    FILE = "file"
    DIRECTORY = "directory"
    API_ENDPOINT = "api_endpoint"
    DATABASE = "database"
    DOCKER_CONTAINER = "docker_container"
    GITHUB_REPO = "github_repo"
    MCP_SERVER = "mcp_server"
    ENVIRONMENT_VARIABLE = "environment_variable"
    SECRET = "secret"


class AuthenticationMethod(str, Enum):
    """Supported authentication methods"""
    API_KEY = "api_key"
    JWT_TOKEN = "jwt_token"
    MTLS_CERTIFICATE = "mtls_certificate"
    OAUTH2 = "oauth2"
    SSH_KEY = "ssh_key"
    DOCKER_REGISTRY = "docker_registry"


class CredentialType(str, Enum):
    """Types of credentials that can be stored"""
    LLM_API_KEY = "llm_api_key"
    GITHUB_TOKEN = "github_token"
    DOCKER_REGISTRY_CREDENTIALS = "docker_registry_credentials"
    DATABASE_PASSWORD = "database_password"
    SSH_PRIVATE_KEY = "ssh_private_key"
    SSL_CERTIFICATE = "ssl_certificate"
    OAUTH2_CLIENT_SECRET = "oauth2_client_secret"


class SecurityViolationType(str, Enum):
    """Types of security violations"""
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    PERMISSION_VIOLATION = "permission_violation"
    CREDENTIAL_EXPOSURE = "credential_exposure"
    MALICIOUS_CODE = "malicious_code"
    DATA_LEAKAGE = "data_leakage"
    NETWORK_VIOLATION = "network_violation"
    CONTAINER_ESCAPE = "container_escape"
    API_ABUSE = "api_abuse"
    RATE_LIMIT_VIOLATION = "rate_limit_violation"
    SANDBOX_VIOLATION = "sandbox_violation"
    IP_VIOLATION = "ip_violation"
    CREDENTIAL_EXPIRATION = "credential_expiration"
    PERMISSION_EXPIRATION = "permission_expiration"


class AlertSeverity(str, Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    """Alert status"""
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class RateLimitType(str, Enum):
    """Types of rate limiting"""
    REQUESTS_PER_MINUTE = "requests_per_minute"
    REQUESTS_PER_HOUR = "requests_per_hour"
    REQUESTS_PER_DAY = "requests_per_day"
    CONCURRENT_REQUESTS = "concurrent_requests"
    TOKENS_PER_MINUTE = "tokens_per_minute"
    TOKENS_PER_HOUR = "tokens_per_hour"


class IPAccessControl(BaseModel):
    """IP-based access control configuration"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    allowed_ips: List[str] = Field(default_factory=list)  # IP addresses or CIDR ranges
    blocked_ips: List[str] = Field(default_factory=list)  # IP addresses or CIDR ranges
    allowed_countries: List[str] = Field(default_factory=list)  # ISO country codes
    blocked_countries: List[str] = Field(default_factory=list)  # ISO country codes
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)  # Additional metadata for dynamic operations


class RateLimitConfig(BaseModel):
    """Rate limiting configuration"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    rate_limit_type: RateLimitType
    limit_value: int
    window_seconds: int
    target_type: str  # "agent", "ip", "endpoint", "credential"
    target_identifier: str
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    action_on_violation: str = "block"  # "block", "throttle", "log", "alert"
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)  # Additional metadata for dynamic operations


class RateLimitViolation(BaseModel):
    """Rate limit violation record"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    config_id: str
    target_type: str
    target_identifier: str
    violation_count: int
    window_start: datetime
    window_end: datetime
    action_taken: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SecurityAlert(BaseModel):
    """Security alert model"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    title: str
    description: str
    severity: AlertSeverity
    alert_type: str  # "security_violation", "rate_limit", "credential_expiration", etc.
    source_id: str  # ID of the source (agent, credential, etc.)
    source_type: str  # Type of source
    details: Dict[str, Any] = Field(default_factory=dict)
    status: AlertStatus = AlertStatus.ACTIVE
    created_at: datetime = Field(default_factory=datetime.utcnow)
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    escalation_level: int = 0
    auto_resolve_after: Optional[datetime] = None


class AutomatedResponse(BaseModel):
    """Automated response configuration"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    trigger_conditions: Dict[str, Any] = Field(default_factory=dict)
    actions: List[Dict[str, Any]] = Field(default_factory=list)
    severity_threshold: AlertSeverity = AlertSeverity.WARNING
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class CredentialRotationPolicy(BaseModel):
    """Credential rotation policy"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    credential_type: CredentialType
    rotation_interval_days: int
    warning_days_before_expiry: int = 7
    auto_rotation: bool = False
    rotation_method: str = "manual"  # "manual", "auto", "scheduled"
    notification_channels: List[str] = Field(default_factory=list)
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class PermissionRevocationPolicy(BaseModel):
    """Permission revocation policy"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    revocation_conditions: Dict[str, Any] = Field(default_factory=dict)
    revocation_actions: List[Dict[str, Any]] = Field(default_factory=list)
    notification_required: bool = True
    approval_required: bool = False
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Credential(BaseModel):
    """Secure credential storage model"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    credential_type: CredentialType
    encrypted_value: SecretStr
    authentication_method: AuthenticationMethod
    resource_identifier: str  # e.g., "github.com", "openai.com"
    permissions: Set[PermissionType] = Field(default_factory=set)
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
    last_used: Optional[datetime] = None
    usage_count: int = 0
    is_active: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def get_hash(self) -> str:
        """Generate a hash for the credential"""
        content = f"{self.name}:{self.credential_type}:{self.resource_identifier}"
        return hashlib.sha256(content.encode()).hexdigest()


class Permission(BaseModel):
    """Permission model for access control"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    agent_id: str
    resource_type: ResourceType
    resource_identifier: str
    permissions: Set[PermissionType]
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    granted_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
    granted_by: str  # ID of the agent or user who granted the permission
    conditions: Dict[str, Any] = Field(default_factory=dict)  # Additional conditions
    is_active: bool = True


class SecurityPolicy(BaseModel):
    """Security policy configuration"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    security_level: SecurityLevel
    rules: List[Dict[str, Any]] = Field(default_factory=list)
    permissions_required: Set[PermissionType] = Field(default_factory=set)
    conditions: Dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SecurityViolation(BaseModel):
    """Security violation record"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    violation_type: SecurityViolationType
    severity: SecurityLevel
    agent_id: str
    resource_type: ResourceType
    resource_identifier: str
    description: str
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    detected_by: str  # ID of the system that detected the violation
    action_taken: Optional[str] = None
    resolved: bool = False
    resolution_time: Optional[datetime] = None
    resolution_notes: Optional[str] = None


class SecurityAudit(BaseModel):
    """Security audit record"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    audit_type: str  # "credential_audit", "permission_audit", "code_audit", etc.
    target_id: str  # ID of the target being audited
    target_type: str  # Type of target (agent, credential, policy, etc.)
    auditor_id: str  # ID of the agent performing the audit
    findings: List[Dict[str, Any]] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    security_score: float = Field(ge=0.0, le=1.0)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    status: str = "in_progress"  # "in_progress", "completed", "failed"


class MTLSConfig(BaseModel):
    """mTLS configuration for secure communication"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    component_name: str
    certificate_path: str
    private_key_path: str
    ca_certificate_path: str
    verify_peer: bool = True
    allowed_peers: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
    is_active: bool = True


class BehavioralProfile(BaseModel):
    """Behavioral profile for agent monitoring"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    agent_id: str
    normal_patterns: Dict[str, Any] = Field(default_factory=dict)
    risk_indicators: Dict[str, Any] = Field(default_factory=dict)
    anomaly_thresholds: Dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    confidence_score: float = Field(ge=0.0, le=1.0, default=0.5)


class SecurityMetrics(BaseModel):
    """Security metrics for monitoring and reporting"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    total_violations: int = 0
    violations_by_type: Dict[SecurityViolationType, int] = Field(default_factory=dict)
    violations_by_severity: Dict[SecurityLevel, int] = Field(default_factory=dict)
    active_credentials: int = 0
    expired_credentials: int = 0
    active_permissions: int = 0
    security_audits_completed: int = 0
    average_security_score: float = 0.0
    system_health_score: float = Field(ge=0.0, le=1.0, default=1.0)
    active_alerts: int = 0
    rate_limit_violations: int = 0
    ip_violations: int = 0


class OutputValidationRule(BaseModel):
    """Rule for validating agent outputs"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    name: str
    description: str
    pattern: str  # Regex pattern or validation rule
    validation_type: str  # "regex", "schema", "semantic", "security"
    severity: SecurityLevel = SecurityLevel.MEDIUM
    action: str = "block"  # "block", "flag", "sanitize", "log"
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SandboxConfig(BaseModel):
    """Sandbox configuration for agent isolation"""
    id: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    agent_id: str
    container_config: Dict[str, Any] = Field(default_factory=dict)
    network_policy: Dict[str, Any] = Field(default_factory=dict)
    file_system_policy: Dict[str, Any] = Field(default_factory=dict)
    resource_limits: Dict[str, Any] = Field(default_factory=dict)
    security_context: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True 