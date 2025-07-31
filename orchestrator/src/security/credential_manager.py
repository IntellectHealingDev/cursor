"""
Secure Credential Management System for Orchestrator AI.

This module provides secure storage, encryption, and access control for all
credentials used by the system, including API keys, tokens, and certificates.
"""

import os
import json
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path
import asyncio
from loguru import logger

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization
from cryptography import x509
from cryptography.x509.oid import NameOID

from ..models.security import (
    Credential, CredentialType, AuthenticationMethod, SecurityLevel,
    PermissionType, ResourceType
)
from ..models.task import Task


class CredentialManager:
    """
    Secure credential management system with encryption and access control.
    
    Features:
    - AES-256 encryption for stored credentials
    - Access control based on agent permissions
    - Automatic credential rotation
    - Audit logging for all access
    - Integration with mTLS certificate management
    """
    
    def __init__(self, master_key_path: str = None, credentials_dir: str = None):
        """
        Initialize the credential manager.
        
        Args:
            master_key_path: Path to the master encryption key
            credentials_dir: Directory to store encrypted credentials
        """
        self.credentials_dir = Path(credentials_dir or "orchestrator/credentials")
        self.credentials_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize encryption
        self.master_key_path = Path(master_key_path or "orchestrator/security/master.key")
        self.master_key_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_encryption()
        
        # In-memory cache for performance
        self._credential_cache: Dict[str, Credential] = {}
        self._cache_lock = asyncio.Lock()
        
        # Access control
        self._access_log: List[Dict[str, Any]] = []
        self._permission_cache: Dict[str, Dict[str, List[PermissionType]]] = {}
        
        # Start background tasks
        asyncio.create_task(self._credential_rotation_monitor())
        asyncio.create_task(self._access_log_cleanup())
        
        logger.info("Credential Manager initialized successfully")
    
    def _initialize_encryption(self):
        """Initialize encryption keys and ciphers"""
        try:
            if self.master_key_path.exists():
                # Load existing master key
                with open(self.master_key_path, 'rb') as f:
                    self.master_key = f.read()
            else:
                # Generate new master key
                self.master_key = Fernet.generate_key()
                with open(self.master_key_path, 'wb') as f:
                    f.write(self.master_key)
                
                # Set restrictive permissions
                os.chmod(self.master_key_path, 0o600)
            
            self.cipher = Fernet(self.master_key)
            logger.info("Encryption initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize encryption: {e}")
            raise
    
    def _encrypt_value(self, value: str) -> str:
        """Encrypt a credential value"""
        try:
            encrypted = self.cipher.encrypt(value.encode())
            return base64.b64encode(encrypted).decode()
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            raise
    
    def _decrypt_value(self, encrypted_value: str) -> str:
        """Decrypt a credential value"""
        try:
            encrypted_bytes = base64.b64decode(encrypted_value.encode())
            decrypted = self.cipher.decrypt(encrypted_bytes)
            return decrypted.decode()
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            raise
    
    async def store_credential(
        self,
        name: str,
        credential_type: CredentialType,
        value: str,
        authentication_method: AuthenticationMethod,
        resource_identifier: str,
        permissions: List[PermissionType] = None,
        security_level: SecurityLevel = SecurityLevel.MEDIUM,
        expires_at: Optional[datetime] = None,
        metadata: Dict[str, Any] = None
    ) -> Credential:
        """
        Store a new credential securely.
        
        Args:
            name: Human-readable name for the credential
            credential_type: Type of credential
            value: The actual credential value (will be encrypted)
            authentication_method: How this credential is used
            resource_identifier: What resource this credential accesses
            permissions: What permissions this credential grants
            security_level: Security level for this credential
            expires_at: When this credential expires
            metadata: Additional metadata
            
        Returns:
            The stored credential object
        """
        try:
            # Encrypt the credential value
            encrypted_value = self._encrypt_value(value)
            
            # Create credential object
            credential = Credential(
                name=name,
                credential_type=credential_type,
                encrypted_value=encrypted_value,
                authentication_method=authentication_method,
                resource_identifier=resource_identifier,
                permissions=set(permissions or []),
                security_level=security_level,
                expires_at=expires_at,
                metadata=metadata or {}
            )
            
            # Store to file
            await self._save_credential(credential)
            
            # Update cache
            async with self._cache_lock:
                self._credential_cache[credential.id] = credential
            
            # Log access
            await self._log_access(
                credential.id, "store", "credential_manager", 
                f"Stored credential: {name}"
            )
            
            logger.info(f"Credential stored successfully: {name}")
            return credential
            
        except Exception as e:
            logger.error(f"Failed to store credential {name}: {e}")
            raise
    
    async def retrieve_credential(
        self,
        credential_id: str,
        requesting_agent_id: str,
        required_permissions: List[PermissionType] = None
    ) -> Optional[str]:
        """
        Retrieve a credential value with access control.
        
        Args:
            credential_id: ID of the credential to retrieve
            requesting_agent_id: ID of the agent requesting access
            required_permissions: Permissions required to access this credential
            
        Returns:
            The decrypted credential value, or None if access denied
        """
        try:
            # Get credential from cache or storage
            credential = await self._get_credential(credential_id)
            if not credential:
                logger.warning(f"Credential not found: {credential_id}")
                return None
            
            # Check if credential is active and not expired
            if not credential.is_active:
                logger.warning(f"Credential is inactive: {credential_id}")
                return None
            
            if credential.expires_at and credential.expires_at < datetime.utcnow():
                logger.warning(f"Credential has expired: {credential_id}")
                return None
            
            # Check access permissions
            if not await self._check_access_permissions(
                requesting_agent_id, credential, required_permissions
            ):
                await self._log_violation(
                    credential_id, requesting_agent_id,
                    "permission_violation", "Insufficient permissions"
                )
                logger.warning(f"Access denied to credential {credential_id} by agent {requesting_agent_id}")
                return None
            
            # Decrypt and return value
            decrypted_value = self._decrypt_value(credential.encrypted_value.get_secret_value())
            
            # Update usage statistics
            await self._update_credential_usage(credential)
            
            # Log access
            await self._log_access(
                credential_id, "retrieve", requesting_agent_id,
                f"Credential accessed: {credential.name}"
            )
            
            return decrypted_value
            
        except Exception as e:
            logger.error(f"Failed to retrieve credential {credential_id}: {e}")
            return None
    
    async def list_credentials(
        self,
        requesting_agent_id: str,
        credential_type: Optional[CredentialType] = None,
        resource_identifier: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        List available credentials with access control.
        
        Args:
            requesting_agent_id: ID of the agent requesting the list
            credential_type: Filter by credential type
            resource_identifier: Filter by resource identifier
            
        Returns:
            List of credential metadata (without actual values)
        """
        try:
            credentials = []
            
            # Load all credentials
            all_credentials = await self._load_all_credentials()
            
            for credential in all_credentials:
                # Apply filters
                if credential_type and credential.credential_type != credential_type:
                    continue
                if resource_identifier and credential.resource_identifier != resource_identifier:
                    continue
                
                # Check if agent has access to this credential
                if await self._check_access_permissions(requesting_agent_id, credential, [PermissionType.READ]):
                    credentials.append({
                        "id": credential.id,
                        "name": credential.name,
                        "credential_type": credential.credential_type,
                        "authentication_method": credential.authentication_method,
                        "resource_identifier": credential.resource_identifier,
                        "security_level": credential.security_level,
                        "created_at": credential.created_at,
                        "expires_at": credential.expires_at,
                        "last_used": credential.last_used,
                        "usage_count": credential.usage_count,
                        "is_active": credential.is_active
                    })
            
            return credentials
            
        except Exception as e:
            logger.error(f"Failed to list credentials: {e}")
            return []
    
    async def rotate_credential(
        self,
        credential_id: str,
        new_value: str,
        requesting_agent_id: str
    ) -> bool:
        """
        Rotate a credential with a new value.
        
        Args:
            credential_id: ID of the credential to rotate
            new_value: New credential value
            requesting_agent_id: ID of the agent performing rotation
            
        Returns:
            True if rotation was successful
        """
        try:
            # Get existing credential
            credential = await self._get_credential(credential_id)
            if not credential:
                logger.warning(f"Credential not found for rotation: {credential_id}")
                return False
            
            # Check admin permissions
            if not await self._check_access_permissions(
                requesting_agent_id, credential, [PermissionType.ADMIN]
            ):
                await self._log_violation(
                    credential_id, requesting_agent_id,
                    "permission_violation", "Admin permission required for rotation"
                )
                return False
            
            # Create backup of old credential
            backup_credential = credential.copy()
            backup_credential.id = f"{credential.id}_backup_{int(datetime.utcnow().timestamp())}"
            backup_credential.name = f"{credential.name} (Backup)"
            backup_credential.is_active = False
            
            # Update credential with new value
            credential.encrypted_value = self._encrypt_value(new_value)
            credential.updated_at = datetime.utcnow()
            
            # Store both credentials
            await self._save_credential(backup_credential)
            await self._save_credential(credential)
            
            # Update cache
            async with self._cache_lock:
                self._credential_cache[credential.id] = credential
            
            # Log rotation
            await self._log_access(
                credential_id, "rotate", requesting_agent_id,
                f"Credential rotated: {credential.name}"
            )
            
            logger.info(f"Credential rotated successfully: {credential.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to rotate credential {credential_id}: {e}")
            return False
    
    async def revoke_credential(
        self,
        credential_id: str,
        requesting_agent_id: str
    ) -> bool:
        """
        Revoke a credential (mark as inactive).
        
        Args:
            credential_id: ID of the credential to revoke
            requesting_agent_id: ID of the agent performing revocation
            
        Returns:
            True if revocation was successful
        """
        try:
            credential = await self._get_credential(credential_id)
            if not credential:
                return False
            
            # Check admin permissions
            if not await self._check_access_permissions(
                requesting_agent_id, credential, [PermissionType.ADMIN]
            ):
                await self._log_violation(
                    credential_id, requesting_agent_id,
                    "permission_violation", "Admin permission required for revocation"
                )
                return False
            
            # Mark as inactive
            credential.is_active = False
            credential.updated_at = datetime.utcnow()
            
            # Store updated credential
            await self._save_credential(credential)
            
            # Update cache
            async with self._cache_lock:
                self._credential_cache[credential.id] = credential
            
            # Log revocation
            await self._log_access(
                credential_id, "revoke", requesting_agent_id,
                f"Credential revoked: {credential.name}"
            )
            
            logger.info(f"Credential revoked: {credential.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to revoke credential {credential_id}: {e}")
            return False
    
    async def update_credential(
        self,
        credential_id: str,
        new_value: str,
        updated_by: str,
        new_expires_at: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Update a credential with a new value and optionally new expiration.
        
        Args:
            credential_id: ID of the credential to update
            new_value: New credential value
            updated_by: ID of the agent performing the update
            new_expires_at: New expiration date (optional)
            
        Returns:
            Update result with success status and details
        """
        try:
            # Get existing credential
            credential = await self._get_credential(credential_id)
            if not credential:
                return {
                    "success": False,
                    "reason": "credential_not_found",
                    "details": {"credential_id": credential_id}
                }
            
            # Create backup of old credential
            backup_credential = credential.copy()
            backup_credential.id = f"{credential.id}_backup_{int(datetime.utcnow().timestamp())}"
            backup_credential.name = f"{credential.name} (Backup)"
            backup_credential.is_active = False
            
            # Update credential with new value
            credential.encrypted_value = self._encrypt_value(new_value)
            credential.updated_at = datetime.utcnow()
            
            # Update expiration if provided
            if new_expires_at:
                credential.expires_at = new_expires_at
            
            # Store both credentials
            await self._save_credential(backup_credential)
            await self._save_credential(credential)
            
            # Update cache
            async with self._cache_lock:
                self._credential_cache[credential.id] = credential
            
            # Log update
            await self._log_access(
                credential_id, "update", updated_by,
                f"Credential updated: {credential.name}"
            )
            
            logger.info(f"Credential updated successfully: {credential.name}")
            return {
                "success": True,
                "reason": "updated",
                "details": {
                    "credential_id": credential_id,
                    "updated_by": updated_by,
                    "backup_id": backup_credential.id
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to update credential {credential_id}: {e}")
            return {
                "success": False,
                "reason": "update_error",
                "details": {"error": str(e), "credential_id": credential_id}
            }

    async def update_credential_expiry(
        self,
        credential_id: str,
        new_expires_at: datetime,
        updated_by: str
    ) -> Dict[str, Any]:
        """
        Update only the expiration date of a credential.
        
        Args:
            credential_id: ID of the credential to update
            new_expires_at: New expiration date
            updated_by: ID of the agent performing the update
            
        Returns:
            Update result with success status and details
        """
        try:
            credential = await self._get_credential(credential_id)
            if not credential:
                return {
                    "success": False,
                    "reason": "credential_not_found",
                    "details": {"credential_id": credential_id}
                }
            
            # Update expiration
            credential.expires_at = new_expires_at
            credential.updated_at = datetime.utcnow()
            
            # Store updated credential
            await self._save_credential(credential)
            
            # Update cache
            async with self._cache_lock:
                self._credential_cache[credential.id] = credential
            
            # Log update
            await self._log_access(
                credential_id, "update_expiry", updated_by,
                f"Credential expiry updated: {credential.name} -> {new_expires_at}"
            )
            
            logger.info(f"Credential expiry updated: {credential.name}")
            return {
                "success": True,
                "reason": "expiry_updated",
                "details": {
                    "credential_id": credential_id,
                    "updated_by": updated_by,
                    "new_expires_at": new_expires_at.isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to update credential expiry {credential_id}: {e}")
            return {
                "success": False,
                "reason": "update_error",
                "details": {"error": str(e), "credential_id": credential_id}
            }
    
    async def _save_credential(self, credential: Credential):
        """Save credential to encrypted file"""
        try:
            file_path = self.credentials_dir / f"{credential.id}.json"
            
            # Convert to dict and encrypt sensitive data
            credential_dict = credential.dict()
            credential_dict["encrypted_value"] = credential.encrypted_value.get_secret_value()
            
            # Write to file
            with open(file_path, 'w') as f:
                json.dump(credential_dict, f, indent=2, default=str)
            
            # Set restrictive permissions
            os.chmod(file_path, 0o600)
            
        except Exception as e:
            logger.error(f"Failed to save credential {credential.id}: {e}")
            raise
    
    async def _get_credential(self, credential_id: str) -> Optional[Credential]:
        """Get credential from cache or storage"""
        # Check cache first
        async with self._cache_lock:
            if credential_id in self._credential_cache:
                return self._credential_cache[credential_id]
        
        # Load from storage
        try:
            file_path = self.credentials_dir / f"{credential_id}.json"
            if not file_path.exists():
                return None
            
            with open(file_path, 'r') as f:
                credential_dict = json.load(f)
            
            # Reconstruct credential object
            credential = Credential(**credential_dict)
            
            # Update cache
            async with self._cache_lock:
                self._credential_cache[credential_id] = credential
            
            return credential
            
        except Exception as e:
            logger.error(f"Failed to load credential {credential_id}: {e}")
            return None
    
    async def _load_all_credentials(self) -> List[Credential]:
        """Load all credentials from storage"""
        credentials = []
        
        try:
            for file_path in self.credentials_dir.glob("*.json"):
                try:
                    with open(file_path, 'r') as f:
                        credential_dict = json.load(f)
                    
                    credential = Credential(**credential_dict)
                    credentials.append(credential)
                    
                except Exception as e:
                    logger.error(f"Failed to load credential from {file_path}: {e}")
                    continue
            
        except Exception as e:
            logger.error(f"Failed to load credentials: {e}")
        
        return credentials
    
    async def _check_access_permissions(
        self,
        agent_id: str,
        credential: Credential,
        required_permissions: List[PermissionType] = None
    ) -> bool:
        """Check if agent has permission to access credential"""
        try:
            # For now, implement basic permission checking
            # In a full implementation, this would check against a permission database
            
            # Check if agent has any of the required permissions
            if required_permissions:
                agent_permissions = await self._get_agent_permissions(agent_id)
                if not any(perm in agent_permissions for perm in required_permissions):
                    return False
            
            # Check credential-specific permissions
            if credential.permissions:
                agent_permissions = await self._get_agent_permissions(agent_id)
                if not any(perm in agent_permissions for perm in credential.permissions):
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to check access permissions: {e}")
            return False
    
    async def _get_agent_permissions(self, agent_id: str) -> List[PermissionType]:
        """Get permissions for an agent (placeholder implementation)"""
        # This would typically query a permission database
        # For now, return basic permissions for development
        return [PermissionType.READ, PermissionType.WRITE]
    
    async def _update_credential_usage(self, credential: Credential):
        """Update credential usage statistics"""
        try:
            credential.usage_count += 1
            credential.last_used = datetime.utcnow()
            await self._save_credential(credential)
            
        except Exception as e:
            logger.error(f"Failed to update credential usage: {e}")
    
    async def _log_access(
        self,
        credential_id: str,
        action: str,
        agent_id: str,
        description: str
    ):
        """Log credential access for audit purposes"""
        try:
            log_entry = {
                "timestamp": datetime.utcnow().isoformat(),
                "credential_id": credential_id,
                "action": action,
                "agent_id": agent_id,
                "description": description
            }
            
            self._access_log.append(log_entry)
            
            # Keep log size manageable
            if len(self._access_log) > 10000:
                self._access_log = self._access_log[-5000:]
                
        except Exception as e:
            logger.error(f"Failed to log access: {e}")
    
    async def _log_violation(
        self,
        credential_id: str,
        agent_id: str,
        violation_type: str,
        description: str
    ):
        """Log security violations"""
        try:
            violation = {
                "timestamp": datetime.utcnow().isoformat(),
                "credential_id": credential_id,
                "agent_id": agent_id,
                "violation_type": violation_type,
                "description": description
            }
            
            # Log to security violation file
            violations_file = self.credentials_dir.parent / "security_violations.json"
            
            violations = []
            if violations_file.exists():
                with open(violations_file, 'r') as f:
                    violations = json.load(f)
            
            violations.append(violation)
            
            with open(violations_file, 'w') as f:
                json.dump(violations, f, indent=2)
            
            logger.warning(f"Security violation logged: {violation_type} - {description}")
            
        except Exception as e:
            logger.error(f"Failed to log violation: {e}")
    
    async def _credential_rotation_monitor(self):
        """Monitor credentials for rotation needs"""
        while True:
            try:
                await asyncio.sleep(3600)  # Check every hour
                
                credentials = await self._load_all_credentials()
                now = datetime.utcnow()
                
                for credential in credentials:
                    if credential.expires_at and credential.expires_at < now + timedelta(days=7):
                        logger.warning(f"Credential {credential.name} expires soon: {credential.expires_at}")
                        
                        # Trigger automatic rotation or alert
                        await self._trigger_credential_rotation(credential)
                        
            except Exception as e:
                logger.error(f"Error in credential rotation monitor: {e}")
    
    async def _trigger_credential_rotation(self, credential: Credential):
        """Trigger automatic credential rotation or alert"""
        try:
            # Check if automatic rotation is enabled for this credential type
            from .credential_rotation import credential_rotation_manager
            
            # Find applicable policy
            policy = await credential_rotation_manager._find_applicable_policy(credential.credential_type)
            
            if policy and policy.auto_rotation:
                # Auto-rotate the credential
                logger.info(f"Auto-rotating credential: {credential.name}")
                
                # Generate new credential
                from .credential_generator import credential_generator
                new_credential_data = credential_generator.generate_credential_by_type(
                    credential_type=credential.credential_type
                )
                
                # Update the credential
                update_result = await self.update_credential(
                    credential_id=credential.id,
                    new_value=new_credential_data["value"],
                    updated_by="system_auto_rotation"
                )
                
                if update_result.get("success"):
                    logger.info(f"Successfully auto-rotated credential: {credential.name}")
                    
                    # Record rotation in rotation manager
                    await credential_rotation_manager._record_rotation_history(
                        credential_id=credential.id,
                        rotated_by="system_auto_rotation",
                        rotation_reason="automatic_expiration",
                        credential_type=credential.credential_type
                    )
                    
                    # Create rotation notification
                    await credential_rotation_manager._create_rotation_notification(
                        credential_id=credential.id,
                        credential_name=credential.name,
                        rotation_reason="automatic_expiration",
                        policy_id=policy.id if policy else None
                    )
                else:
                    logger.error(f"Failed to auto-rotate credential: {credential.name}")
                    
            else:
                # Create alert for manual rotation
                await self._create_expiration_alert(credential)
                
        except Exception as e:
            logger.error(f"Error triggering credential rotation: {e}")
    
    async def _create_expiration_alert(self, credential: Credential):
        """Create an expiration alert for a credential"""
        try:
            from .security_alerts import security_alert_manager
            
            days_until_expiry = (credential.expires_at - datetime.utcnow()).days
            
            alert = {
                "title": f"Credential Expiration: {credential.name}",
                "description": f"Credential {credential.name} expires in {days_until_expiry} days",
                "severity": "critical" if days_until_expiry <= 0 else "warning",
                "alert_type": "credential_expiration",
                "source_id": credential.id,
                "source_type": "credential",
                "details": {
                    "credential_id": credential.id,
                    "credential_name": credential.name,
                    "expires_at": credential.expires_at.isoformat(),
                    "days_until_expiry": days_until_expiry,
                    "credential_type": credential.credential_type.value
                }
            }
            
            # Send to security alert manager
            await security_alert_manager.create_alert(**alert)
            
            logger.warning(f"Expiration alert created for credential: {credential.name}")
            
        except Exception as e:
            logger.error(f"Error creating expiration alert: {e}")
    
    async def _access_log_cleanup(self):
        """Clean up old access logs"""
        while True:
            try:
                await asyncio.sleep(86400)  # Run daily
                
                # Remove logs older than 30 days
                cutoff = datetime.utcnow() - timedelta(days=30)
                self._access_log = [
                    log for log in self._access_log
                    if datetime.fromisoformat(log["timestamp"]) > cutoff
                ]
                
            except Exception as e:
                logger.error(f"Error in access log cleanup: {e}")
    
    def get_access_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent access log entries"""
        return self._access_log[-limit:]
    
    async def export_credentials_summary(self) -> Dict[str, Any]:
        """Export a summary of all credentials (without actual values)"""
        try:
            credentials = await self._load_all_credentials()
            
            summary = {
                "total_credentials": len(credentials),
                "active_credentials": len([c for c in credentials if c.is_active]),
                "expired_credentials": len([c for c in credentials if c.expires_at and c.expires_at < datetime.utcnow()]),
                "by_type": {},
                "by_security_level": {},
                "recent_access": self.get_access_log(50)
            }
            
            for credential in credentials:
                # Count by type
                cred_type = credential.credential_type.value
                summary["by_type"][cred_type] = summary["by_type"].get(cred_type, 0) + 1
                
                # Count by security level
                sec_level = credential.security_level.value
                summary["by_security_level"][sec_level] = summary["by_security_level"].get(sec_level, 0) + 1
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to export credentials summary: {e}")
            return {}

    async def check_credential_health(self, credential_id: str) -> Dict[str, Any]:
        """
        Check the health status of a credential.
        
        Args:
            credential_id: ID of the credential to check
            
        Returns:
            Health status information
        """
        try:
            credential = await self._get_credential(credential_id)
            if not credential:
                return {
                    "healthy": False,
                    "reason": "credential_not_found",
                    "details": {"credential_id": credential_id}
                }
            
            health_status = {
                "credential_id": credential_id,
                "name": credential.name,
                "healthy": True,
                "issues": [],
                "recommendations": []
            }
            
            # Check if credential is active
            if not credential.is_active:
                health_status["healthy"] = False
                health_status["issues"].append("Credential is inactive")
            
            # Check expiration
            if credential.expires_at:
                now = datetime.utcnow()
                if credential.expires_at <= now:
                    health_status["healthy"] = False
                    health_status["issues"].append("Credential has expired")
                    health_status["recommendations"].append("Rotate credential immediately")
                elif credential.expires_at <= now + timedelta(days=7):
                    health_status["issues"].append("Credential expires soon")
                    health_status["recommendations"].append("Consider rotating credential")
            
            # Check usage patterns
            if credential.usage_count > 1000:
                health_status["issues"].append("High usage detected")
                health_status["recommendations"].append("Consider rotating credential due to high usage")
            
            # Check last usage
            if credential.last_used:
                days_since_last_use = (datetime.utcnow() - credential.last_used).days
                if days_since_last_use > 30:
                    health_status["issues"].append("Credential hasn't been used recently")
                    health_status["recommendations"].append("Consider revoking unused credential")
            
            return health_status
            
        except Exception as e:
            logger.error(f"Error checking credential health: {e}")
            return {
                "healthy": False,
                "reason": "check_error",
                "details": {"error": str(e), "credential_id": credential_id}
            }
    
    async def get_credentials_needing_attention(self) -> List[Dict[str, Any]]:
        """
        Get list of credentials that need attention (expiring, unused, etc.).
        
        Returns:
            List of credentials needing attention
        """
        try:
            credentials_needing_attention = []
            all_credentials = await self._load_all_credentials()
            now = datetime.utcnow()
            
            for credential in all_credentials:
                if not credential.is_active:
                    continue
                
                attention_needed = False
                reasons = []
                
                # Check expiration
                if credential.expires_at and credential.expires_at <= now + timedelta(days=7):
                    attention_needed = True
                    reasons.append("expiring_soon")
                
                # Check high usage
                if credential.usage_count > 1000:
                    attention_needed = True
                    reasons.append("high_usage")
                
                # Check unused credentials
                if credential.last_used and (now - credential.last_used).days > 30:
                    attention_needed = True
                    reasons.append("unused")
                
                if attention_needed:
                    credentials_needing_attention.append({
                        "credential_id": credential.id,
                        "name": credential.name,
                        "credential_type": credential.credential_type,
                        "reasons": reasons,
                        "expires_at": credential.expires_at.isoformat() if credential.expires_at else None,
                        "last_used": credential.last_used.isoformat() if credential.last_used else None,
                        "usage_count": credential.usage_count
                    })
            
            return credentials_needing_attention
            
        except Exception as e:
            logger.error(f"Error getting credentials needing attention: {e}")
            return []


# Global credential manager instance
credential_manager = CredentialManager() 