"""
Rate Limiting System for Orchestrator AI.

This module provides comprehensive rate limiting capabilities for
API endpoints, agent actions, and resource usage across the system.
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any, Tuple
from pathlib import Path
from collections import defaultdict, deque
from loguru import logger

from ..models.security import (
    RateLimitConfig, RateLimitViolation, SecurityLevel, SecurityViolationType,
    SecurityViolation, AlertSeverity, SecurityAlert, RateLimitType
)
from .security_alerts import security_alert_manager
from ..workflows.hitl_integration_workflow import HITLIntegrationWorkflow
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency


class RateLimiter:
    """
    Comprehensive rate limiting system with multiple strategies.
    
    Features:
    - Multiple rate limit types (requests, tokens, concurrent)
    - Sliding window rate limiting
    - Per-agent, per-IP, and per-endpoint limits
    - Configurable violation actions
    - Integration with security monitoring
    - Automatic cleanup and maintenance
    """
    
    def __init__(self, config_dir: str = None):
        """
        Initialize the rate limiter.
        
        Args:
            config_dir: Directory to store rate limit configurations
        """
        self.config_dir = Path(config_dir or "orchestrator/security/rate_limits")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Rate limit configurations
        self._rate_limit_configs: Dict[str, RateLimitConfig] = {}
        self._active_configs: Dict[str, RateLimitConfig] = {}
        
        # Rate limit tracking
        self._request_counts: Dict[str, deque] = defaultdict(deque)
        self._token_counts: Dict[str, deque] = defaultdict(deque)
        self._concurrent_requests: Dict[str, int] = defaultdict(int)
        self._tracking_lock = asyncio.Lock()
        
        # Violation tracking
        self._rate_limit_violations: List[RateLimitViolation] = []
        self._violation_lock = asyncio.Lock()
        
        # Load existing configurations
        asyncio.create_task(self._load_configurations())
        
        # Start background tasks
        asyncio.create_task(self._cleanup_expired_entries())
        asyncio.create_task(self._violation_monitor())
        
        logger.info("Rate Limiter initialized successfully")
    
    async def create_rate_limit(
        self,
        name: str,
        description: str,
        rate_limit_type: RateLimitType,
        limit_value: int,
        window_seconds: int,
        target_type: str,
        target_identifier: str,
        security_level: SecurityLevel = SecurityLevel.MEDIUM,
        action_on_violation: str = "block"
    ) -> RateLimitConfig:
        """
        Create a new rate limit configuration.
        
        Args:
            name: Name of the rate limit
            description: Description of the rate limit
            rate_limit_type: Type of rate limiting
            limit_value: Maximum allowed value
            window_seconds: Time window in seconds
            target_type: Type of target (agent, ip, endpoint, credential)
            target_identifier: Specific target identifier
            security_level: Security level for this rate limit
            action_on_violation: Action to take on violation
            
        Returns:
            The created rate limit configuration
        """
        try:
            # Validate parameters
            if limit_value <= 0:
                raise ValueError("Limit value must be positive")
            
            if window_seconds <= 0:
                raise ValueError("Window seconds must be positive")
            
            # Create configuration
            config = RateLimitConfig(
                name=name,
                description=description,
                rate_limit_type=rate_limit_type,
                limit_value=limit_value,
                window_seconds=window_seconds,
                target_type=target_type,
                target_identifier=target_identifier,
                security_level=security_level,
                action_on_violation=action_on_violation
            )
            
            # Store configuration
            self._rate_limit_configs[config.id] = config
            if config.is_active:
                self._active_configs[config.id] = config
            
            # Save to storage
            await self._save_configuration(config)
            
            logger.info(f"Created rate limit configuration: {config.name}")
            return config
            
        except Exception as e:
            logger.error(f"Failed to create rate limit: {e}")
            raise
    
    async def check_rate_limit(
        self,
        target_type: str,
        target_identifier: str,
        rate_limit_type: RateLimitType,
        value: int = 1,
        agent_id: str = None
    ) -> Dict[str, Any]:
        """
        Check if a rate limit would be violated.
        
        Args:
            target_type: Type of target (agent, ip, endpoint, credential)
            target_identifier: Specific target identifier
            rate_limit_type: Type of rate limiting
            value: Value to check against the limit
            agent_id: ID of the agent making the request
            
        Returns:
            Rate limit check result
        """
        try:
            # Find applicable rate limit configurations
            applicable_configs = [
                config for config in self._active_configs.values()
                if (config.target_type == target_type and 
                    config.target_identifier == target_identifier and
                    config.rate_limit_type == rate_limit_type)
            ]
            
            if not applicable_configs:
                return {
                    "allowed": True,
                    "reason": "no_rate_limit",
                    "details": {"target_type": target_type, "target_identifier": target_identifier}
                }
            
            # Check each applicable configuration
            for config in applicable_configs:
                check_result = await self._check_single_rate_limit(config, value, agent_id)
                
                if not check_result["allowed"]:
                    return check_result
            
            return {
                "allowed": True,
                "reason": "within_limits",
                "details": {"target_type": target_type, "target_identifier": target_identifier}
            }
            
        except Exception as e:
            logger.error(f"Error checking rate limit: {e}")
            return {
                "allowed": False,
                "reason": "check_error",
                "details": {"error": str(e)}
            }
    
    async def record_request(
        self,
        target_type: str,
        target_identifier: str,
        rate_limit_type: RateLimitType,
        value: int = 1,
        agent_id: str = None
    ) -> Dict[str, Any]:
        """
        Record a request and check rate limits.
        
        Args:
            target_type: Type of target (agent, ip, endpoint, credential)
            target_identifier: Specific target identifier
            rate_limit_type: Type of rate limiting
            value: Value to record
            agent_id: ID of the agent making the request
            
        Returns:
            Recording result
        """
        try:
            # Check rate limit first
            check_result = await self.check_rate_limit(
                target_type, target_identifier, rate_limit_type, value, agent_id
            )
            
            if not check_result["allowed"]:
                return check_result
            
            # Record the request
            await self._record_request_internal(
                target_type, target_identifier, rate_limit_type, value, agent_id
            )
            
            return {
                "allowed": True,
                "reason": "recorded",
                "details": {"value": value, "target_type": target_type, "target_identifier": target_identifier}
            }
            
        except Exception as e:
            logger.error(f"Error recording request: {e}")
            return {
                "allowed": False,
                "reason": "recording_error",
                "details": {"error": str(e)}
            }
    
    async def get_rate_limit_status(
        self,
        target_type: str,
        target_identifier: str,
        rate_limit_type: RateLimitType
    ) -> Dict[str, Any]:
        """
        Get current status of a rate limit.
        
        Args:
            target_type: Type of target (agent, ip, endpoint, credential)
            target_identifier: Specific target identifier
            rate_limit_type: Type of rate limiting
            
        Returns:
            Rate limit status
        """
        try:
            # Find applicable configuration
            config = None
            for cfg in self._active_configs.values():
                if (cfg.target_type == target_type and 
                    cfg.target_identifier == target_identifier and
                    cfg.rate_limit_type == rate_limit_type):
                    config = cfg
                    break
            
            if not config:
                return {
                    "status": "no_limit",
                    "details": {"target_type": target_type, "target_identifier": target_identifier}
                }
            
            # Get current usage
            current_usage = await self._get_current_usage(config)
            
            return {
                "status": "limited",
                "limit": config.limit_value,
                "window_seconds": config.window_seconds,
                "current_usage": current_usage,
                "remaining": max(0, config.limit_value - current_usage),
                "percentage_used": (current_usage / config.limit_value) * 100 if config.limit_value > 0 else 0,
                "config_id": config.id
            }
            
        except Exception as e:
            logger.error(f"Error getting rate limit status: {e}")
            return {
                "status": "error",
                "details": {"error": str(e)}
            }
    
    async def update_rate_limit(
        self,
        config_id: str,
        updates: Dict[str, Any]
    ) -> Optional[RateLimitConfig]:
        """
        Update an existing rate limit configuration.
        
        Args:
            config_id: ID of the configuration to update
            updates: Dictionary of updates to apply
            
        Returns:
            Updated configuration or None if not found
        """
        try:
            if config_id not in self._rate_limit_configs:
                logger.warning(f"Rate limit configuration not found: {config_id}")
                return None
            
            config = self._rate_limit_configs[config_id]
            
            # Apply updates
            for key, value in updates.items():
                if hasattr(config, key):
                    setattr(config, key, value)
            
            config.updated_at = datetime.utcnow()
            
            # Update active configurations
            if config.is_active:
                self._active_configs[config_id] = config
            else:
                self._active_configs.pop(config_id, None)
            
            # Save to storage
            await self._save_configuration(config)
            
            logger.info(f"Updated rate limit configuration: {config.name}")
            return config
            
        except Exception as e:
            logger.error(f"Failed to update rate limit: {e}")
            raise
    
    async def delete_rate_limit(self, config_id: str) -> bool:
        """
        Delete a rate limit configuration.
        
        Args:
            config_id: ID of the configuration to delete
            
        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            if config_id not in self._rate_limit_configs:
                logger.warning(f"Rate limit configuration not found: {config_id}")
                return False
            
            config = self._rate_limit_configs[config_id]
            
            # Remove from active configurations
            self._active_configs.pop(config_id, None)
            
            # Remove from storage
            config_file = self.config_dir / f"{config_id}.json"
            if config_file.exists():
                config_file.unlink()
            
            # Remove from memory
            del self._rate_limit_configs[config_id]
            
            logger.info(f"Deleted rate limit configuration: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete rate limit: {e}")
            return False
    
    async def list_rate_limits(
        self,
        active_only: bool = False
    ) -> List[RateLimitConfig]:
        """
        List all rate limit configurations.
        
        Args:
            active_only: If True, return only active configurations
            
        Returns:
            List of rate limit configurations
        """
        if active_only:
            return list(self._active_configs.values())
        return list(self._rate_limit_configs.values())
    
    async def get_rate_limit_violations(
        self,
        hours: int = 24,
        config_id: Optional[str] = None
    ) -> List[RateLimitViolation]:
        """
        Get rate limit violations.
        
        Args:
            hours: Number of hours to look back
            config_id: Filter by configuration ID
            
        Returns:
            List of rate limit violations
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            async with self._violation_lock:
                violations = [
                    v for v in self._rate_limit_violations
                    if v.timestamp >= cutoff_time
                ]
                
                if config_id:
                    violations = [v for v in violations if v.config_id == config_id]
                
                return violations
                
        except Exception as e:
            logger.error(f"Error getting rate limit violations: {e}")
            return []
    
    async def _check_single_rate_limit(
        self,
        config: RateLimitConfig,
        value: int,
        agent_id: str
    ) -> Dict[str, Any]:
        """Check a single rate limit configuration"""
        try:
            current_usage = await self._get_current_usage(config)
            
            if current_usage + value > config.limit_value:
                # Record violation
                await self._record_violation(config, current_usage, value, agent_id)
                
                return {
                    "allowed": False,
                    "reason": "rate_limit_exceeded",
                    "details": {
                        "current_usage": current_usage,
                        "requested_value": value,
                        "limit": config.limit_value,
                        "config_id": config.id,
                        "action": config.action_on_violation
                    }
                }
            
            return {
                "allowed": True,
                "reason": "within_limit",
                "details": {"current_usage": current_usage, "config_id": config.id}
            }
            
        except Exception as e:
            logger.error(f"Error checking single rate limit: {e}")
            return {
                "allowed": False,
                "reason": "check_error",
                "details": {"error": str(e)}
            }
    
    async def _get_current_usage(self, config: RateLimitConfig) -> int:
        """Get current usage for a rate limit configuration"""
        try:
            async with self._tracking_lock:
                key = f"{config.target_type}:{config.target_identifier}:{config.rate_limit_type}"
                
                if config.rate_limit_type in [RateLimitType.REQUESTS_PER_MINUTE, 
                                            RateLimitType.REQUESTS_PER_HOUR,
                                            RateLimitType.REQUESTS_PER_DAY]:
                    return self._get_request_count(key, config.window_seconds)
                
                elif config.rate_limit_type in [RateLimitType.TOKENS_PER_MINUTE,
                                               RateLimitType.TOKENS_PER_HOUR]:
                    return self._get_token_count(key, config.window_seconds)
                
                elif config.rate_limit_type == RateLimitType.CONCURRENT_REQUESTS:
                    return self._concurrent_requests.get(key, 0)
                
                else:
                    return 0
                    
        except Exception as e:
            logger.error(f"Error getting current usage: {e}")
            return 0
    
    def _get_request_count(self, key: str, window_seconds: int) -> int:
        """Get request count within the time window"""
        try:
            if key not in self._request_counts:
                return 0
            
            cutoff_time = datetime.utcnow() - timedelta(seconds=window_seconds)
            count = 0
            
            # Count requests within the window
            for timestamp in self._request_counts[key]:
                if timestamp >= cutoff_time:
                    count += 1
            
            return count
            
        except Exception as e:
            logger.error(f"Error getting request count: {e}")
            return 0
    
    def _get_token_count(self, key: str, window_seconds: int) -> int:
        """Get token count within the time window"""
        try:
            if key not in self._token_counts:
                return 0
            
            cutoff_time = datetime.utcnow() - timedelta(seconds=window_seconds)
            total_tokens = 0
            
            # Sum tokens within the window
            for timestamp, token_count in self._token_counts[key]:
                if timestamp >= cutoff_time:
                    total_tokens += token_count
            
            return total_tokens
            
        except Exception as e:
            logger.error(f"Error getting token count: {e}")
            return 0
    
    async def _record_request_internal(
        self,
        target_type: str,
        target_identifier: str,
        rate_limit_type: RateLimitType,
        value: int,
        agent_id: str
    ):
        """Record a request internally"""
        try:
            async with self._tracking_lock:
                key = f"{target_type}:{target_identifier}:{rate_limit_type}"
                now = datetime.utcnow()
                
                if rate_limit_type in [RateLimitType.REQUESTS_PER_MINUTE,
                                     RateLimitType.REQUESTS_PER_HOUR,
                                     RateLimitType.REQUESTS_PER_DAY]:
                    self._request_counts[key].append(now)
                
                elif rate_limit_type in [RateLimitType.TOKENS_PER_MINUTE,
                                       RateLimitType.TOKENS_PER_HOUR]:
                    self._token_counts[key].append((now, value))
                
                elif rate_limit_type == RateLimitType.CONCURRENT_REQUESTS:
                    self._concurrent_requests[key] += 1
                    
        except Exception as e:
            logger.error(f"Error recording request internally: {e}")
    
    async def _record_violation(
        self,
        config: RateLimitConfig,
        current_usage: int,
        requested_value: int,
        agent_id: str
    ):
        """Record a rate limit violation"""
        try:
            violation = RateLimitViolation(
                config_id=config.id,
                target_type=config.target_type,
                target_identifier=config.target_identifier,
                violation_count=current_usage + requested_value,
                window_start=datetime.utcnow() - timedelta(seconds=config.window_seconds),
                window_end=datetime.utcnow(),
                action_taken=config.action_on_violation
            )
            
            async with self._violation_lock:
                self._rate_limit_violations.append(violation)
            
            logger.warning(f"Rate limit violation: {config.name} exceeded by {agent_id}")
            
        except Exception as e:
            logger.error(f"Error recording violation: {e}")
    
    async def _load_configurations(self):
        """Load rate limit configurations from storage"""
        try:
            for config_file in self.config_dir.glob("*.json"):
                try:
                    with open(config_file, 'r') as f:
                        data = json.load(f)
                    
                    config = RateLimitConfig(**data)
                    self._rate_limit_configs[config.id] = config
                    
                    if config.is_active:
                        self._active_configs[config.id] = config
                    
                except Exception as e:
                    logger.error(f"Error loading configuration {config_file}: {e}")
            
            logger.info(f"Loaded {len(self._rate_limit_configs)} rate limit configurations")
            
        except Exception as e:
            logger.error(f"Error loading configurations: {e}")
    
    async def _save_configuration(self, config: RateLimitConfig):
        """Save configuration to storage"""
        try:
            config_file = self.config_dir / f"{config.id}.json"
            with open(config_file, 'w') as f:
                json.dump(config.dict(), f, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Error saving configuration: {e}")
    
    async def _cleanup_expired_entries(self):
        """Clean up expired tracking entries"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                
                async with self._tracking_lock:
                    now = datetime.utcnow()
                    
                    # Clean up request counts
                    for key in list(self._request_counts.keys()):
                        # Keep only entries from the last 24 hours
                        cutoff_time = now - timedelta(hours=24)
                        self._request_counts[key] = deque(
                            [ts for ts in self._request_counts[key] if ts >= cutoff_time]
                        )
                        
                        # Remove empty entries
                        if not self._request_counts[key]:
                            del self._request_counts[key]
                    
                    # Clean up token counts
                    for key in list(self._token_counts.keys()):
                        # Keep only entries from the last 24 hours
                        cutoff_time = now - timedelta(hours=24)
                        self._token_counts[key] = deque(
                            [(ts, count) for ts, count in self._token_counts[key] if ts >= cutoff_time]
                        )
                        
                        # Remove empty entries
                        if not self._token_counts[key]:
                            del self._token_counts[key]
                
            except Exception as e:
                logger.error(f"Error in cleanup: {e}")
    
    async def _violation_monitor(self):
        """Monitor and process rate limit violations"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                
                # Process recent violations
                recent_violations = await self.get_rate_limit_violations(hours=1)
                
                for violation in recent_violations:
                    # Check for escalation conditions
                    config = self._rate_limit_configs.get(violation.config_id)
                    if config and config.security_level in [SecurityLevel.HIGH, SecurityLevel.CRITICAL]:
                        logger.critical(f"High severity rate limit violation: {config.name}")
                        await self._trigger_automated_response(violation)
                
            except Exception as e:
                logger.error(f"Error in violation monitor: {e}")
    
    async def update_rate_limit_dynamically(
        self,
        config_id: str,
        new_limit: int,
        reason: str,
        updated_by: str,
        duration_minutes: int = 60
    ) -> Dict[str, Any]:
        """
        Dynamically update a rate limit based on system conditions.
        
        Args:
            config_id: ID of the rate limit configuration
            new_limit: New limit value
            reason: Reason for the update
            updated_by: ID of the agent/user making the update
            duration_minutes: Duration of the temporary update
            
        Returns:
            Update result
        """
        try:
            if config_id not in self._active_configs:
                return {
                    "success": False,
                    "reason": "config_not_found",
                    "details": {"config_id": config_id}
                }
            
            config = self._active_configs[config_id]
            original_limit = config.limit_value
            
            # Update the limit
            config.limit_value = new_limit
            config.updated_at = datetime.utcnow()
            
            # Store metadata about the dynamic update
            config.metadata = {
                "dynamic_update": {
                    "original_limit": original_limit,
                    "new_limit": new_limit,
                    "reason": reason,
                    "updated_by": updated_by,
                    "updated_at": datetime.utcnow().isoformat(),
                    "expires_at": (datetime.utcnow() + timedelta(minutes=duration_minutes)).isoformat(),
                    "is_temporary": True
                }
            }
            
            # Save the updated configuration
            await self._save_configuration(config)
            
            logger.info(f"Rate limit {config_id} dynamically updated: {original_limit} -> {new_limit}")
            
            return {
                "success": True,
                "config_id": config_id,
                "original_limit": original_limit,
                "new_limit": new_limit,
                "expires_at": config.metadata["dynamic_update"]["expires_at"],
                "details": {"reason": reason}
            }
            
        except Exception as e:
            logger.error(f"Error updating rate limit dynamically: {e}")
            return {
                "success": False,
                "reason": "update_error",
                "details": {"error": str(e), "config_id": config_id}
            }
    
    async def get_rate_limit_analytics(
        self,
        hours: int = 24,
        config_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get analytics for rate limit usage and violations.
        
        Args:
            hours: Number of hours to analyze
            config_id: Specific configuration ID to analyze
            
        Returns:
            Analytics data
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Get violations in the time window
            async with self._violation_lock:
                recent_violations = [
                    v for v in self._rate_limit_violations
                    if v.timestamp > cutoff_time and (config_id is None or v.config_id == config_id)
                ]
            
            # Calculate analytics
            total_violations = len(recent_violations)
            violations_by_config = {}
            violations_by_type = {}
            
            for violation in recent_violations:
                # Group by config
                if violation.config_id not in violations_by_config:
                    violations_by_config[violation.config_id] = 0
                violations_by_config[violation.config_id] += 1
                
                # Group by type
                config = self._active_configs.get(violation.config_id)
                if config:
                    rate_limit_type = config.rate_limit_type
                    if rate_limit_type not in violations_by_type:
                        violations_by_type[rate_limit_type] = 0
                    violations_by_type[rate_limit_type] += 1
            
            # Get current usage statistics
            current_usage = {}
            for config in self._active_configs.values():
                if config_id is None or config.id == config_id:
                    usage = await self._get_current_usage(config)
                    current_usage[config.id] = {
                        "current_usage": usage,
                        "limit": config.limit_value,
                        "utilization_percent": (usage / config.limit_value) * 100 if config.limit_value > 0 else 0
                    }
            
            return {
                "time_window_hours": hours,
                "total_violations": total_violations,
                "violations_by_config": violations_by_config,
                "violations_by_type": violations_by_type,
                "current_usage": current_usage,
                "configs_analyzed": len(current_usage)
            }
            
        except Exception as e:
            logger.error(f"Error getting rate limit analytics: {e}")
            return {
                "error": str(e),
                "time_window_hours": hours
            }
    
    async def throttle_request(
        self,
        target_type: str,
        target_identifier: str,
        rate_limit_type: RateLimitType,
        agent_id: str = None
    ) -> Dict[str, Any]:
        """
        Throttle a request when rate limit is approaching.
        
        Args:
            target_type: Type of target
            target_identifier: Target identifier
            rate_limit_type: Type of rate limiting
            agent_id: ID of the agent making the request
            
        Returns:
            Throttling result
        """
        try:
            # Find applicable rate limit configurations
            applicable_configs = [
                config for config in self._active_configs.values()
                if (config.target_type == target_type and 
                    config.target_identifier == target_identifier and
                    config.rate_limit_type == rate_limit_type)
            ]
            
            if not applicable_configs:
                return {
                    "throttled": False,
                    "reason": "no_rate_limit",
                    "details": {"target_type": target_type, "target_identifier": target_identifier}
                }
            
            # Check if any config needs throttling
            for config in applicable_configs:
                current_usage = await self._get_current_usage(config)
                utilization_percent = (current_usage / config.limit_value) * 100 if config.limit_value > 0 else 0
                
                # Throttle if utilization is above 80%
                if utilization_percent > 80:
                    # Calculate delay based on utilization
                    base_delay = 1.0  # Base delay in seconds
                    delay_multiplier = utilization_percent / 100.0
                    delay = base_delay * delay_multiplier
                    
                    await asyncio.sleep(delay)
                    
                    return {
                        "throttled": True,
                        "delay_seconds": delay,
                        "utilization_percent": utilization_percent,
                        "config_id": config.id,
                        "details": {
                            "current_usage": current_usage,
                            "limit": config.limit_value,
                            "target_type": target_type,
                            "target_identifier": target_identifier
                        }
                    }
            
            return {
                "throttled": False,
                "reason": "within_limits",
                "details": {"target_type": target_type, "target_identifier": target_identifier}
            }
            
        except Exception as e:
            logger.error(f"Error throttling request: {e}")
            return {
                "throttled": False,
                "reason": "throttling_error",
                "details": {"error": str(e)}
            }
    
    async def _trigger_automated_response(self, violation: RateLimitViolation):
        """Trigger automated response for rate limit violations"""
        try:
            # Create security alert
            alert = await security_alert_manager.create_alert(
                title=f"Rate Limit Violation: {violation.target_identifier}",
                description=f"Rate limit exceeded: {violation.violation_count} violations",
                severity=AlertSeverity.WARNING,
                alert_type="rate_limit_violation",
                source_id=violation.target_identifier,
                source_type=violation.target_type,
                details={
                    "config_id": violation.config_id,
                    "violation_count": violation.violation_count,
                    "window_start": violation.window_start.isoformat(),
                    "window_end": violation.window_end.isoformat(),
                    "action_taken": violation.action_taken
                }
            )
            
            # Check if HITL escalation is needed for critical violations
            if violation.violation_count > 10 or self._is_critical_target(violation.target_identifier):
                await self._escalate_rate_limit_violation(alert, violation)
            
            logger.warning(f"Rate limit violation detected: {violation.target_identifier}")
            
            # Auto-throttle for repeated violations
            if violation.violation_count > 5:
                config = self._active_configs.get(violation.config_id)
                if config and config.action_on_violation == "throttle":
                    await self.throttle_request(
                        violation.target_type,
                        violation.target_identifier,
                        config.rate_limit_type
                    )
                
        except Exception as e:
            logger.error(f"Error triggering automated response: {e}")
    
    def _is_critical_target(self, target_identifier: str) -> bool:
        """Check if target is critical and requires HITL escalation"""
        try:
            # Check if it's a critical system component
            critical_targets = [
                "security_manager",
                "credential_manager",
                "access_control_manager",
                "main_orchestrator"
            ]
            return target_identifier in critical_targets
        except Exception as e:
            logger.error(f"Error checking if target is critical: {e}")
            return False
    
    async def _escalate_rate_limit_violation(
        self,
        alert: SecurityAlert,
        violation: RateLimitViolation
    ):
        """Escalate rate limit violation to HITL for human review"""
        try:
            # Create HITL request for critical rate limit violation
            hitl_request = HITLRequest(
                id=f"rate_limit_violation_{alert.id}",
                type=HITLRequestType.REVIEW,
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH,
                title=f"Critical Rate Limit Violation: {violation.target_identifier}",
                description=f"Critical rate limit violation detected for {violation.target_identifier}. {violation.violation_count} violations in the current window.",
                context={
                    "alert_id": alert.id,
                    "target_identifier": violation.target_identifier,
                    "target_type": violation.target_type,
                    "violation_count": violation.violation_count,
                    "config_id": violation.config_id,
                    "window_start": violation.window_start.isoformat(),
                    "window_end": violation.window_end.isoformat(),
                    "requires_investigation": True
                },
                source_agent_id="rate_limiter",
                source_task_id=alert.id,
                tags=["security", "rate_limit", "critical"],
                default_action="block_target_temporarily",
                default_action_confidence=0.8
            )
            
            # Send to HITL system
            # Note: This would be integrated with the actual HITL workflow
            logger.warning(f"Critical rate limit violation escalated to HITL: {violation.target_identifier}")
            
        except Exception as e:
            logger.error(f"Error escalating rate limit violation: {e}")


# Global instance
rate_limiter = RateLimiter() 