"""
Permission Revocation System for Orchestrator AI.

This module provides automated permission revocation based on policies,
conditions, and security events.
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any, Tuple
from pathlib import Path
from loguru import logger

from ..models.security import (
    PermissionRevocationPolicy, Permission, PermissionType, ResourceType,
    SecurityLevel, SecurityViolationType, SecurityViolation, AlertSeverity,
    SecurityAlert
)
from .access_control import AccessControlManager


class PermissionRevocationManager:
    """
    Automated permission revocation and management system.
    
    Features:
    - Policy-based permission revocation
    - Conditional revocation based on security events
    - Bulk permission revocation
    - Revocation history tracking
    - Integration with access control manager
    - Notification and escalation system
    """
    
    def __init__(self, config_dir: str = None, access_control_manager: AccessControlManager = None):
        """
        Initialize the permission revocation manager.
        
        Args:
            config_dir: Directory to store revocation policies
            access_control_manager: Instance of access control manager
        """
        self.config_dir = Path(config_dir or "orchestrator/security/permission_revocation")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Access control manager integration
        self.access_control_manager = access_control_manager or AccessControlManager()
        
        # Revocation policies
        self._revocation_policies: Dict[str, PermissionRevocationPolicy] = {}
        self._active_policies: Dict[str, PermissionRevocationPolicy] = {}
        
        # Revocation tracking
        self._revocation_history: List[Dict[str, Any]] = []
        self._pending_revocations: List[Dict[str, Any]] = []
        self._tracking_lock = asyncio.Lock()
        
        # Load existing policies
        asyncio.create_task(self._load_policies())
        
        # Start background tasks
        asyncio.create_task(self._policy_monitor())
        asyncio.create_task(self._revocation_processor())
        asyncio.create_task(self._history_cleanup())
        
        logger.info("Permission Revocation Manager initialized successfully")
    
    async def create_revocation_policy(
        self,
        name: str,
        description: str,
        revocation_conditions: Dict[str, Any],
        revocation_actions: List[Dict[str, Any]],
        notification_required: bool = True,
        approval_required: bool = False
    ) -> PermissionRevocationPolicy:
        """
        Create a new permission revocation policy.
        
        Args:
            name: Name of the policy
            description: Description of the policy
            revocation_conditions: Conditions that trigger revocation
            revocation_actions: Actions to take when revoking
            notification_required: Whether to send notifications
            approval_required: Whether approval is required
            
        Returns:
            The created revocation policy
        """
        try:
            # Validate conditions and actions
            if not revocation_conditions:
                raise ValueError("Revocation conditions must be specified")
            
            if not revocation_actions:
                raise ValueError("Revocation actions must be specified")
            
            # Create policy
            policy = PermissionRevocationPolicy(
                name=name,
                description=description,
                revocation_conditions=revocation_conditions,
                revocation_actions=revocation_actions,
                notification_required=notification_required,
                approval_required=approval_required
            )
            
            # Store policy
            self._revocation_policies[policy.id] = policy
            if policy.is_active:
                self._active_policies[policy.id] = policy
            
            # Save to storage
            await self._save_policy(policy)
            
            logger.info(f"Created permission revocation policy: {policy.name}")
            return policy
            
        except Exception as e:
            logger.error(f"Failed to create revocation policy: {e}")
            raise
    
    async def revoke_permissions(
        self,
        agent_id: str,
        permissions: List[str] = None,
        resource_type: ResourceType = None,
        resource_identifier: str = None,
        revocation_reason: str = "manual",
        revoked_by: str = "system"
    ) -> Dict[str, Any]:
        """
        Revoke permissions for an agent.
        
        Args:
            agent_id: ID of the agent whose permissions to revoke
            permissions: List of specific permission IDs to revoke
            resource_type: Type of resource to revoke permissions for
            resource_identifier: Specific resource identifier
            revocation_reason: Reason for revocation
            revoked_by: ID of the entity revoking permissions
            
        Returns:
            Revocation result
        """
        try:
            # Get current permissions
            current_permissions = await self.access_control_manager.get_agent_permissions(
                agent_id, resource_type, resource_identifier
            )
            
            if not current_permissions:
                return {
                    "success": False,
                    "reason": "no_permissions",
                    "details": {"agent_id": agent_id}
                }
            
            revoked_permissions = []
            failed_revocations = []
            
            # Filter permissions to revoke
            permissions_to_revoke = current_permissions
            if permissions:
                permissions_to_revoke = [
                    p for p in current_permissions if p.id in permissions
                ]
            
            # Revoke each permission
            for permission in permissions_to_revoke:
                try:
                    success = await self.access_control_manager.revoke_permission(
                        permission.id, revoked_by
                    )
                    
                    if success:
                        revoked_permissions.append(permission)
                        
                        # Record revocation history
                        await self._record_revocation_history(
                            permission.id, agent_id, revocation_reason, revoked_by
                        )
                    else:
                        failed_revocations.append(permission)
                        
                except Exception as e:
                    logger.error(f"Error revoking permission {permission.id}: {e}")
                    failed_revocations.append(permission)
            
            # Create revocation alert if notifications are required
            if revoked_permissions:
                await self._create_revocation_alert(
                    agent_id, revoked_permissions, revocation_reason, revoked_by
                )
            
            return {
                "success": len(revoked_permissions) > 0,
                "revoked_count": len(revoked_permissions),
                "failed_count": len(failed_revocations),
                "revoked_permissions": [p.id for p in revoked_permissions],
                "failed_permissions": [p.id for p in failed_revocations],
                "details": {
                    "agent_id": agent_id,
                    "revocation_reason": revocation_reason,
                    "revoked_by": revoked_by
                }
            }
            
        except Exception as e:
            logger.error(f"Error revoking permissions: {e}")
            return {
                "success": False,
                "reason": "revocation_error",
                "details": {"error": str(e), "agent_id": agent_id}
            }
    
    async def bulk_revoke_permissions(
        self,
        agent_ids: List[str],
        resource_type: ResourceType = None,
        resource_identifier: str = None,
        revocation_reason: str = "bulk_revocation",
        revoked_by: str = "system"
    ) -> Dict[str, Any]:
        """
        Revoke permissions for multiple agents.
        
        Args:
            agent_ids: List of agent IDs to revoke permissions for
            resource_type: Type of resource to revoke permissions for
            resource_identifier: Specific resource identifier
            revocation_reason: Reason for revocation
            revoked_by: ID of the entity revoking permissions
            
        Returns:
            Bulk revocation result
        """
        try:
            results = {
                "total_agents": len(agent_ids),
                "successful_revocations": 0,
                "failed_revocations": 0,
                "agent_results": {}
            }
            
            for agent_id in agent_ids:
                result = await self.revoke_permissions(
                    agent_id, None, resource_type, resource_identifier,
                    revocation_reason, revoked_by
                )
                
                results["agent_results"][agent_id] = result
                
                if result["success"]:
                    results["successful_revocations"] += 1
                else:
                    results["failed_revocations"] += 1
            
            return results
            
        except Exception as e:
            logger.error(f"Error in bulk permission revocation: {e}")
            return {
                "success": False,
                "reason": "bulk_revocation_error",
                "details": {"error": str(e)}
            }
    
    async def check_revocation_conditions(
        self,
        agent_id: str,
        event_type: str,
        event_data: Dict[str, Any]
    ) -> List[PermissionRevocationPolicy]:
        """
        Check if any revocation conditions are met for an agent.
        
        Args:
            agent_id: ID of the agent to check
            event_type: Type of event that occurred
            event_data: Data associated with the event
            
        Returns:
            List of policies that should be triggered
        """
        try:
            triggered_policies = []
            
            for policy in self._active_policies.values():
                if await self._evaluate_policy_conditions(policy, agent_id, event_type, event_data):
                    triggered_policies.append(policy)
            
            return triggered_policies
            
        except Exception as e:
            logger.error(f"Error checking revocation conditions: {e}")
            return []
    
    async def process_revocation_event(
        self,
        agent_id: str,
        event_type: str,
        event_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Process a revocation event and execute applicable policies.
        
        Args:
            agent_id: ID of the agent involved in the event
            event_type: Type of event that occurred
            event_data: Data associated with the event
            
        Returns:
            Event processing result
        """
        try:
            # Check for triggered policies
            triggered_policies = await self.check_revocation_conditions(
                agent_id, event_type, event_data
            )
            
            if not triggered_policies:
                return {
                    "processed": False,
                    "reason": "no_policies_triggered",
                    "details": {"agent_id": agent_id, "event_type": event_type}
                }
            
            # Process each triggered policy
            processed_policies = []
            failed_policies = []
            
            for policy in triggered_policies:
                try:
                    # Check if approval is required
                    if policy.approval_required:
                        # Add to pending revocations for approval
                        await self._add_pending_revocation(policy, agent_id, event_data)
                        processed_policies.append(policy.id)
                    else:
                        # Execute revocation immediately
                        result = await self._execute_policy_actions(policy, agent_id, event_data)
                        if result["success"]:
                            processed_policies.append(policy.id)
                        else:
                            failed_policies.append(policy.id)
                            
                except Exception as e:
                    logger.error(f"Error processing policy {policy.id}: {e}")
                    failed_policies.append(policy.id)
            
            return {
                "processed": len(processed_policies) > 0,
                "triggered_policies": len(triggered_policies),
                "processed_policies": processed_policies,
                "failed_policies": failed_policies,
                "pending_approvals": len([p for p in triggered_policies if p.approval_required]),
                "details": {
                    "agent_id": agent_id,
                    "event_type": event_type,
                    "policies": [p.name for p in triggered_policies]
                }
            }
            
        except Exception as e:
            logger.error(f"Error processing revocation event: {e}")
            return {
                "processed": False,
                "reason": "processing_error",
                "details": {"error": str(e)}
            }
    
    async def approve_pending_revocation(
        self,
        revocation_id: str,
        approved_by: str,
        approved: bool = True
    ) -> Dict[str, Any]:
        """
        Approve or reject a pending revocation.
        
        Args:
            revocation_id: ID of the pending revocation
            approved_by: ID of the entity approving/rejecting
            approved: Whether the revocation is approved
            
        Returns:
            Approval result
        """
        try:
            async with self._tracking_lock:
                pending_revocation = None
                for pr in self._pending_revocations:
                    if pr["id"] == revocation_id:
                        pending_revocation = pr
                        break
                
                if not pending_revocation:
                    return {
                        "success": False,
                        "reason": "revocation_not_found",
                        "details": {"revocation_id": revocation_id}
                    }
                
                if approved:
                    # Execute the revocation
                    result = await self._execute_policy_actions(
                        pending_revocation["policy"],
                        pending_revocation["agent_id"],
                        pending_revocation["event_data"]
                    )
                    
                    # Remove from pending
                    self._pending_revocations.remove(pending_revocation)
                    
                    return {
                        "success": result["success"],
                        "reason": "approved_and_executed",
                        "details": {
                            "revocation_id": revocation_id,
                            "approved_by": approved_by,
                            "execution_result": result
                        }
                    }
                else:
                    # Remove from pending without execution
                    self._pending_revocations.remove(pending_revocation)
                    
                    return {
                        "success": True,
                        "reason": "rejected",
                        "details": {
                            "revocation_id": revocation_id,
                            "rejected_by": approved_by
                        }
                    }
            
        except Exception as e:
            logger.error(f"Error approving pending revocation: {e}")
            return {
                "success": False,
                "reason": "approval_error",
                "details": {"error": str(e)}
            }
    
    async def get_pending_revocations(self) -> List[Dict[str, Any]]:
        """
        Get list of pending revocations requiring approval.
        
        Returns:
            List of pending revocations
        """
        async with self._tracking_lock:
            return self._pending_revocations.copy()
    
    async def get_revocation_history(
        self,
        days: int = 30,
        agent_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get permission revocation history.
        
        Args:
            days: Number of days to look back
            agent_id: Filter by agent ID
            
        Returns:
            List of revocation history entries
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=days)
            
            async with self._tracking_lock:
                history = [
                    entry for entry in self._revocation_history
                    if entry["timestamp"] >= cutoff_time
                ]
                
                if agent_id:
                    history = [entry for entry in history if entry["agent_id"] == agent_id]
                
                return history
                
        except Exception as e:
            logger.error(f"Error getting revocation history: {e}")
            return []
    
    async def _evaluate_policy_conditions(
        self,
        policy: PermissionRevocationPolicy,
        agent_id: str,
        event_type: str,
        event_data: Dict[str, Any]
    ) -> bool:
        """Evaluate if a policy's conditions are met"""
        try:
            conditions = policy.revocation_conditions
            
            # Check event type
            if "event_type" in conditions and conditions["event_type"] != event_type:
                return False
            
            # Check agent conditions
            if "agent_id" in conditions:
                if isinstance(conditions["agent_id"], list):
                    if agent_id not in conditions["agent_id"]:
                        return False
                elif conditions["agent_id"] != agent_id:
                    return False
            
            # Check event data conditions
            if "event_data" in conditions:
                for key, value in conditions["event_data"].items():
                    if key not in event_data or event_data[key] != value:
                        return False
            
            # Check time-based conditions
            if "time_window" in conditions:
                time_window = conditions["time_window"]
                current_time = datetime.utcnow()
                
                # Check if current time is within the specified window
                if "start_time" in time_window:
                    start_time = datetime.fromisoformat(time_window["start_time"])
                    if current_time < start_time:
                        return False
                
                if "end_time" in time_window:
                    end_time = datetime.fromisoformat(time_window["end_time"])
                    if current_time > end_time:
                        return False
                
                # Check day of week restrictions
                if "allowed_days" in time_window:
                    current_day = current_time.strftime("%A").lower()
                    if current_day not in time_window["allowed_days"]:
                        return False
                
                # Check hour restrictions
                if "allowed_hours" in time_window:
                    current_hour = current_time.hour
                    if current_hour not in time_window["allowed_hours"]:
                        return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error evaluating policy conditions: {e}")
            return False
    
    async def _execute_policy_actions(
        self,
        policy: PermissionRevocationPolicy,
        agent_id: str,
        event_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute the actions specified in a policy"""
        try:
            results = []
            
            for action in policy.revocation_actions:
                action_type = action.get("type")
                
                if action_type == "revoke_all_permissions":
                    result = await self.revoke_permissions(
                        agent_id, revocation_reason=f"policy_{policy.id}"
                    )
                    results.append({"action": action_type, "result": result})
                
                elif action_type == "revoke_resource_permissions":
                    resource_type = action.get("resource_type")
                    resource_identifier = action.get("resource_identifier")
                    result = await self.revoke_permissions(
                        agent_id, resource_type=resource_type,
                        resource_identifier=resource_identifier,
                        revocation_reason=f"policy_{policy.id}"
                    )
                    results.append({"action": action_type, "result": result})
                
                elif action_type == "revoke_permission_types":
                    permission_types = action.get("permission_types", [])
                    result = await self._revoke_permission_types(
                        agent_id=agent_id,
                        permission_types=permission_types,
                        revocation_reason=f"policy_{policy.id}"
                    )
                    results.append({"action": action_type, "result": result})
                
                elif action_type == "create_alert":
                    await self._create_revocation_alert(
                        agent_id, [], f"Policy {policy.name} triggered", "system"
                    )
                    results.append({"action": action_type, "result": {"success": True}})
            
            return {
                "success": len(results) > 0,
                "actions_executed": len(results),
                "results": results
            }
            
        except Exception as e:
            logger.error(f"Error executing policy actions: {e}")
            return {
                "success": False,
                "reason": "execution_error",
                "details": {"error": str(e)}
            }
    
    async def _add_pending_revocation(
        self,
        policy: PermissionRevocationPolicy,
        agent_id: str,
        event_data: Dict[str, Any]
    ):
        """Add a revocation to the pending list for approval"""
        try:
            pending_revocation = {
                "id": f"pending_{datetime.utcnow().timestamp()}",
                "policy": policy,
                "agent_id": agent_id,
                "event_data": event_data,
                "created_at": datetime.utcnow(),
                "status": "pending"
            }
            
            async with self._tracking_lock:
                self._pending_revocations.append(pending_revocation)
            
        except Exception as e:
            logger.error(f"Error adding pending revocation: {e}")
    
    async def _record_revocation_history(
        self,
        permission_id: str,
        agent_id: str,
        revocation_reason: str,
        revoked_by: str
    ):
        """Record a permission revocation in history"""
        try:
            history_entry = {
                "permission_id": permission_id,
                "agent_id": agent_id,
                "revocation_reason": revocation_reason,
                "revoked_by": revoked_by,
                "timestamp": datetime.utcnow()
            }
            
            async with self._tracking_lock:
                self._revocation_history.append(history_entry)
            
        except Exception as e:
            logger.error(f"Error recording revocation history: {e}")
    
    async def _create_revocation_alert(
        self,
        agent_id: str,
        revoked_permissions: List[Permission],
        revocation_reason: str,
        revoked_by: str
    ):
        """Create a revocation alert"""
        try:
            alert = SecurityAlert(
                title=f"Permission Revocation: {agent_id}",
                description=f"Permissions revoked for agent {agent_id}: {revocation_reason}",
                severity=AlertSeverity.WARNING,
                alert_type="permission_revocation",
                source_id=agent_id,
                source_type="agent",
                details={
                    "agent_id": agent_id,
                    "revoked_permissions": [p.id for p in revoked_permissions],
                    "revocation_reason": revocation_reason,
                    "revoked_by": revoked_by
                }
            )
            
            logger.warning(f"Permission revocation alert: {agent_id} - {revocation_reason}")
            
        except Exception as e:
            logger.error(f"Error creating revocation alert: {e}")
    
    async def _revoke_permission_types(
        self,
        agent_id: str,
        permission_types: List[str],
        revocation_reason: str
    ) -> Dict[str, Any]:
        """
        Revoke specific permission types from an agent.
        
        Args:
            agent_id: ID of the agent
            permission_types: List of permission types to revoke
            revocation_reason: Reason for revocation
            
        Returns:
            Revocation result
        """
        try:
            if not self.access_control_manager:
                return {
                    "success": False,
                    "reason": "access_control_manager_not_available",
                    "details": {"agent_id": agent_id}
                }
            
            # Get current permissions for the agent
            current_permissions = await self.access_control_manager.get_agent_permissions(agent_id)
            
            revoked_permissions = []
            failed_revocations = []
            
            for permission in current_permissions:
                # Check if any of the agent's permissions match the types to revoke
                for perm_type in permission.permissions:
                    if perm_type.value in permission_types:
                        # Revoke this permission
                        revoke_result = await self.access_control_manager.revoke_permission(
                            permission_id=permission.id,
                            revoked_by="system"
                        )
                        
                        if revoke_result:
                            revoked_permissions.append({
                                "permission_id": permission.id,
                                "permission_type": perm_type.value,
                                "resource_type": permission.resource_type.value,
                                "resource_identifier": permission.resource_identifier
                            })
                            
                            # Record in history
                            await self._record_revocation_history(
                                permission_id=permission.id,
                                agent_id=agent_id,
                                revocation_reason=revocation_reason,
                                revoked_by="system"
                            )
                        else:
                            failed_revocations.append({
                                "permission_id": permission.id,
                                "permission_type": perm_type.value,
                                "reason": "revocation_failed"
                            })
            
            return {
                "success": len(revoked_permissions) > 0,
                "revoked_permissions": revoked_permissions,
                "failed_revocations": failed_revocations,
                "total_revoked": len(revoked_permissions),
                "total_failed": len(failed_revocations),
                "details": {
                    "agent_id": agent_id,
                    "permission_types": permission_types,
                    "revocation_reason": revocation_reason
                }
            }
            
        except Exception as e:
            logger.error(f"Error revoking permission types: {e}")
            return {
                "success": False,
                "reason": "revocation_error",
                "details": {"error": str(e), "agent_id": agent_id}
            }
    
    async def _policy_monitor(self):
        """Monitor for policy-triggering events"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                
                # Monitor for time-based policy triggers
                for policy in self._active_policies.values():
                    if "time_based" in policy.revocation_conditions:
                        await self._check_time_based_policy(policy)
                
                # Monitor for inactivity-based policy triggers
                for policy in self._active_policies.values():
                    if "inactivity_threshold" in policy.revocation_conditions:
                        await self._check_inactivity_policy(policy)
                
                # Monitor for violation-based policy triggers
                for policy in self._active_policies.values():
                    if "violation_threshold" in policy.revocation_conditions:
                        await self._check_violation_policy(policy)
                
            except Exception as e:
                logger.error(f"Error in policy monitor: {e}")
    
    async def _check_time_based_policy(self, policy: PermissionRevocationPolicy):
        """Check time-based policy conditions"""
        try:
            time_conditions = policy.revocation_conditions.get("time_based", {})
            current_time = datetime.utcnow()
            
            # Check for time window violations
            if "time_window" in time_conditions:
                time_window = time_conditions["time_window"]
                
                # Check if current time is outside allowed window
                if "start_time" in time_window and "end_time" in time_window:
                    start_time = datetime.fromisoformat(time_window["start_time"])
                    end_time = datetime.fromisoformat(time_window["end_time"])
                    
                    if current_time < start_time or current_time > end_time:
                        # Trigger policy for all agents
                        await self._trigger_policy_for_all_agents(policy, "time_window_violation")
            
        except Exception as e:
            logger.error(f"Error checking time-based policy: {e}")
    
    async def _check_inactivity_policy(self, policy: PermissionRevocationPolicy):
        """Check inactivity-based policy conditions"""
        try:
            inactivity_conditions = policy.revocation_conditions.get("inactivity_threshold", {})
            threshold_hours = inactivity_conditions.get("hours", 24)
            
            # Get all agents and check their last activity
            # This would require integration with activity tracking
            # For now, we'll implement a placeholder
            
            logger.debug(f"Checking inactivity policy: {policy.name} (threshold: {threshold_hours} hours)")
            
        except Exception as e:
            logger.error(f"Error checking inactivity policy: {e}")
    
    async def _check_violation_policy(self, policy: PermissionRevocationPolicy):
        """Check violation-based policy conditions"""
        try:
            violation_conditions = policy.revocation_conditions.get("violation_threshold", {})
            threshold_count = violation_conditions.get("count", 5)
            time_window_hours = violation_conditions.get("time_window_hours", 24)
            
            # Get recent violations for all agents
            # This would require integration with violation tracking
            # For now, we'll implement a placeholder
            
            logger.debug(f"Checking violation policy: {policy.name} (threshold: {threshold_count} violations)")
            
        except Exception as e:
            logger.error(f"Error checking violation policy: {e}")
    
    async def _trigger_policy_for_all_agents(self, policy: PermissionRevocationPolicy, trigger_reason: str):
        """Trigger a policy for all agents"""
        try:
            # Get all agents (this would require integration with agent management)
            # For now, we'll implement a placeholder
            
            logger.info(f"Triggering policy {policy.name} for all agents due to: {trigger_reason}")
            
            # Execute policy actions
            await self._execute_policy_actions(policy, "all_agents", {"trigger_reason": trigger_reason})
            
        except Exception as e:
            logger.error(f"Error triggering policy for all agents: {e}")
    
    async def _revocation_processor(self):
        """Process pending revocations and cleanup"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                async with self._tracking_lock:
                    # Clean up old pending revocations (older than 24 hours)
                    cutoff_time = datetime.utcnow() - timedelta(hours=24)
                    self._pending_revocations = [
                        pr for pr in self._pending_revocations
                        if pr["created_at"] >= cutoff_time
                    ]
                
            except Exception as e:
                logger.error(f"Error in revocation processor: {e}")
    
    async def _history_cleanup(self):
        """Clean up old revocation history"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                async with self._tracking_lock:
                    # Keep only last 90 days of history
                    cutoff_time = datetime.utcnow() - timedelta(days=90)
                    self._revocation_history = [
                        entry for entry in self._revocation_history
                        if entry["timestamp"] >= cutoff_time
                    ]
                
            except Exception as e:
                logger.error(f"Error in history cleanup: {e}")
    
    async def _load_policies(self):
        """Load revocation policies from storage"""
        try:
            for policy_file in self.config_dir.glob("*.json"):
                try:
                    with open(policy_file, 'r') as f:
                        data = json.load(f)
                    
                    policy = PermissionRevocationPolicy(**data)
                    self._revocation_policies[policy.id] = policy
                    
                    if policy.is_active:
                        self._active_policies[policy.id] = policy
                    
                except Exception as e:
                    logger.error(f"Error loading policy {policy_file}: {e}")
            
            logger.info(f"Loaded {len(self._revocation_policies)} revocation policies")
            
        except Exception as e:
            logger.error(f"Error loading policies: {e}")
    
    async def _save_policy(self, policy: PermissionRevocationPolicy):
        """Save policy to storage"""
        try:
            policy_file = self.config_dir / f"{policy.id}.json"
            with open(policy_file, 'w') as f:
                json.dump(policy.dict(), f, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Error saving policy: {e}")


# Global instance
permission_revocation_manager = PermissionRevocationManager() 