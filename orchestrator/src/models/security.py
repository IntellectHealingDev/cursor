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
        """Get a hash of the credential for comparison"""
        return hashlib.sha256(
            f"{self.name}:{self.credential_type}:{self.resource_identifier}".encode()
        ).hexdigest()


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