"""
Security Module for Orchestrator AI.

This module provides comprehensive security features including:
- Secure credential management
- mTLS for inter-component communication
- Security scanning and audit system
- Access control and permissions
- Enhanced agent sandboxing
- Behavioral monitoring
- Automated security responses
"""

from .security_manager import SecurityManager, security_manager
from .credential_manager import CredentialManager, credential_manager
from .mtls_manager import MTLSManager, mtls_manager
from .security_scanner import SecurityScanner, security_scanner
from .access_control import AccessControlManager, access_control_manager
from .sandbox_manager import SandboxManager, sandbox_manager

__all__ = [
    # Main security manager
    "SecurityManager",
    "security_manager",
    
    # Component managers
    "CredentialManager",
    "credential_manager",
    "MTLSManager",
    "mtls_manager",
    "SecurityScanner",
    "security_scanner",
    "AccessControlManager",
    "access_control_manager",
    "SandboxManager",
    "sandbox_manager",
]

# Version information
__version__ = "5.1.0"
__author__ = "Orchestrator AI Team"
__description__ = "Comprehensive security system for Orchestrator AI" 