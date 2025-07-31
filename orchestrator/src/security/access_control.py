"""
Access Control and Permissions System for Orchestrator AI.

This module provides fine-grained access control, permission management,
and security policy enforcement for all system components.
"""

import os
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any, Tuple
from pathlib import Path
import asyncio
from loguru import logger

from ..models.security import (
    Permission, PermissionType, ResourceType, SecurityLevel,
    SecurityPolicy, SecurityViolation, SecurityViolationType
)
from ..models.task import Task


class AccessControlManager:
    """
    Comprehensive access control and permissions management system.
    
    Features:
    - Fine-grained permission management
    - Resource-based access control
    - Security policy enforcement
    - Permission inheritance and delegation
    - Access logging and auditing
    - Dynamic permission updates
    """
    
    def __init__(self, policies_dir: str = None):
        """
        Initialize the access control manager.
        
        Args:
            policies_dir: Directory to store security policies
        """
        self.policies_dir = Path(policies_dir or "orchestrator/security/policies")
        self.policies_dir.mkdir(parents=True, exist_ok=True)
        
        # Permission storage
        self._permissions: Dict[str, List[Permission]] = {}  # agent_id -> permissions
        self._resource_permissions: Dict[str, Dict[str, List[Permission]]] = {}  # resource_type -> resource_id -> permissions
        self._policies: Dict[str, SecurityPolicy] = {}
        
        # Access control cache
        self._access_cache: Dict[str, Dict[str, bool]] = {}  # agent_id -> resource -> has_access
        self._cache_lock = asyncio.Lock()
        
        # Access logging
        self._access_log: List[Dict[str, Any]] = []
        self._violations: List[SecurityViolation] = []
        
        # Load existing policies and permissions
        asyncio.create_task(self._load_policies())
        asyncio.create_task(self._load_permissions())
        
        # Start background tasks
        asyncio.create_task(self._permission_monitor())
        asyncio.create_task(self._access_log_cleanup())
        
        logger.info("Access Control Manager initialized successfully")
    
    async def grant_permission(
        self,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str,
        permissions: List[PermissionType],
        granted_by: str,
        security_level: SecurityLevel = SecurityLevel.MEDIUM,
        expires_at: Optional[datetime] = None,
        conditions: Dict[str, Any] = None
    ) -> Permission:
        """
        Grant permissions to an agent for a specific resource.
        
        Args:
            agent_id: ID of the agent receiving permissions
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            permissions: List of permissions to grant
            granted_by: ID of the agent granting permissions
            security_level: Security level for these permissions
            expires_at: When these permissions expire
            conditions: Additional conditions for permission use
            
        Returns:
            The created permission object
        """
        try:
            # Validate permissions
            if not permissions:
                raise ValueError("At least one permission must be specified")
            
            # Check if granting agent has admin permissions
            if not await self._check_admin_permissions(granted_by, resource_type, resource_identifier):
                await self._log_violation(
                    SecurityViolationType.PERMISSION_VIOLATION,
                    SecurityLevel.HIGH,
                    granted_by,
                    resource_type,
                    resource_identifier,
                    f"Attempted to grant permissions without admin access"
                )
                raise PermissionError(f"Agent {granted_by} lacks admin permissions to grant access")
            
            # Create permission
            permission = Permission(
                agent_id=agent_id,
                resource_type=resource_type,
                resource_identifier=resource_identifier,
                permissions=set(permissions),
                security_level=security_level,
                granted_by=granted_by,
                expires_at=expires_at,
                conditions=conditions or {}
            )
            
            # Store permission
            await self._store_permission(permission)
            
            # Update caches
            await self._update_permission_caches(permission)
            
            # Log access
            await self._log_access(
                agent_id, "grant_permission", granted_by,
                f"Granted {', '.join(permissions)} permissions for {resource_type} {resource_identifier}"
            )
            
            logger.info(f"Permission granted to {agent_id} for {resource_type} {resource_identifier}")
            return permission
            
        except Exception as e:
            logger.error(f"Failed to grant permission: {e}")
            raise
    
    async def revoke_permission(
        self,
        permission_id: str,
        revoked_by: str
    ) -> bool:
        """
        Revoke a specific permission.
        
        Args:
            permission_id: ID of the permission to revoke
            revoked_by: ID of the agent revoking the permission
            
        Returns:
            True if permission was successfully revoked
        """
        try:
            # Find permission
            permission = await self._find_permission_by_id(permission_id)
            if not permission:
                logger.warning(f"Permission not found: {permission_id}")
                return False
            
            # Check if revoking agent has admin permissions
            if not await self._check_admin_permissions(revoked_by, permission.resource_type, permission.resource_identifier):
                await self._log_violation(
                    SecurityViolationType.PERMISSION_VIOLATION,
                    SecurityLevel.HIGH,
                    revoked_by,
                    permission.resource_type,
                    permission.resource_identifier,
                    f"Attempted to revoke permissions without admin access"
                )
                return False
            
            # Mark permission as inactive
            permission.is_active = False
            
            # Store updated permission
            await self._store_permission(permission)
            
            # Update caches
            await self._update_permission_caches(permission, remove=True)
            
            # Log access
            await self._log_access(
                permission.agent_id, "revoke_permission", revoked_by,
                f"Revoked permissions for {permission.resource_type} {permission.resource_identifier}"
            )
            
            logger.info(f"Permission revoked: {permission_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to revoke permission: {e}")
            return False
    
    async def check_permission(
        self,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str,
        required_permissions: List[PermissionType]
    ) -> bool:
        """
        Check if an agent has the required permissions for a resource.
        
        Args:
            agent_id: ID of the agent to check
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            required_permissions: Permissions required for access
            
        Returns:
            True if agent has all required permissions
        """
        try:
            # Check cache first
            cache_key = f"{agent_id}:{resource_type}:{resource_identifier}"
            async with self._cache_lock:
                if cache_key in self._access_cache:
                    cached_result = self._access_cache[cache_key]
                    if required_permissions == cached_result.get("permissions"):
                        return cached_result["has_access"]
            
            # Get agent permissions
            agent_permissions = await self._get_agent_permissions(agent_id, resource_type, resource_identifier)
            
            # Check if agent has all required permissions
            has_all_permissions = all(
                perm in agent_permissions for perm in required_permissions
            )
            
            # Check if permissions are still valid (not expired)
            if has_all_permissions:
                has_all_permissions = await self._validate_permission_conditions(
                    agent_id, resource_type, resource_identifier, required_permissions
                )
            
            # Update cache
            async with self._cache_lock:
                self._access_cache[cache_key] = {
                    "has_access": has_all_permissions,
                    "permissions": required_permissions,
                    "timestamp": datetime.utcnow()
                }
            
            # Log access attempt
            await self._log_access(
                agent_id, "check_permission", "system",
                f"Permission check for {resource_type} {resource_identifier}: {'GRANTED' if has_all_permissions else 'DENIED'}"
            )
            
            # Log violation if access denied
            if not has_all_permissions:
                await self._log_violation(
                    SecurityViolationType.PERMISSION_VIOLATION,
                    SecurityLevel.MEDIUM,
                    agent_id,
                    resource_type,
                    resource_identifier,
                    f"Access denied: missing permissions {required_permissions}"
                )
            
            return has_all_permissions
            
        except Exception as e:
            logger.error(f"Permission check failed: {e}")
            return False
    
    async def get_agent_permissions(
        self,
        agent_id: str,
        resource_type: Optional[ResourceType] = None,
        resource_identifier: Optional[str] = None
    ) -> List[Permission]:
        """
        Get all permissions for an agent.
        
        Args:
            agent_id: ID of the agent
            resource_type: Filter by resource type
            resource_identifier: Filter by resource identifier
            
        Returns:
            List of permissions for the agent
        """
        try:
            permissions = self._permissions.get(agent_id, [])
            
            # Apply filters
            if resource_type:
                permissions = [p for p in permissions if p.resource_type == resource_type]
            if resource_identifier:
                permissions = [p for p in permissions if p.resource_identifier == resource_identifier]
            
            # Filter out expired and inactive permissions
            now = datetime.utcnow()
            active_permissions = [
                p for p in permissions
                if p.is_active and (p.expires_at is None or p.expires_at > now)
            ]
            
            return active_permissions
            
        except Exception as e:
            logger.error(f"Failed to get agent permissions: {e}")
            return []
    
    async def create_security_policy(
        self,
        name: str,
        description: str,
        security_level: SecurityLevel,
        rules: List[Dict[str, Any]],
        permissions_required: List[PermissionType],
        conditions: Dict[str, Any] = None
    ) -> SecurityPolicy:
        """
        Create a new security policy.
        
        Args:
            name: Policy name
            description: Policy description
            security_level: Security level for this policy
            rules: List of policy rules
            permissions_required: Permissions required by this policy
            conditions: Additional conditions
            
        Returns:
            The created security policy
        """
        try:
            policy = SecurityPolicy(
                name=name,
                description=description,
                security_level=security_level,
                rules=rules,
                permissions_required=set(permissions_required),
                conditions=conditions or {}
            )
            
            # Store policy
            await self._store_policy(policy)
            
            # Update cache
            self._policies[policy.id] = policy
            
            logger.info(f"Security policy created: {name}")
            return policy
            
        except Exception as e:
            logger.error(f"Failed to create security policy: {e}")
            raise
    
    async def enforce_policy(
        self,
        policy_id: str,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str,
        action: str
    ) -> bool:
        """
        Enforce a security policy for an action.
        
        Args:
            policy_id: ID of the policy to enforce
            agent_id: ID of the agent performing the action
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            action: Action being performed
            
        Returns:
            True if policy allows the action
        """
        try:
            policy = self._policies.get(policy_id)
            if not policy or not policy.is_active:
                logger.warning(f"Policy not found or inactive: {policy_id}")
                return False
            
            # Check if agent has required permissions
            if not await self.check_permission(
                agent_id, resource_type, resource_identifier,
                list(policy.permissions_required)
            ):
                await self._log_violation(
                    SecurityViolationType.PERMISSION_VIOLATION,
                    policy.security_level,
                    agent_id,
                    resource_type,
                    resource_identifier,
                    f"Policy {policy.name} enforcement failed: insufficient permissions"
                )
                return False
            
            # Evaluate policy rules
            for rule in policy.rules:
                if not await self._evaluate_policy_rule(rule, agent_id, resource_type, resource_identifier, action):
                    await self._log_violation(
                        SecurityViolationType.PERMISSION_VIOLATION,
                        policy.security_level,
                        agent_id,
                        resource_type,
                        resource_identifier,
                        f"Policy {policy.name} rule violation: {rule.get('name', 'unknown')}"
                    )
                    return False
            
            # Check policy conditions
            if not await self._evaluate_policy_conditions(policy.conditions, agent_id, resource_type, resource_identifier):
                await self._log_violation(
                    SecurityViolationType.PERMISSION_VIOLATION,
                    policy.security_level,
                    agent_id,
                    resource_type,
                    resource_identifier,
                    f"Policy {policy.name} conditions not met"
                )
                return False
            
            logger.info(f"Policy {policy.name} enforced successfully for {agent_id}")
            return True
            
        except Exception as e:
            logger.error(f"Policy enforcement failed: {e}")
            return False
    
    async def get_resource_permissions(
        self,
        resource_type: ResourceType,
        resource_identifier: str
    ) -> List[Permission]:
        """
        Get all permissions for a specific resource.
        
        Args:
            resource_type: Type of resource
            resource_identifier: Resource identifier
            
        Returns:
            List of permissions for the resource
        """
        try:
            resource_perms = self._resource_permissions.get(resource_type, {})
            permissions = resource_perms.get(resource_identifier, [])
            
            # Filter out expired and inactive permissions
            now = datetime.utcnow()
            active_permissions = [
                p for p in permissions
                if p.is_active and (p.expires_at is None or p.expires_at > now)
            ]
            
            return active_permissions
            
        except Exception as e:
            logger.error(f"Failed to get resource permissions: {e}")
            return []
    
    async def list_policies(self) -> List[SecurityPolicy]:
        """Get all security policies"""
        return list(self._policies.values())
    
    async def _load_policies(self):
        """Load security policies from storage"""
        try:
            for policy_file in self.policies_dir.glob("policy_*.json"):
                try:
                    with open(policy_file, 'r') as f:
                        policy_data = json.load(f)
                    
                    # Parse datetime fields
                    if policy_data.get("created_at"):
                        policy_data["created_at"] = datetime.fromisoformat(policy_data["created_at"])
                    if policy_data.get("updated_at"):
                        policy_data["updated_at"] = datetime.fromisoformat(policy_data["updated_at"])
                    
                    policy = SecurityPolicy(**policy_data)
                    self._policies[policy.id] = policy
                    
                except Exception as e:
                    logger.error(f"Failed to load policy from {policy_file}: {e}")
                    continue
            
            logger.info(f"Loaded {len(self._policies)} security policies")
            
        except Exception as e:
            logger.error(f"Failed to load policies: {e}")
    
    async def _load_permissions(self):
        """Load permissions from storage"""
        try:
            permissions_file = self.policies_dir / "permissions.json"
            
            if permissions_file.exists():
                with open(permissions_file, 'r') as f:
                    permissions_data = json.load(f)
                
                for perm_data in permissions_data:
                    try:
                        # Parse datetime fields
                        if perm_data.get("granted_at"):
                            perm_data["granted_at"] = datetime.fromisoformat(perm_data["granted_at"])
                        if perm_data.get("expires_at"):
                            perm_data["expires_at"] = datetime.fromisoformat(perm_data["expires_at"])
                        
                        permission = Permission(**perm_data)
                        
                        # Add to agent permissions
                        if permission.agent_id not in self._permissions:
                            self._permissions[permission.agent_id] = []
                        self._permissions[permission.agent_id].append(permission)
                        
                        # Add to resource permissions
                        if permission.resource_type not in self._resource_permissions:
                            self._resource_permissions[permission.resource_type] = {}
                        if permission.resource_identifier not in self._resource_permissions[permission.resource_type]:
                            self._resource_permissions[permission.resource_type][permission.resource_identifier] = []
                        self._resource_permissions[permission.resource_type][permission.resource_identifier].append(permission)
                        
                    except Exception as e:
                        logger.error(f"Failed to load permission: {e}")
                        continue
                
                logger.info(f"Loaded permissions for {len(self._permissions)} agents")
                
        except Exception as e:
            logger.error(f"Failed to load permissions: {e}")
    
    async def _store_permission(self, permission: Permission):
        """Store permission to file"""
        try:
            permissions_file = self.policies_dir / "permissions.json"
            
            # Load existing permissions
            permissions = []
            if permissions_file.exists():
                with open(permissions_file, 'r') as f:
                    permissions = json.load(f)
            
            # Add new permission
            permissions.append(permission.dict())
            
            # Save back to file
            with open(permissions_file, 'w') as f:
                json.dump(permissions, f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to store permission: {e}")
            raise
    
    async def _store_policy(self, policy: SecurityPolicy):
        """Store policy to file"""
        try:
            policy_file = self.policies_dir / f"policy_{policy.id}.json"
            
            with open(policy_file, 'w') as f:
                json.dump(policy.dict(), f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to store policy: {e}")
            raise
    
    async def _update_permission_caches(self, permission: Permission, remove: bool = False):
        """Update permission caches"""
        try:
            # Update agent permissions cache
            if permission.agent_id not in self._permissions:
                self._permissions[permission.agent_id] = []
            
            if remove:
                # Remove permission
                self._permissions[permission.agent_id] = [
                    p for p in self._permissions[permission.agent_id]
                    if p.id != permission.id
                ]
            else:
                # Add or update permission
                existing_perms = [p for p in self._permissions[permission.agent_id] if p.id != permission.id]
                existing_perms.append(permission)
                self._permissions[permission.agent_id] = existing_perms
            
            # Update resource permissions cache
            if permission.resource_type not in self._resource_permissions:
                self._resource_permissions[permission.resource_type] = {}
            if permission.resource_identifier not in self._resource_permissions[permission.resource_type]:
                self._resource_permissions[permission.resource_type][permission.resource_identifier] = []
            
            if remove:
                # Remove permission
                self._resource_permissions[permission.resource_type][permission.resource_identifier] = [
                    p for p in self._resource_permissions[permission.resource_type][permission.resource_identifier]
                    if p.id != permission.id
                ]
            else:
                # Add or update permission
                existing_perms = [
                    p for p in self._resource_permissions[permission.resource_type][permission.resource_identifier]
                    if p.id != permission.id
                ]
                existing_perms.append(permission)
                self._resource_permissions[permission.resource_type][permission.resource_identifier] = existing_perms
            
            # Clear access cache for this agent/resource combination
            cache_key = f"{permission.agent_id}:{permission.resource_type}:{permission.resource_identifier}"
            async with self._cache_lock:
                if cache_key in self._access_cache:
                    del self._access_cache[cache_key]
                    
        except Exception as e:
            logger.error(f"Failed to update permission caches: {e}")
    
    async def _get_agent_permissions(
        self,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str
    ) -> Set[PermissionType]:
        """Get all permissions for an agent on a specific resource"""
        try:
            permissions = self._permissions.get(agent_id, [])
            
            # Filter by resource
            resource_permissions = [
                p for p in permissions
                if p.resource_type == resource_type and p.resource_identifier == resource_identifier
            ]
            
            # Get all permission types
            all_permissions = set()
            for perm in resource_permissions:
                if perm.is_active and (perm.expires_at is None or perm.expires_at > datetime.utcnow()):
                    all_permissions.update(perm.permissions)
            
            return all_permissions
            
        except Exception as e:
            logger.error(f"Failed to get agent permissions: {e}")
            return set()
    
    async def _check_admin_permissions(
        self,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str
    ) -> bool:
        """Check if agent has admin permissions for a resource"""
        try:
            permissions = await self._get_agent_permissions(agent_id, resource_type, resource_identifier)
            return PermissionType.ADMIN in permissions
            
        except Exception as e:
            logger.error(f"Failed to check admin permissions: {e}")
            return False
    
    async def _validate_permission_conditions(
        self,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str,
        required_permissions: List[PermissionType]
    ) -> bool:
        """Validate additional conditions for permissions"""
        try:
            permissions = self._permissions.get(agent_id, [])
            
            # Find relevant permissions
            relevant_permissions = [
                p for p in permissions
                if p.resource_type == resource_type and p.resource_identifier == resource_identifier
                and any(perm in p.permissions for perm in required_permissions)
            ]
            
            # Check conditions for each permission
            for permission in relevant_permissions:
                if not await self._evaluate_permission_conditions(permission.conditions, agent_id, resource_type, resource_identifier):
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to validate permission conditions: {e}")
            return False
    
    async def _evaluate_permission_conditions(
        self,
        conditions: Dict[str, Any],
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str
    ) -> bool:
        """Evaluate conditions for a permission"""
        try:
            # Time-based conditions
            if "time_restrictions" in conditions:
                now = datetime.utcnow()
                time_restrictions = conditions["time_restrictions"]
                
                if "start_time" in time_restrictions:
                    start_time = datetime.fromisoformat(time_restrictions["start_time"])
                    if now < start_time:
                        return False
                
                if "end_time" in time_restrictions:
                    end_time = datetime.fromisoformat(time_restrictions["end_time"])
                    if now > end_time:
                        return False
            
            # IP-based conditions
            if "allowed_ips" in conditions:
                # Get client IP from context (this would be passed from the request)
                client_ip = conditions.get("client_ip")
                if client_ip:
                    from .ip_access_control import ip_access_control_manager
                    ip_validation = await ip_access_control_manager.validate_ip_access(
                        ip_address=client_ip,
                        agent_id=agent_id,
                        resource_type=resource_type.value,
                        resource_identifier=resource_identifier
                    )
                    if not ip_validation["allowed"]:
                        return False
            
            # Rate limiting conditions
            if "rate_limit" in conditions:
                rate_limit_config = conditions["rate_limit"]
                from .rate_limiter import rate_limiter
                
                # Check rate limit
                rate_check = await rate_limiter.check_rate_limit(
                    target_type=rate_limit_config.get("target_type", "agent"),
                    target_identifier=rate_limit_config.get("target_identifier", agent_id),
                    rate_limit_type=rate_limit_config.get("rate_limit_type", "requests_per_minute"),
                    value=rate_limit_config.get("value", 1),
                    agent_id=agent_id
                )
                
                if not rate_check["allowed"]:
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to evaluate permission conditions: {e}")
            return False
    
    async def _evaluate_policy_rule(
        self,
        rule: Dict[str, Any],
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str,
        action: str
    ) -> bool:
        """Evaluate a policy rule"""
        try:
            rule_type = rule.get("type", "unknown")
            
            if rule_type == "action_whitelist":
                allowed_actions = rule.get("actions", [])
                return action in allowed_actions
            
            elif rule_type == "action_blacklist":
                blocked_actions = rule.get("actions", [])
                return action not in blocked_actions
            
            elif rule_type == "time_restriction":
                now = datetime.utcnow()
                start_time = rule.get("start_time")
                end_time = rule.get("end_time")
                
                if start_time and now < datetime.fromisoformat(start_time):
                    return False
                if end_time and now > datetime.fromisoformat(end_time):
                    return False
                
                return True
            
            elif rule_type == "resource_pattern":
                pattern = rule.get("pattern", "")
                return bool(re.match(pattern, resource_identifier))
            
            else:
                logger.warning(f"Unknown policy rule type: {rule_type}")
                return True
            
        except Exception as e:
            logger.error(f"Failed to evaluate policy rule: {e}")
            return False
    
    async def _evaluate_policy_conditions(
        self,
        conditions: Dict[str, Any],
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str
    ) -> bool:
        """Evaluate policy conditions"""
        try:
            # Similar to permission conditions evaluation
            return await self._evaluate_permission_conditions(conditions, agent_id, resource_type, resource_identifier)
            
        except Exception as e:
            logger.error(f"Failed to evaluate policy conditions: {e}")
            return False
    
    async def _find_permission_by_id(self, permission_id: str) -> Optional[Permission]:
        """Find a permission by its ID"""
        try:
            for permissions in self._permissions.values():
                for permission in permissions:
                    if permission.id == permission_id:
                        return permission
            return None
            
        except Exception as e:
            logger.error(f"Failed to find permission by ID: {e}")
            return None
    
    async def _log_access(
        self,
        agent_id: str,
        action: str,
        performed_by: str,
        description: str
    ):
        """Log access for audit purposes"""
        try:
            log_entry = {
                "timestamp": datetime.utcnow().isoformat(),
                "agent_id": agent_id,
                "action": action,
                "performed_by": performed_by,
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
        violation_type: SecurityViolationType,
        severity: SecurityLevel,
        agent_id: str,
        resource_type: ResourceType,
        resource_identifier: str,
        description: str
    ):
        """Log a security violation"""
        try:
            violation = SecurityViolation(
                violation_type=violation_type,
                severity=severity,
                agent_id=agent_id,
                resource_type=resource_type,
                resource_identifier=resource_identifier,
                description=description,
                detected_by="access_control_manager"
            )
            
            self._violations.append(violation)
            
            # Save violation to file
            violations_file = self.policies_dir / "access_violations.json"
            
            violations = []
            if violations_file.exists():
                with open(violations_file, 'r') as f:
                    violations = json.load(f)
            
            violations.append(violation.dict())
            
            with open(violations_file, 'w') as f:
                json.dump(violations, f, indent=2, default=str)
            
            logger.warning(f"Access control violation logged: {violation_type} - {description}")
            
        except Exception as e:
            logger.error(f"Failed to log access violation: {e}")
    
    async def _permission_monitor(self):
        """Monitor permissions for expiration and cleanup"""
        while True:
            try:
                await asyncio.sleep(3600)  # Check every hour
                
                now = datetime.utcnow()
                expired_count = 0
                
                # Check for expired permissions
                for agent_id, permissions in self._permissions.items():
                    for permission in permissions:
                        if permission.expires_at and permission.expires_at < now and permission.is_active:
                            permission.is_active = False
                            expired_count += 1
                
                if expired_count > 0:
                    logger.info(f"Deactivated {expired_count} expired permissions")
                    
                    # Update storage
                    await self._save_permissions_to_storage()
                
                # Clean up old cache entries
                async with self._cache_lock:
                    cutoff = datetime.utcnow() - timedelta(hours=1)
                    expired_cache_keys = [
                        key for key, value in self._access_cache.items()
                        if value.get("timestamp", datetime.min) < cutoff
                    ]
                    
                    for key in expired_cache_keys:
                        del self._access_cache[key]
                    
                    if expired_cache_keys:
                        logger.debug(f"Cleaned up {len(expired_cache_keys)} expired cache entries")
                        
            except Exception as e:
                logger.error(f"Error in permission monitor: {e}")
    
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
    
    async def _save_permissions_to_storage(self):
        """Save all permissions to storage"""
        try:
            permissions_file = self.policies_dir / "permissions.json"
            
            all_permissions = []
            for permissions in self._permissions.values():
                all_permissions.extend([p.dict() for p in permissions])
            
            with open(permissions_file, 'w') as f:
                json.dump(all_permissions, f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to save permissions to storage: {e}")
    
    def get_access_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent access log entries"""
        return self._access_log[-limit:]
    
    def get_recent_violations(self, hours: int = 24) -> List[SecurityViolation]:
        """Get recent access control violations"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [
            v for v in self._violations
            if v.timestamp > cutoff
        ]
    
    def get_permission_summary(self) -> Dict[str, Any]:
        """Get a summary of all permissions"""
        try:
            summary = {
                "total_agents": len(self._permissions),
                "total_policies": len(self._policies),
                "active_permissions": 0,
                "expired_permissions": 0,
                "permissions_by_type": {},
                "recent_access": self.get_access_log(50)
            }
            
            for agent_id, permissions in self._permissions.items():
                for permission in permissions:
                    if permission.is_active:
                        if permission.expires_at and permission.expires_at < datetime.utcnow():
                            summary["expired_permissions"] += 1
                        else:
                            summary["active_permissions"] += 1
                    
                    # Count by resource type
                    resource_type = permission.resource_type.value
                    if resource_type not in summary["permissions_by_type"]:
                        summary["permissions_by_type"][resource_type] = 0
                    summary["permissions_by_type"][resource_type] += 1
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to get permission summary: {e}")
            return {}


# Global access control manager instance
access_control_manager = AccessControlManager() 