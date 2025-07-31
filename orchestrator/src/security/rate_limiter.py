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
                        # TODO: Trigger automated response or HITL escalation
                
            except Exception as e:
                logger.error(f"Error in violation monitor: {e}")


# Global instance
rate_limiter = RateLimiter() 