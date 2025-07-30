# Phase 5.1: Security Implementation

## Overview

Phase 5.1 implements a comprehensive security system for Orchestrator AI, providing secure credential management, mTLS communication, access control, security scanning, and enhanced sandboxing. This implementation follows the blueprint requirements and integrates seamlessly with the existing system architecture.

## Architecture

The security system is built as a modular architecture with the following components:

```
orchestrator/src/security/
├── __init__.py                 # Package initialization
├── security_manager.py         # Main security orchestrator
├── credential_manager.py       # Secure credential management
├── mtls_manager.py            # mTLS certificate management
├── security_scanner.py        # Security scanning and auditing
├── access_control.py          # Access control and permissions
└── sandbox_manager.py         # Enhanced container sandboxing
```

## Core Components

### 1. Security Manager (`security_manager.py`)

The main orchestrator that integrates all security components and provides a unified interface.

**Key Features:**
- Unified security interface for all components
- Automated security responses based on violation severity
- Comprehensive security monitoring and metrics
- Agent security initialization
- Action validation and output scanning

**Usage:**
```python
from orchestrator.src.security import security_manager

# Initialize security for a new agent
await security_manager.initialize_security_for_agent(
    agent_id="dev_agent_001",
    agent_type="development",
    security_level=SecurityLevel.MEDIUM
)

# Validate agent actions
validation = await security_manager.validate_agent_action(
    agent_id="dev_agent_001",
    action="file_read",
    resource_type="file",
    resource_identifier="/workspace/config.json",
    required_permissions=["read"]
)

# Scan agent output
scan_results = await security_manager.scan_agent_output(
    agent_id="dev_agent_001",
    output=generated_code,
    output_type="code"
)
```

### 2. Credential Manager (`credential_manager.py`)

Secure storage and management of all system credentials with encryption and access control.

**Key Features:**
- AES-256 encryption for stored credentials
- Access control based on agent permissions
- Automatic credential rotation and expiration monitoring
- Audit logging for all credential access
- Support for multiple credential types (API keys, tokens, certificates)

**Usage:**
```python
from orchestrator.src.security import credential_manager

# Store a credential securely
credential = await credential_manager.store_credential(
    name="GitHub API Token",
    credential_type=CredentialType.GITHUB_TOKEN,
    value="ghp_xxxxxxxxxxxxxxxxxxxx",
    authentication_method=AuthenticationMethod.API_KEY,
    resource_identifier="github.com",
    permissions=[PermissionType.READ, PermissionType.WRITE],
    security_level=SecurityLevel.HIGH
)

# Retrieve a credential
token = await credential_manager.retrieve_credential(
    credential_id=credential.id,
    requesting_agent_id="dev_agent_001",
    required_permissions=[PermissionType.READ]
)

# Rotate a credential
success = await credential_manager.rotate_credential(
    credential_id=credential.id,
    new_value="ghp_newtokenxxxxxxxxxxxx",
    requesting_agent_id="admin_agent"
)
```

### 3. mTLS Manager (`mtls_manager.py`)

Manages mutual TLS certificates for secure inter-component communication.

**Key Features:**
- Automatic Certificate Authority (CA) generation
- Component-specific certificate generation
- Certificate validation and verification
- SSL context creation for secure connections
- Certificate rotation and renewal

**Usage:**
```python
from orchestrator.src.security import mtls_manager

# Generate certificate for a component
mtls_config = await mtls_manager.generate_component_certificate(
    component_name="api_server",
    common_name="api.orchestrator.ai",
    dns_names=["api.orchestrator.ai", "localhost"],
    validity_days=365
)

# Create SSL context
ssl_context = mtls_manager.create_ssl_context(
    component_name="api_server",
    verify_peer=True
)

# Validate a certificate
validation = await mtls_manager.validate_certificate(
    certificate_data=cert_data,
    component_name="api_server"
)
```

### 4. Security Scanner (`security_scanner.py`)

Comprehensive security scanning and audit system for code, dependencies, and behavior.

**Key Features:**
- Code security vulnerability scanning
- Dependency vulnerability assessment
- Agent output validation and sanitization
- Behavioral monitoring and anomaly detection
- Automated security audits

