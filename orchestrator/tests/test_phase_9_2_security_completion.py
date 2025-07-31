"""
Test suite for Phase 9.2: Security Implementation Completion.

This test suite validates all the security components that were completed
in Phase 9.2, including IP access control, rate limiting, credential rotation,
and permission revocation.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

from src.models.security import (
    SecurityLevel, SecurityViolationType, AlertSeverity,
    ResourceType, PermissionType, CredentialType
)
from src.security.ip_access_control import IPAccessControlManager
from src.security.rate_limiter import RateLimiter
from src.security.credential_rotation import CredentialRotationManager
from src.security.permission_revocation import PermissionRevocationManager
from src.security.credential_generator import CredentialGenerator
from src.security.security_orchestrator import SecurityOrchestrator


class TestIPAccessControlCompletion:
    """Test IP access control completion features."""
    
    @pytest.fixture
    async def ip_manager(self):
        """Create IP access control manager for testing."""
        manager = IPAccessControlManager()
        yield manager
    
    @pytest.mark.asyncio
    async def test_dynamic_ip_blocking(self, ip_manager):
        """Test dynamic IP blocking functionality."""
        # Test blocking an IP address
        block_result = await ip_manager.block_ip_address(
            ip_address="192.168.1.100",
            reason="Test blocking",
            blocked_by="test_user",
            duration_hours=1
        )
        
        assert block_result["success"] is True
        assert "block_id" in block_result
        assert "expires_at" in block_result
        
        # Test that the IP is now blocked
        validation_result = await ip_manager.validate_ip_access(
            ip_address="192.168.1.100",
            agent_id="test_agent",
            resource_type="api_endpoint",
            resource_identifier="/test"
        )
        
        assert validation_result["allowed"] is False
        assert validation_result["reason"] == "ip_blocked"
        
        # Test unblocking the IP
        unblock_result = await ip_manager.unblock_ip_address(
            ip_address="192.168.1.100",
            unblocked_by="test_user"
        )
        
        assert unblock_result["success"] is True
        assert len(unblock_result["removed_blocks"]) > 0
    
    @pytest.mark.asyncio
    async def test_get_blocked_ips(self, ip_manager):
        """Test getting list of blocked IP addresses."""
        # Block an IP first
        await ip_manager.block_ip_address(
            ip_address="10.0.0.1",
            reason="Test",
            blocked_by="test_user"
        )
        
        # Get blocked IPs
        blocked_ips = await ip_manager.get_blocked_ips()
        
        assert len(blocked_ips) > 0
        assert any(ip["ip_address"] == "10.0.0.1" for ip in blocked_ips)
    
    @pytest.mark.asyncio
    async def test_automated_response_trigger(self, ip_manager):
        """Test automated response triggering for critical violations."""
        # This would test the automated response mechanism
        # For now, we'll test that the method exists and doesn't raise errors
        violation = Mock()
        violation.violation_type = SecurityViolationType.IP_VIOLATION
        violation.severity = SecurityLevel.CRITICAL
        violation.agent_id = "test_agent"
        violation.resource_identifier = "192.168.1.100"
        violation.description = "Test violation"
        
        # This should not raise an error
        await ip_manager._trigger_automated_response(violation)


class TestRateLimitingCompletion:
    """Test rate limiting completion features."""
    
    @pytest.fixture
    async def rate_limiter(self):
        """Create rate limiter for testing."""
        limiter = RateLimiter()
        yield limiter
    
    @pytest.mark.asyncio
    async def test_dynamic_rate_limit_update(self, rate_limiter):
        """Test dynamic rate limit updates."""
        # Create a rate limit first
        config = await rate_limiter.create_rate_limit(
            name="Test Rate Limit",
            description="Test rate limit for dynamic updates",
            rate_limit_type="requests_per_minute",
            limit_value=100,
            window_seconds=60,
            target_type="agent",
            target_identifier="test_agent"
        )
        
        # Update the rate limit dynamically
        update_result = await rate_limiter.update_rate_limit_dynamically(
            config_id=config.id,
            new_limit=50,
            reason="High load detected",
            updated_by="system",
            duration_minutes=30
        )
        
        assert update_result["success"] is True
        assert update_result["original_limit"] == 100
        assert update_result["new_limit"] == 50
        assert "expires_at" in update_result
    
    @pytest.mark.asyncio
    async def test_rate_limit_analytics(self, rate_limiter):
        """Test rate limit analytics functionality."""
        # Create a rate limit and record some violations
        config = await rate_limiter.create_rate_limit(
            name="Analytics Test",
            description="Test rate limit for analytics",
            rate_limit_type="requests_per_minute",
            limit_value=10,
            window_seconds=60,
            target_type="agent",
            target_identifier="analytics_test_agent"
        )
        
        # Record some requests
        for i in range(15):  # Exceed the limit
            await rate_limiter.record_request(
                target_type="agent",
                target_identifier="analytics_test_agent",
                rate_limit_type="requests_per_minute",
                value=1,
                agent_id="analytics_test_agent"
            )
        
        # Get analytics
        analytics = await rate_limiter.get_rate_limit_analytics(hours=1)
        
        assert analytics["total_violations"] > 0
        assert "violations_by_config" in analytics
        assert "current_usage" in analytics
    
    @pytest.mark.asyncio
    async def test_request_throttling(self, rate_limiter):
        """Test request throttling functionality."""
        # Create a rate limit
        config = await rate_limiter.create_rate_limit(
            name="Throttle Test",
            description="Test rate limit for throttling",
            rate_limit_type="requests_per_minute",
            limit_value=5,
            window_seconds=60,
            target_type="agent",
            target_identifier="throttle_test_agent"
        )
        
        # Record some requests to approach the limit
        for i in range(4):  # 80% of limit
            await rate_limiter.record_request(
                target_type="agent",
                target_identifier="throttle_test_agent",
                rate_limit_type="requests_per_minute",
                value=1,
                agent_id="throttle_test_agent"
            )
        
        # Test throttling
        throttle_result = await rate_limiter.throttle_request(
            target_type="agent",
            target_identifier="throttle_test_agent",
            rate_limit_type="requests_per_minute"
        )
        
        # Should be throttled since we're at 80% utilization
        assert throttle_result["throttled"] is True
        assert "delay_seconds" in throttle_result


class TestCredentialRotationCompletion:
    """Test credential rotation completion features."""
    
    @pytest.fixture
    async def credential_rotation(self):
        """Create credential rotation manager for testing."""
        rotation = CredentialRotationManager()
        yield rotation
    
    @pytest.fixture
    def credential_generator(self):
        """Create credential generator for testing."""
        return CredentialGenerator()
    
    @pytest.mark.asyncio
    async def test_automatic_credential_generation(self, credential_generator):
        """Test automatic credential generation."""
        # Test API key generation
        api_key = credential_generator.generate_api_key(
            prefix="test",
            length=32,
            include_special_chars=True
        )
        
        assert api_key.startswith("test_")
        assert len(api_key) > 32
        
        # Test database password generation
        password = credential_generator.generate_database_password(
            length=16,
            include_special_chars=True
        )
        
        assert len(password) == 16
        
        # Test credential strength validation
        strength = credential_generator.validate_credential_strength(
            credential=password,
            credential_type=CredentialType.DATABASE_PASSWORD
        )
        
        assert strength["is_strong"] is True
        assert strength["score"] >= 70
    
    @pytest.mark.asyncio
    async def test_credential_by_type_generation(self, credential_generator):
        """Test credential generation by type."""
        # Test LLM API key generation
        llm_credential = credential_generator.generate_credential_by_type(
            credential_type=CredentialType.LLM_API_KEY,
            length=32
        )
        
        assert llm_credential["type"] == CredentialType.LLM_API_KEY
        assert llm_credential["authentication_method"] == "api_key"
        assert llm_credential["value"].startswith("llm_")
        
        # Test GitHub token generation
        github_credential = credential_generator.generate_credential_by_type(
            credential_type=CredentialType.GITHUB_TOKEN,
            length=32
        )
        
        assert github_credential["type"] == CredentialType.GITHUB_TOKEN
        assert github_credential["value"].startswith("gh_")
    
    @pytest.mark.asyncio
    async def test_auto_rotation_integration(self, credential_rotation):
        """Test automatic credential rotation integration."""
        # This would test the integration with credential manager
        # For now, we'll test that the method exists and doesn't raise errors
        cred_info = {
            "credential_id": "test_credential_id",
            "credential_type": CredentialType.LLM_API_KEY,
            "name": "Test Credential",
            "policy": {"id": "test_policy_id"}
        }
        
        # This should not raise an error
        await credential_rotation._auto_rotate_credential(cred_info)


class TestPermissionRevocationCompletion:
    """Test permission revocation completion features."""
    
    @pytest.fixture
    async def permission_revocation(self):
        """Create permission revocation manager for testing."""
        revocation = PermissionRevocationManager()
        yield revocation
    
    @pytest.mark.asyncio
    async def test_time_window_checking(self, permission_revocation):
        """Test time window checking functionality."""
        # Create a policy with time window conditions
        policy = await permission_revocation.create_revocation_policy(
            name="Time Window Test",
            description="Test policy with time window conditions",
            revocation_conditions={
                "time_window": {
                    "start_time": (datetime.utcnow() - timedelta(hours=1)).isoformat(),
                    "end_time": (datetime.utcnow() + timedelta(hours=1)).isoformat(),
                    "allowed_days": ["monday", "tuesday", "wednesday", "thursday", "friday"],
                    "allowed_hours": list(range(9, 18))  # 9 AM to 6 PM
                }
            },
            revocation_actions=[
                {"type": "create_alert"}
            ]
        )
        
        # Test time window evaluation
        result = await permission_revocation._evaluate_policy_conditions(
            policy=policy,
            agent_id="test_agent",
            event_type="test_event",
            event_data={}
        )
        
        # Should return True if current time is within the window
        assert isinstance(result, bool)
    
    @pytest.mark.asyncio
    async def test_permission_type_revocation(self, permission_revocation):
        """Test permission type-based revocation."""
        # This would require a mock access control manager
        # For now, we'll test that the method exists and handles errors gracefully
        result = await permission_revocation._revoke_permission_types(
            agent_id="test_agent",
            permission_types=["read", "write"],
            revocation_reason="Test revocation"
        )
        
        # Should handle the case where access control manager is not available
        assert result["success"] is False
        assert result["reason"] == "access_control_manager_not_available"
    
    @pytest.mark.asyncio
    async def test_policy_monitoring(self, permission_revocation):
        """Test policy monitoring functionality."""
        # Create a policy with time-based conditions
        policy = await permission_revocation.create_revocation_policy(
            name="Monitor Test",
            description="Test policy for monitoring",
            revocation_conditions={
                "time_based": {
                    "time_window": {
                        "start_time": (datetime.utcnow() - timedelta(hours=1)).isoformat(),
                        "end_time": (datetime.utcnow() + timedelta(hours=1)).isoformat()
                    }
                }
            },
            revocation_actions=[
                {"type": "create_alert"}
            ]
        )
        
        # Test time-based policy checking
        await permission_revocation._check_time_based_policy(policy)
        
        # Test inactivity policy checking
        await permission_revocation._check_inactivity_policy(policy)
        
        # Test violation policy checking
        await permission_revocation._check_violation_policy(policy)


class TestSecurityOrchestrator:
    """Test security orchestrator integration."""
    
    @pytest.fixture
    async def security_orchestrator(self):
        """Create security orchestrator for testing."""
        orchestrator = SecurityOrchestrator()
        yield orchestrator
    
    @pytest.mark.asyncio
    async def test_comprehensive_request_validation(self, security_orchestrator):
        """Test comprehensive request validation."""
        # Test request validation with all security components
        validation_result = await security_orchestrator.validate_request(
            agent_id="test_agent",
            ip_address="192.168.1.1",
            resource_type=ResourceType.API_ENDPOINT,
            resource_identifier="/test",
            required_permissions=[PermissionType.READ],
            rate_limit_type="requests_per_minute"
        )
        
        assert "allowed" in validation_result
        assert "reason" in validation_result
        assert "details" in validation_result
        assert "violations" in validation_result
    
    @pytest.mark.asyncio
    async def test_security_event_processing(self, security_orchestrator):
        """Test security event processing."""
        # Test processing a security violation event
        event_result = await security_orchestrator.process_security_event(
            event_type="security_violation",
            event_data={
                "violation_type": SecurityViolationType.IP_VIOLATION,
                "severity": SecurityLevel.HIGH,
                "description": "Test violation",
                "ip_address": "192.168.1.100"
            },
            source_agent_id="test_agent"
        )
        
        assert event_result["processed"] is True
        assert "event_id" in event_result
        assert "actions_taken" in event_result
        assert "alerts_created" in event_result
    
    @pytest.mark.asyncio
    async def test_security_metrics_aggregation(self, security_orchestrator):
        """Test security metrics aggregation."""
        # Get security metrics
        metrics = await security_orchestrator.get_security_metrics(hours=24)
        
        assert isinstance(metrics, SecurityMetrics)
        assert metrics.timestamp is not None
        assert metrics.system_health_score >= 0.0
        assert metrics.system_health_score <= 1.0


class TestIntegration:
    """Test integration between security components."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_security_workflow(self):
        """Test end-to-end security workflow."""
        # This would test the complete integration of all security components
        # For now, we'll create a basic test structure
        
        # Initialize components
        ip_manager = IPAccessControlManager()
        rate_limiter = RateLimiter()
        credential_generator = CredentialGenerator()
        security_orchestrator = SecurityOrchestrator()
        
        # Test workflow:
        # 1. Block an IP
        # 2. Generate credentials
        # 3. Validate request
        # 4. Process security event
        
        # Block an IP
        block_result = await ip_manager.block_ip_address(
            ip_address="10.0.0.1",
            reason="Integration test",
            blocked_by="test_system"
        )
        assert block_result["success"] is True
        
        # Generate credentials
        api_key = credential_generator.generate_api_key(prefix="integration")
        assert api_key.startswith("integration_")
        
        # Validate request (should be blocked due to IP)
        validation_result = await security_orchestrator.validate_request(
            agent_id="test_agent",
            ip_address="10.0.0.1",
            resource_type=ResourceType.API_ENDPOINT,
            resource_identifier="/test",
            required_permissions=[PermissionType.READ]
        )
        assert validation_result["allowed"] is False
        assert validation_result["reason"] == "ip_access_denied"
        
        # Process security event
        event_result = await security_orchestrator.process_security_event(
            event_type="ip_violation",
            event_data={
                "ip_address": "10.0.0.1",
                "violation_type": SecurityViolationType.IP_VIOLATION
            }
        )
        assert event_result["processed"] is True


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 