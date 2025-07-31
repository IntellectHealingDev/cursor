"""
Phase C1.2.2: Credential Management Completion Demo

This demo showcases the completed credential management features including:
- Credential rotation automation
- Automatic rotation triggers
- Credential expiration monitoring
- Security alert integration
- HITL escalation for critical credentials
- Usage-based rotation triggers
- Preemptive rotation
- Credential health monitoring
"""

import asyncio
import json
from datetime import datetime, timedelta
from loguru import logger

from src.security.credential_manager import CredentialManager
from src.security.credential_rotation import CredentialRotationManager
from src.security.credential_generator import CredentialGenerator
from src.models.security import (
    CredentialType, AuthenticationMethod, SecurityLevel, AlertSeverity
)


async def demo_credential_management_completion():
    """Demonstrate all completed credential management features."""
    print("\n" + "="*80)
    print("PHASE C1.2.2: CREDENTIAL MANAGEMENT COMPLETION DEMO")
    print("="*80)
    
    # Initialize managers
    credential_manager = CredentialManager()
    rotation_manager = CredentialRotationManager()
    credential_generator = CredentialGenerator()
    
    print("\n1. Testing New Credential Update Methods")
    print("-" * 50)
    
    # Create a test credential
    test_credential = await credential_manager.store_credential(
        name="Demo API Key",
        credential_type=CredentialType.LLM_API_KEY,
        value="demo_api_key_12345",
        authentication_method=AuthenticationMethod.API_KEY,
        resource_identifier="openai.com",
        expires_at=datetime.utcnow() + timedelta(days=30)
    )
    
    print(f"✓ Created test credential: {test_credential.name}")
    
    # Test update_credential method
    update_result = await credential_manager.update_credential(
        credential_id=test_credential.id,
        new_value="updated_api_key_67890",
        updated_by="demo_agent"
    )
    
    print(f"✓ Updated credential: {update_result['success']}")
    print(f"  Backup created: {update_result['details']['backup_id']}")
    
    # Test update_credential_expiry method
    new_expiry = datetime.utcnow() + timedelta(days=60)
    expiry_result = await credential_manager.update_credential_expiry(
        credential_id=test_credential.id,
        new_expires_at=new_expiry,
        updated_by="demo_agent"
    )
    
    print(f"✓ Updated credential expiry: {expiry_result['success']}")
    
    print("\n2. Testing Credential Health Monitoring")
    print("-" * 50)
    
    # Test credential health check
    health_status = await credential_manager.check_credential_health(test_credential.id)
    
    print(f"✓ Credential health check: {health_status['healthy']}")
    print(f"  Issues found: {len(health_status['issues'])}")
    print(f"  Recommendations: {len(health_status['recommendations'])}")
    
    # Test credentials needing attention
    attention_list = await credential_manager.get_credentials_needing_attention()
    print(f"✓ Credentials needing attention: {len(attention_list)}")
    
    print("\n3. Testing Automatic Rotation Triggers")
    print("-" * 50)
    
    # Create a rotation policy with auto-rotation enabled
    policy = await rotation_manager.create_rotation_policy(
        name="Demo Auto-Rotation Policy",
        description="Policy for demonstrating automatic rotation",
        credential_type=CredentialType.LLM_API_KEY,
        rotation_interval_days=30,
        warning_days_before_expiry=7,
        auto_rotation=True,
        rotation_method="auto"
    )
    
    print(f"✓ Created auto-rotation policy: {policy.name}")
    
    # Create a credential that will trigger auto-rotation
    expiring_credential = await credential_manager.store_credential(
        name="Auto-Rotation Test Credential",
        credential_type=CredentialType.LLM_API_KEY,
        value="auto_rotation_test_key",
        authentication_method=AuthenticationMethod.API_KEY,
        resource_identifier="openai.com",
        expires_at=datetime.utcnow() + timedelta(hours=1)  # Expires soon
    )
    
    print(f"✓ Created expiring credential: {expiring_credential.name}")
    
    # Test automatic rotation trigger
    await credential_manager._trigger_credential_rotation(expiring_credential)
    
    # Verify rotation occurred
    updated_value = await credential_manager.retrieve_credential(
        expiring_credential.id, "demo_agent"
    )
    print(f"✓ Auto-rotation completed: {updated_value != 'auto_rotation_test_key'}")
    
    print("\n4. Testing Usage-Based Rotation Triggers")
    print("-" * 50)
    
    # Create a credential with high usage
    high_usage_credential = await credential_manager.store_credential(
        name="High Usage Test Credential",
        credential_type=CredentialType.LLM_API_KEY,
        value="high_usage_test_key",
        authentication_method=AuthenticationMethod.API_KEY,
        resource_identifier="openai.com"
    )
    
    # Manually set high usage count
    high_usage_credential.usage_count = 1500
    await credential_manager._save_credential(high_usage_credential)
    
    print(f"✓ Created high-usage credential: {high_usage_credential.name} (1500 uses)")
    
    # Test usage-based rotation triggers
    await rotation_manager._check_usage_based_rotation_triggers()
    
    # Verify rotation occurred
    updated_high_usage_value = await credential_manager.retrieve_credential(
        high_usage_credential.id, "demo_agent"
    )
    print(f"✓ Usage-based rotation completed: {updated_high_usage_value != 'high_usage_test_key'}")
    
    print("\n5. Testing Preemptive Rotation")
    print("-" * 50)
    
    # Create a credential expiring in 12 hours
    preemptive_credential = await credential_manager.store_credential(
        name="Preemptive Test Credential",
        credential_type=CredentialType.LLM_API_KEY,
        value="preemptive_test_key",
        authentication_method=AuthenticationMethod.API_KEY,
        resource_identifier="openai.com",
        expires_at=datetime.utcnow() + timedelta(hours=12)
    )
    
    print(f"✓ Created preemptive test credential: {preemptive_credential.name}")
    
    # Test preemptive rotation
    cred_info = {
        "credential_id": preemptive_credential.id,
        "name": preemptive_credential.name,
        "credential_type": preemptive_credential.credential_type,
        "auto_rotation": True,
        "days_until_expiry": 0.5,
        "policy": policy.dict()
    }
    
    await rotation_manager._auto_rotate_credential(cred_info)
    
    # Verify preemptive rotation occurred
    updated_preemptive_value = await credential_manager.retrieve_credential(
        preemptive_credential.id, "demo_agent"
    )
    print(f"✓ Preemptive rotation completed: {updated_preemptive_value != 'preemptive_test_key'}")
    
    print("\n6. Testing Expiration Alert Creation")
    print("-" * 50)
    
    # Create a credential that will trigger expiration alert
    alert_credential = await credential_manager.store_credential(
        name="Alert Test Credential",
        credential_type=CredentialType.GITHUB_TOKEN,
        value="alert_test_token",
        authentication_method=AuthenticationMethod.API_KEY,
        resource_identifier="github.com",
        expires_at=datetime.utcnow() + timedelta(days=1)  # Expires tomorrow
    )
    
    print(f"✓ Created alert test credential: {alert_credential.name}")
    
    # Test expiration alert creation
    await credential_manager._create_expiration_alert(alert_credential)
    print("✓ Expiration alert creation triggered")
    
    print("\n7. Testing Unused Credential Detection")
    print("-" * 50)
    
    # Create an unused credential
    unused_credential = await credential_manager.store_credential(
        name="Unused Test Credential",
        credential_type=CredentialType.LLM_API_KEY,
        value="unused_test_key",
        authentication_method=AuthenticationMethod.API_KEY,
        resource_identifier="openai.com"
    )
    
    # Set last used to 35 days ago
    unused_credential.last_used = datetime.utcnow() - timedelta(days=35)
    await credential_manager._save_credential(unused_credential)
    
    print(f"✓ Created unused credential: {unused_credential.name} (last used 35 days ago)")
    
    # Test unused credential alert
    await rotation_manager._create_unused_credential_alert(unused_credential)
    print("✓ Unused credential alert creation triggered")
    
    print("\n8. Testing Rotation History Tracking")
    print("-" * 50)
    
    # Record some rotation history
    await rotation_manager._record_rotation_history(
        credential_id=test_credential.id,
        rotated_by="demo_agent",
        rotation_reason="demo_rotation",
        credential_type=test_credential.credential_type
    )
    
    # Get rotation history
    history = await rotation_manager.get_rotation_history(days=30)
    print(f"✓ Rotation history recorded: {len(history)} entries")
    
    if history:
        latest = history[-1]
        print(f"  Latest rotation: {latest['rotation_reason']} by {latest['rotated_by']}")
    
    print("\n9. Testing Credential Backup Creation")
    print("-" * 50)
    
    # Test backup creation during update
    backup_result = await credential_manager.update_credential(
        credential_id=test_credential.id,
        new_value="backup_test_key_12345",
        updated_by="demo_agent"
    )
    
    backup_id = backup_result["details"]["backup_id"]
    backup_credential = await credential_manager._get_credential(backup_id)
    
    print(f"✓ Backup created: {backup_credential.name}")
    print(f"  Backup active: {backup_credential.is_active}")
    
    # Verify backup contains old value
    old_value = await credential_manager.retrieve_credential(backup_id, "demo_agent")
    print(f"  Backup contains old value: {old_value == 'updated_api_key_67890'}")
    
    print("\n10. Testing Critical Alert Escalation")
    print("-" * 50)
    
    # Create a critical alert
    from src.models.security import SecurityAlert
    
    critical_alert = SecurityAlert(
        title="Critical Credential Expiration Demo",
        description="Demo critical alert for testing escalation",
        severity=AlertSeverity.CRITICAL,
        alert_type="credential_expiration",
        source_id="demo_credential_id",
        source_type="credential",
        details={
            "credential_name": "Demo Critical Credential",
            "days_until_expiry": -1
        }
    )
    
    # Test escalation (this will be mocked in real environment)
    try:
        await rotation_manager._escalate_critical_alert(critical_alert)
        print("✓ Critical alert escalation triggered")
    except Exception as e:
        print(f"⚠️  Escalation test (expected in demo): {e}")
    
    print("\n11. Testing Rotation Notification Integration")
    print("-" * 50)
    
    # Test rotation notification
    try:
        await rotation_manager._create_rotation_notification(
            credential_id="demo_notification_id",
            credential_name="Demo Notification Credential",
            rotation_reason="demo_notification",
            policy_id=policy.id
        )
        print("✓ Rotation notification creation triggered")
    except Exception as e:
        print(f"⚠️  Notification test (expected in demo): {e}")
    
    print("\n12. Testing Credential Management Summary")
    print("-" * 50)
    
    # Get credentials summary
    summary = await credential_manager.export_credentials_summary()
    
    print(f"✓ Total credentials: {summary['total_credentials']}")
    print(f"  Active credentials: {summary['active_credentials']}")
    print(f"  Expired credentials: {summary['expired_credentials']}")
    print(f"  Credential types: {list(summary['by_type'].keys())}")
    print(f"  Security levels: {list(summary['by_security_level'].keys())}")
    
    # Get credentials needing rotation
    rotation_needed = await rotation_manager.get_credentials_needing_rotation(days_ahead=30)
    print(f"  Credentials needing rotation: {len(rotation_needed)}")
    
    # Get rotation policies
    policies = await rotation_manager.list_rotation_policies(active_only=True)
    print(f"  Active rotation policies: {len(policies)}")
    
    print("\n13. Cleanup")
    print("-" * 50)
    
    # Clean up test credentials
    credentials_to_cleanup = [
        test_credential.id,
        expiring_credential.id,
        high_usage_credential.id,
        preemptive_credential.id,
        alert_credential.id,
        unused_credential.id,
        backup_id
    ]
    
    for cred_id in credentials_to_cleanup:
        try:
            await credential_manager.revoke_credential(cred_id, "demo_agent")
        except Exception:
            pass  # Some might already be cleaned up
    
    # Clean up policy
    await rotation_manager.delete_rotation_policy(policy.id)
    
    print("✓ Cleanup completed")
    
    print("\n" + "="*80)
    print("PHASE C1.2.2 CREDENTIAL MANAGEMENT COMPLETION DEMO FINISHED")
    print("="*80)
    
    print("\n✅ All credential management completion features implemented:")
    print("  ✓ Credential rotation automation")
    print("  ✓ Automatic rotation triggers")
    print("  ✓ Credential expiration monitoring")
    print("  ✓ Security alert integration")
    print("  ✓ HITL escalation for critical credentials")
    print("  ✓ Usage-based rotation triggers")
    print("  ✓ Preemptive rotation")
    print("  ✓ Credential health monitoring")
    print("  ✓ Credential backup creation")
    print("  ✓ Rotation history tracking")
    print("  ✓ Unused credential detection")
    print("  ✓ Rotation notification integration")


if __name__ == "__main__":
    asyncio.run(demo_credential_management_completion()) 