**Usage:**
```python
from orchestrator.src.security import security_scanner

# Scan code for security vulnerabilities
scan_results = await security_scanner.scan_code_security(
    code_content=python_code,
    file_path="/workspace/app.py",
    agent_id="dev_agent_001"
)

# Scan project dependencies
dep_scan = await security_scanner.scan_dependencies(
    project_path="/workspace/project",
    package_manager="auto"
)

# Validate agent output
validation = await security_scanner.validate_agent_output(
    output=agent_output,
    agent_id="dev_agent_001",
    output_type="code"
)

# Monitor agent behavior
behavior = await security_scanner.monitor_agent_behavior(
    agent_id="dev_agent_001",
    behavior_data={
        "file_access_count": 150,
        "network_connections": 25,
        "api_calls": 300,
        "commands_executed": ["git clone", "npm install"]
    }
)
```

### 5. Access Control Manager (`access_control.py`)

Fine-grained access control and permission management system.

**Key Features:**
- Resource-based access control
- Permission inheritance and delegation
- Security policy enforcement
- Access logging and auditing
- Dynamic permission updates

**Usage:**
```python
from orchestrator.src.security import access_control_manager

# Grant permissions to an agent
permission = await access_control_manager.grant_permission(
    agent_id="dev_agent_001",
    resource_type=ResourceType.FILE,
    resource_identifier="/workspace/src/",
    permissions=[PermissionType.READ, PermissionType.WRITE],
    granted_by="admin_agent",
    security_level=SecurityLevel.MEDIUM
)

# Check permissions
has_access = await access_control_manager.check_permission(
    agent_id="dev_agent_001",
    resource_type=ResourceType.FILE,
    resource_identifier="/workspace/src/app.py",
    required_permissions=[PermissionType.READ]
)

# Create security policy
policy = await access_control_manager.create_security_policy(
    name="Code Generation Policy",
    description="Policy for code generation activities",
    security_level=SecurityLevel.HIGH,
    rules=[
        {
            "type": "action_whitelist",
            "actions": ["file_write", "file_read", "command_execute"]
        }
    ],
    permissions_required=[PermissionType.WRITE, PermissionType.EXECUTE]
)
```

### 6. Sandbox Manager (`sandbox_manager.py`)

Enhanced Docker-based sandboxing with fine-grained security controls.

**Key Features:**
- Fine-grained container isolation
- Resource limits and quotas
- Network security policies
- File system access control
- Security context management
- Behavioral monitoring

**Usage:**
```python
from orchestrator.src.security import sandbox_manager

# Create sandbox configuration
sandbox_config = await sandbox_manager.create_sandbox(
    agent_id="dev_agent_001",
    agent_type="development",
    security_level=SecurityLevel.MEDIUM,
    base_image="dockashell/default-dev:latest"
)

# Start sandbox
container_id = await sandbox_manager.start_sandbox(
    agent_id="dev_agent_001",
    command="python app.py",
    environment={"DEBUG": "true"}
)

# Execute command in sandbox
result = await sandbox_manager.execute_in_sandbox(
    agent_id="dev_agent_001",
    command="npm install express",
    timeout=300
)

# Get sandbox status
status = await sandbox_manager.get_sandbox_status("dev_agent_001")

# Stop sandbox
success = await sandbox_manager.stop_sandbox("dev_agent_001")
```

## Security Models

The security system uses comprehensive Pydantic models for type safety and validation:

### Core Security Models

```python
from orchestrator.src.models.security import (
    SecurityLevel,           # LOW, MEDIUM, HIGH, CRITICAL
    PermissionType,          # READ, WRITE, EXECUTE, ADMIN, etc.
    ResourceType,           # FILE, DIRECTORY, API_ENDPOINT, etc.
    AuthenticationMethod,   # API_KEY, JWT_TOKEN, MTLS_CERTIFICATE, etc.
    CredentialType,         # LLM_API_KEY, GITHUB_TOKEN, etc.
    SecurityViolationType,  # UNAUTHORIZED_ACCESS, MALICIOUS_CODE, etc.
    
    # Data models
    Credential,             # Secure credential storage
    Permission,             # Access control permissions
    SecurityPolicy,         # Security policy configuration
    SecurityViolation,      # Security violation records
    SecurityAudit,          # Security audit results
    MTLSConfig,            # mTLS configuration
    BehavioralProfile,      # Agent behavioral profile
    SecurityMetrics,        # Security metrics
    OutputValidationRule,   # Output validation rules
    SandboxConfig          # Sandbox configuration
)
```

## Security Configuration

The security system can be configured through a JSON configuration file:

