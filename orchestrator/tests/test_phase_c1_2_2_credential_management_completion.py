"""
Test Phase C1.2.2: Credential Management Completion

This test suite verifies the completion of credential management features including:
- Credential rotation automation
- Automatic rotation triggers
- Credential expiration monitoring
- Security alert integration
- HITL escalation for critical credentials
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock

from src.security.credential_manager import CredentialManager
from src.security.credential_rotation import CredentialRotationManager
from src.security.credential_generator import CredentialGenerator
from src.models.security import (
    Credential, CredentialType, AuthenticationMethod, SecurityLevel,
    PermissionType, CredentialRotationPolicy, AlertSeverity
)


class TestCredentialManagementCompletion:
    """Test credential management completion features."""
    
    @pytest.fixture
    async def credential_manager(self):
        """Create credential manager for testing."""
        manager = CredentialManager()
        yield manager
    
    @pytest.fixture
    async def rotation_manager(self):
        """Create credential rotation manager for testing."""
        manager = CredentialRotationManager()
        yield manager
    
    @pytest.fixture
    async def credential_generator(self):
        """Create credential generator for testing."""
        generator = CredentialGenerator()
        yield generator
    
    @pytest.fixture
    async def sample_credential(self, credential_manager):
        """Create a sample credential for testing."""
        credential = await credential_manager.store_credential(
            name="Test API Key",
            credential_type=CredentialType.LLM_API_KEY,
            value="test_api_key_12345",
            authentication_method=AuthenticationMethod.API_KEY,
            resource_identifier="openai.com",
            expires_at=datetime.utcnow() + timedelta(days=30)
        )
        yield credential
        # Cleanup
        await credential_manager.revoke_credential(credential.id, "test_agent")
    
    @pytest.fixture
    async def sample_rotation_policy(self, rotation_manager):
        """Create a sample rotation policy for testing."""
        policy = await rotation_manager.create_rotation_policy(
            name="Test Policy",
            description="Test rotation policy",
            credential_type=CredentialType.LLM_API_KEY,
            rotation_interval_days=30,
            warning_days_before_expiry=7,
            auto_rotation=True,
            rotation_method="auto"
        )
        yield policy
        # Cleanup
        await rotation_manager.delete_rotation_policy(policy.id)
    
    @pytest.mark.asyncio
    async def test_update_credential_method(self, credential_manager, sample_credential):
        """Test the new update_credential method."""
        # Test updating credential value
        update_result = await credential_manager.update_credential(
            credential_id=sample_credential.id,
            new_value="new_api_key_67890",
            updated_by="test_agent"
        )
        
        assert update_result["success"] is True
        assert update_result["reason"] == "updated"
        assert "backup_id" in update_result["details"]
        
        # Verify the credential was updated
        updated_value = await credential_manager.retrieve_credential(
            sample_credential.id, "test_agent"
        )
        assert updated_value == "new_api_key_67890"
    
    @pytest.mark.asyncio
    async def test_update_credential_expiry_method(self, credential_manager, sample_credential):
        """Test the new update_credential_expiry method."""
        new_expiry = datetime.utcnow() + timedelta(days=60)
        
        update_result = await credential_manager.update_credential_expiry(
            credential_id=sample_credential.id,
            new_expires_at=new_expiry,
            updated_by="test_agent"
        )
        
        assert update_result["success"] is True
        assert update_result["reason"] == "expiry_updated"
        
        # Verify the expiry was updated
        credential = await credential_manager._get_credential(sample_credential.id)
        assert credential.expires_at == new_expiry
    
    @pytest.mark.asyncio
    async def test_credential_health_check(self, credential_manager, sample_credential):
        """Test credential health checking functionality."""
        health_status = await credential_manager.check_credential_health(sample_credential.id)
        
        assert health_status["healthy"] is True
        assert health_status["credential_id"] == sample_credential.id
        assert "issues" in health_status
        assert "recommendations" in health_status
    
    @pytest.mark.asyncio
    async def test_credentials_needing_attention(self, credential_manager, sample_credential):
        """Test getting credentials that need attention."""
        # Create an expiring credential
        expiring_credential = await credential_manager.store_credential(
            name="Expiring Credential",
            credential_type=CredentialType.GITHUB_TOKEN,
            value="expiring_token",
            authentication_method=AuthenticationMethod.API_KEY,
            resource_identifier="github.com",
            expires_at=datetime.utcnow() + timedelta(days=3)  # Expires soon
        )
        
        try:
            attention_list = await credential_manager.get_credentials_needing_attention()
            
            # Should find the expiring credential
            expiring_found = any(
                cred["credential_id"] == expiring_credential.id 
                for cred in attention_list
            )
            assert expiring_found
            
            # Check that reasons are included
            for cred in attention_list:
                if cred["credential_id"] == expiring_credential.id:
                    assert "expiring_soon" in cred["reasons"]
                    break
                    
        finally:
            # Cleanup
            await credential_manager.revoke_credential(expiring_credential.id, "test_agent")
    
    @pytest.mark.asyncio
    async def test_automatic_rotation_trigger(self, credential_manager, rotation_manager, sample_credential):
        """Test automatic rotation trigger functionality."""
        # Create a policy with auto-rotation enabled
        policy = await rotation_manager.create_rotation_policy(
            name="Auto Rotation Policy",
            description="Policy for testing auto-rotation",
            credential_type=CredentialType.LLM_API_KEY,
            rotation_interval_days=30,
            auto_rotation=True
        )
        
        try:
            # Mock the credential generator to return a predictable value
            with patch('src.security.credential_generator.credential_generator.generate_credential_by_type') as mock_gen:
                mock_gen.return_value = {
                    "value": "auto_generated_key_12345",
                    "type": CredentialType.LLM_API_KEY,
                    "authentication_method": AuthenticationMethod.API_KEY
                }
                
                # Trigger rotation manually
                await credential_manager._trigger_credential_rotation(sample_credential)
                
                # Verify the credential was rotated
                updated_value = await credential_manager.retrieve_credential(
                    sample_credential.id, "test_agent"
                )
                assert updated_value == "auto_generated_key_12345"
                
        finally:
            # Cleanup
            await rotation_manager.delete_rotation_policy(policy.id)
    
    @pytest.mark.asyncio
    async def test_usage_based_rotation_triggers(self, rotation_manager, credential_manager):
        """Test usage-based rotation triggers."""
        # Create a credential with high usage
        high_usage_credential = await credential_manager.store_credential(
            name="High Usage Credential",
            credential_type=CredentialType.LLM_API_KEY,
            value="high_usage_key",
            authentication_method=AuthenticationMethod.API_KEY,
            resource_identifier="openai.com"
        )
        
        # Manually set high usage count
        high_usage_credential.usage_count = 1500
        await credential_manager._save_credential(high_usage_credential)
        
        # Create auto-rotation policy
        policy = await rotation_manager.create_rotation_policy(
            name="Usage Based Policy",
            description="Policy for usage-based rotation",
            credential_type=CredentialType.LLM_API_KEY,
            rotation_interval_days=30,
            auto_rotation=True
        )
        
        try:
            # Mock the credential generator
            with patch('src.security.credential_generator.credential_generator.generate_credential_by_type') as mock_gen:
                mock_gen.return_value = {
                    "value": "usage_triggered_key_67890",
                    "type": CredentialType.LLM_API_KEY,
                    "authentication_method": AuthenticationMethod.API_KEY
                }
                
                # Trigger usage-based rotation check
                await rotation_manager._check_usage_based_rotation_triggers()
                
                # Verify the credential was rotated
                updated_value = await credential_manager.retrieve_credential(
                    high_usage_credential.id, "test_agent"
                )
                assert updated_value == "usage_triggered_key_67890"
                
        finally:
            # Cleanup
            await credential_manager.revoke_credential(high_usage_credential.id, "test_agent")
            await rotation_manager.delete_rotation_policy(policy.id)
    
    @pytest.mark.asyncio
    async def test_expiration_alert_creation(self, credential_manager):
        """Test expiration alert creation."""
        # Create an expiring credential
        expiring_credential = await credential_manager.store_credential(
            name="Alert Test Credential",
            credential_type=CredentialType.GITHUB_TOKEN,
            value="alert_test_token",
            authentication_method=AuthenticationMethod.API_KEY,
            resource_identifier="github.com",
            expires_at=datetime.utcnow() + timedelta(days=1)  # Expires tomorrow
        )
        
        try:
            # Mock the security alert manager
            with patch('src.security.security_alerts.security_alert_manager.create_alert') as mock_alert:
                mock_alert.return_value = {"success": True}
                
                # Trigger expiration alert creation
                await credential_manager._create_expiration_alert(expiring_credential)
                
                # Verify alert was created
                mock_alert.assert_called_once()
                call_args = mock_alert.call_args[1]
                assert call_args["alert_type"] == "credential_expiration"
                assert call_args["source_id"] == expiring_credential.id
                
        finally:
            # Cleanup
            await credential_manager.revoke_credential(expiring_credential.id, "test_agent")
    
    @pytest.mark.asyncio
    async def test_critical_alert_escalation(self, rotation_manager):
        """Test critical alert escalation via HITL."""
        # Create a critical alert
        from src.models.security import SecurityAlert, AlertSeverity
        
        critical_alert = SecurityAlert(
            title="Critical Credential Expiration",
            description="Test critical alert",
            severity=AlertSeverity.CRITICAL,
            alert_type="credential_expiration",
            source_id="test_credential_id",
            source_type="credential",
            details={
                "credential_name": "Test Credential",
                "days_until_expiry": -1
            }
        )
        
        # Mock HITL manager
        with patch('src.tools.hitl_manager.hitl_manager.send_request') as mock_hitl:
            mock_hitl.return_value = {"success": True}
            
            # Trigger escalation
            await rotation_manager._escalate_critical_alert(critical_alert)
            
            # Verify HITL request was sent
            mock_hitl.assert_called_once()
            call_args = mock_hitl.call_args[1]
            assert call_args["type"] == "critical_credential_expiration"
            assert call_args["priority"] == "high"
    
    @pytest.mark.asyncio
    async def test_rotation_notification_integration(self, rotation_manager, credential_manager):
        """Test rotation notification integration with security alerts."""
        # Mock security alert manager
        with patch('src.security.security_alerts.security_alert_manager.create_alert') as mock_alert:
            mock_alert.return_value = {"success": True}
            
            # Create rotation notification
            await rotation_manager._create_rotation_notification(
                credential_id="test_credential_id",
                credential_name="Test Credential",
                rotation_reason="test_rotation",
                policy_id="test_policy_id"
            )
            
            # Verify notification was sent
            mock_alert.assert_called_once()
            call_args = mock_alert.call_args[1]
            assert call_args["alert_type"] == "credential_rotation"
            assert call_args["severity"] == AlertSeverity.INFO
    
    @pytest.mark.asyncio
    async def test_unused_credential_alert(self, rotation_manager, credential_manager):
        """Test unused credential alert creation."""
        # Create an unused credential
        unused_credential = await credential_manager.store_credential(
            name="Unused Credential",
            credential_type=CredentialType.LLM_API_KEY,
            value="unused_key",
            authentication_method=AuthenticationMethod.API_KEY,
            resource_identifier="openai.com"
        )
        
        # Set last used to 35 days ago
        unused_credential.last_used = datetime.utcnow() - timedelta(days=35)
        await credential_manager._save_credential(unused_credential)
        
        try:
            # Mock security alert manager
            with patch('src.security.security_alerts.security_alert_manager.create_alert') as mock_alert:
                mock_alert.return_value = {"success": True}
                
                # Trigger unused credential check
                await rotation_manager._create_unused_credential_alert(unused_credential)
                
                # Verify alert was created
                mock_alert.assert_called_once()
                call_args = mock_alert.call_args[1]
                assert call_args["alert_type"] == "unused_credential"
                assert call_args["severity"] == "warning"
                
        finally:
            # Cleanup
            await credential_manager.revoke_credential(unused_credential.id, "test_agent")
    
    @pytest.mark.asyncio
    async def test_preemptive_rotation(self, rotation_manager, credential_manager):
        """Test preemptive rotation for credentials expiring within 24 hours."""
        # Create a credential expiring in 12 hours
        expiring_credential = await credential_manager.store_credential(
            name="Preemptive Test Credential",
            credential_type=CredentialType.LLM_API_KEY,
            value="preemptive_test_key",
            authentication_method=AuthenticationMethod.API_KEY,
            resource_identifier="openai.com",
            expires_at=datetime.utcnow() + timedelta(hours=12)
        )
        
        # Create auto-rotation policy
        policy = await rotation_manager.create_rotation_policy(
            name="Preemptive Policy",
            description="Policy for preemptive rotation",
            credential_type=CredentialType.LLM_API_KEY,
            rotation_interval_days=30,
            auto_rotation=True
        )
        
        try:
            # Mock credential generator
            with patch('src.security.credential_generator.credential_generator.generate_credential_by_type') as mock_gen:
                mock_gen.return_value = {
                    "value": "preemptive_key_12345",
                    "type": CredentialType.LLM_API_KEY,
                    "authentication_method": AuthenticationMethod.API_KEY
                }
                
                # Create cred_info for rotation
                cred_info = {
                    "credential_id": expiring_credential.id,
                    "name": expiring_credential.name,
                    "credential_type": expiring_credential.credential_type,
                    "auto_rotation": True,
                    "days_until_expiry": 0.5,  # 12 hours
                    "policy": policy.dict()
                }
                
                # Trigger preemptive rotation
                await rotation_manager._auto_rotate_credential(cred_info)
                
                # Verify the credential was rotated
                updated_value = await credential_manager.retrieve_credential(
                    expiring_credential.id, "test_agent"
                )
                assert updated_value == "preemptive_key_12345"
                
        finally:
            # Cleanup
            await credential_manager.revoke_credential(expiring_credential.id, "test_agent")
            await rotation_manager.delete_rotation_policy(policy.id)
    
    @pytest.mark.asyncio
    async def test_rotation_history_tracking(self, rotation_manager, sample_credential):
        """Test rotation history tracking."""
        # Record a rotation
        await rotation_manager._record_rotation_history(
            credential_id=sample_credential.id,
            rotated_by="test_agent",
            rotation_reason="test_rotation",
            credential_type=sample_credential.credential_type
        )
        
        # Get rotation history
        history = await rotation_manager.get_rotation_history(days=30)
        
        # Verify rotation was recorded
        assert len(history) > 0
        recent_rotation = history[-1]
        assert recent_rotation["credential_id"] == sample_credential.id
        assert recent_rotation["rotated_by"] == "test_agent"
        assert recent_rotation["rotation_reason"] == "test_rotation"
    
    @pytest.mark.asyncio
    async def test_credential_backup_creation(self, credential_manager, sample_credential):
        """Test that credential backups are created during updates."""
        # Update credential
        update_result = await credential_manager.update_credential(
            credential_id=sample_credential.id,
            new_value="backup_test_key",
            updated_by="test_agent"
        )
        
        assert update_result["success"] is True
        backup_id = update_result["details"]["backup_id"]
        
        # Verify backup exists
        backup_credential = await credential_manager._get_credential(backup_id)
        assert backup_credential is not None
        assert backup_credential.name == f"{sample_credential.name} (Backup)"
        assert backup_credential.is_active is False
        
        # Verify backup contains old value
        old_value = await credential_manager.retrieve_credential(backup_id, "test_agent")
        assert old_value == "test_api_key_12345"


if __name__ == "__main__":
    pytest.main([__file__]) 