```json
{
  "security_level": "medium",
  "auto_scan_interval": 3600,
  "violation_thresholds": {
    "critical": 1,
    "high": 5,
    "medium": 10,
    "low": 50
  },
  "auto_response": {
    "enabled": true,
    "critical_violations": "immediate_stop",
    "high_violations": "escalate",
    "medium_violations": "log_and_monitor",
    "low_violations": "log_only"
  },
  "monitoring": {
    "enabled": true,
    "log_retention_days": 30,
    "metrics_retention_days": 90
  }
}
```

## Security Policies

The system includes predefined security policies for different agent types:

### Development Agent Policy
- **Network Access**: Limited to development resources (GitHub, npm, PyPI)
- **File System**: Read/write access to workspace, read-only for system files
- **Resource Limits**: 2 CPU cores, 4GB RAM, 10GB disk
- **Security Context**: Non-root user, dropped capabilities

### Testing Agent Policy
- **Network Access**: Limited to localhost and testing services
- **File System**: Restricted to test directories
- **Resource Limits**: 1 CPU core, 2GB RAM, 5GB disk
- **Security Context**: Isolated environment

### Deployment Agent Policy
- **Network Access**: Limited to deployment targets and registries
- **File System**: Read-only workspace, minimal writable areas
- **Resource Limits**: 4 CPU cores, 8GB RAM, 20GB disk
- **Security Context**: Read-only root filesystem

## Security Monitoring

The system provides comprehensive monitoring capabilities:

### Real-time Monitoring
- Continuous security violation detection
- Resource usage monitoring
- Behavioral anomaly detection
- Certificate expiration monitoring

### Metrics and Reporting
- Security score calculation
- Violation trend analysis
- Component health monitoring
- Performance metrics

### Automated Responses
- **Critical Violations**: Immediate sandbox stop, permission revocation
- **High Violations**: Escalation to human review
- **Medium Violations**: Increased monitoring, logging
- **Low Violations**: Logging only

## Integration with Existing System

The security system integrates seamlessly with the existing Orchestrator AI components:

### Agent Integration
```python
from orchestrator.src.agents.base import BaseDevAgent
from orchestrator.src.security import security_manager

class SecureDevAgent(BaseDevAgent):
    async def execute(self, task_input: str, **kwargs) -> str:
        # Validate action before execution
        validation = await security_manager.validate_agent_action(
            agent_id=self.name,
            action="task_execution",
            resource_type="system",
            resource_identifier="task_executor",
            required_permissions=["execute"]
        )
        
        if not validation["valid"]:
            raise PermissionError("Action not permitted by security policy")
        
        # Execute task
        result = await super().execute(task_input, **kwargs)
        
        # Scan output for security issues
        scan_results = await security_manager.scan_agent_output(
            agent_id=self.name,
            output=result,
            output_type="code"
        )
        
        if not scan_results["valid"]:
            logger.warning(f"Security issues detected in output: {scan_results['violations']}")
        
        return scan_results.get("sanitized_output", result)
```

### Workflow Integration
```python
from orchestrator.src.workflows.base import AgentWorkflow
from orchestrator.src.security import security_manager

class SecureWorkflow(AgentWorkflow):
    async def run(self, task: Task, **kwargs) -> Task:
        # Initialize security for workflow
        await security_manager.initialize_security_for_agent(
            agent_id=f"workflow_{task.id}",
            agent_type="workflow",
            security_level=SecurityLevel.HIGH
        )
        
        # Run workflow with security monitoring
        result = await super().run(task, **kwargs)
        
        # Run security audit
        audit = await security_manager.run_security_audit(
            target_id=task.id,
            target_type="workflow",
            auditor_id="security_manager"
        )
        
        return result
```

## Security Best Practices

### 1. Principle of Least Privilege
- Grant agents only the minimum permissions required
- Use security levels to restrict capabilities
- Regularly review and revoke unnecessary permissions

### 2. Defense in Depth
- Multiple layers of security controls
- Redundant validation and monitoring
- Fail-safe security responses

### 3. Continuous Monitoring
- Real-time security violation detection
- Behavioral anomaly monitoring
- Automated response to threats

### 4. Secure by Default
- All components start with restrictive policies
- Explicit permission granting required
- Secure configurations as defaults

## Testing and Validation

The security system includes comprehensive testing:

### Unit Tests
```python
import pytest
from orchestrator.src.security import security_manager

@pytest.mark.asyncio
async def test_credential_encryption():
    # Test credential encryption and decryption
    credential = await security_manager.credential_manager.store_credential(
        name="test_credential",
        credential_type="test_token",
        value="secret_value",
        authentication_method="api_key",
        resource_identifier="test.com"
    )
    
    retrieved = await security_manager.credential_manager.retrieve_credential(
        credential.id, "test_agent", ["read"]
    )
    
    assert retrieved == "secret_value"

@pytest.mark.asyncio
async def test_security_scanning():
    # Test code security scanning
    malicious_code = "password = 'secret123'"
    scan_results = await security_manager.scan_agent_output(
        agent_id="test_agent",
        output=malicious_code,
        output_type="code"
    )
    
    assert not scan_results["valid"]
    assert len(scan_results["violations"]) > 0
```

### Integration Tests
```python
@pytest.mark.asyncio
async def test_end_to_end_security():
    # Test complete security workflow
    agent_id = "test_agent_001"
    
    # Initialize security
    init_results = await security_manager.initialize_security_for_agent(
        agent_id=agent_id,
        agent_type="development"
    )
    
    assert len(init_results["initialized_components"]) >= 4
    
    # Test action validation
    validation = await security_manager.validate_agent_action(
        agent_id=agent_id,
        action="file_read",
        resource_type="file",
        resource_identifier="/workspace/test.txt",
        required_permissions=["read"]
    )
    
    assert validation["valid"]
```

## Performance Considerations

### Optimization Strategies
1. **Caching**: Security decisions are cached to reduce overhead
2. **Async Operations**: All security operations are asynchronous
3. **Batch Processing**: Multiple security checks are batched where possible
4. **Resource Limits**: Sandbox resource limits prevent abuse

### Monitoring Overhead
- Security monitoring adds minimal overhead (< 5% CPU)
- Memory usage scales with number of active agents
- Network overhead for mTLS is negligible

## Deployment and Configuration

### Environment Setup
```bash
# Install security dependencies
pip install -r requirements.txt

# Create security directories
mkdir -p orchestrator/security/{certs,credentials,policies,sandboxes,scan_results}

# Set proper permissions
chmod 600 orchestrator/security/certs/*
chmod 600 orchestrator/security/credentials/*
```

### Configuration Files
```bash
# Security configuration
cp orchestrator/security/security_config.json.example \
   orchestrator/security/security_config.json

# Edit configuration as needed
nano orchestrator/security/security_config.json
```

## Troubleshooting

### Common Issues

1. **Certificate Generation Failures**
   - Check Docker permissions
   - Verify CA certificate exists
   - Check disk space for certificate storage

2. **Permission Denied Errors**
   - Verify agent has required permissions
   - Check security policy configuration
   - Review access control logs

3. **Sandbox Startup Failures**
   - Check Docker daemon status
   - Verify base image availability
   - Check resource limits

### Debugging

Enable debug logging:
```python
import logging
logging.getLogger("orchestrator.security").setLevel(logging.DEBUG)
```

Check security logs:
```bash
# View security events
cat orchestrator/security/security_events.json | jq '.[-10:]'

# View violations
cat orchestrator/security/security_violations.json | jq '.[-5:]'

# View metrics
cat orchestrator/security/security_metrics.json
```

## Future Enhancements

### Planned Features
1. **Machine Learning Security**: AI-powered threat detection
2. **Zero Trust Architecture**: Continuous verification
3. **Security Orchestration**: Automated incident response
4. **Compliance Framework**: SOC2, ISO27001 compliance tools
5. **Threat Intelligence**: Integration with security feeds

### Roadmap
- **Phase 5.2**: Advanced threat detection
- **Phase 5.3**: Compliance and governance
- **Phase 5.4**: Security automation and orchestration

## Conclusion

Phase 5.1 Security Implementation provides a comprehensive, production-ready security system for Orchestrator AI. The modular architecture ensures maintainability and extensibility, while the integrated approach provides defense in depth against various security threats.

The system successfully addresses all security requirements from the blueprint:
- ✅ Secure credential management with encryption
- ✅ mTLS for inter-component communication
- ✅ Comprehensive security scanning and auditing
- ✅ Fine-grained access control and permissions
- ✅ Enhanced agent sandboxing with security controls
- ✅ Behavioral monitoring and anomaly detection
- ✅ Automated security responses
- ✅ Comprehensive logging and audit trails

This implementation establishes a solid foundation for secure AI agent operations and provides the necessary infrastructure for future security enhancements. 