#!/usr/bin/env python3
"""
Phase 7.2 Security Implementation Demo

This script demonstrates the new security features implemented in Phase 7.2:
- IP-based access control
- Rate limiting
- Credential rotation
- Permission revocation
- Security alerts and automated responses
"""

import asyncio
import sys
from pathlib import Path

# Add the src directory to the path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from security.security_manager import security_manager
from models.security import (
    SecurityLevel, AlertSeverity, RateLimitType, CredentialType
)


async def demo_ip_access_control():
    """Demonstrate IP-based access control"""
    print("\n=== IP Access Control Demo ===")
    
    # Create an IP access control configuration
    config = await security_manager.ip_access_control_manager.create_ip_access_control(
        name="Demo IP Control",
        description="Demo configuration for IP access control",
        allowed_ips=["192.168.1.0/24", "10.0.0.0/8"],
        blocked_ips=["192.168.1.100"],
        allowed_countries=["US", "CA"],
        blocked_countries=["XX"],  # Example blocked country
        security_level=SecurityLevel.MEDIUM
    )
    
    print(f"Created IP access control configuration: {config.name}")
    
    # Test IP validation
    test_ips = [
        "192.168.1.50",  # Should be allowed
        "192.168.1.100",  # Should be blocked
        "10.0.0.1",       # Should be allowed
        "172.16.0.1",     # Should be allowed (no restrictions)
    ]
    
    for ip in test_ips:
        result = await security_manager.validate_ip_access(
            ip, "demo_agent", "api_endpoint", "/api/test"
        )
        status = "ALLOWED" if result["allowed"] else "BLOCKED"
        print(f"IP {ip}: {status} - {result['reason']}")
    
    # Get IP geolocation
    geo_data = await security_manager.ip_access_control_manager.get_ip_geolocation("8.8.8.8")
    if geo_data:
        print(f"Geolocation for 8.8.8.8: {geo_data.get('country', 'Unknown')}")
    
    return config


async def demo_rate_limiting():
    """Demonstrate rate limiting"""
    print("\n=== Rate Limiting Demo ===")
    
    # Create a rate limit configuration
    rate_limit = await security_manager.rate_limiter.create_rate_limit(
        name="Demo Rate Limit",
        description="Demo rate limit for API endpoints",
        rate_limit_type=RateLimitType.REQUESTS_PER_MINUTE,
        limit_value=10,
        window_seconds=60,
        target_type="agent",
        target_identifier="demo_agent",
        security_level=SecurityLevel.MEDIUM,
        action_on_violation="block"
    )
    
    print(f"Created rate limit configuration: {rate_limit.name}")
    
    # Test rate limiting
    for i in range(12):
        result = await security_manager.check_rate_limit(
            "agent", "demo_agent", "requests_per_minute", 1, "demo_agent"
        )
        if result["allowed"]:
            print(f"Request {i+1}: ALLOWED")
        else:
            print(f"Request {i+1}: BLOCKED - {result['reason']}")
            break
    
    # Get rate limit status
    status = await security_manager.rate_limiter.get_rate_limit_status(
        "agent", "demo_agent", RateLimitType.REQUESTS_PER_MINUTE
    )
    print(f"Rate limit status: {status}")
    
    return rate_limit


async def demo_credential_rotation():
    """Demonstrate credential rotation"""
    print("\n=== Credential Rotation Demo ===")
    
    # Create a rotation policy
    policy = await security_manager.credential_rotation_manager.create_rotation_policy(
        name="Demo Rotation Policy",
        description="Demo policy for credential rotation",
        credential_type=CredentialType.GITHUB_TOKEN,
        rotation_interval_days=30,
        warning_days_before_expiry=7,
        auto_rotation=False,
        rotation_method="manual",
        notification_channels=["email", "slack"]
    )
    
    print(f"Created rotation policy: {policy.name}")
    
    # Check credentials needing rotation
    credentials_needing_rotation = await security_manager.credential_rotation_manager.get_credentials_needing_rotation()
    print(f"Credentials needing rotation: {len(credentials_needing_rotation)}")
    
    # Get rotation history
    history = await security_manager.credential_rotation_manager.get_rotation_history(days=30)
    print(f"Rotation history entries: {len(history)}")
    
    return policy


async def demo_permission_revocation():
    """Demonstrate permission revocation"""
    print("\n=== Permission Revocation Demo ===")
    
    # Create a revocation policy
    policy = await security_manager.permission_revocation_manager.create_revocation_policy(
        name="Demo Revocation Policy",
        description="Demo policy for permission revocation",
        revocation_conditions={
            "event_type": "security_violation",
            "severity": "high"
        },
        revocation_actions=[
            {
                "type": "revoke_all_permissions",
                "description": "Revoke all permissions for the agent"
            }
        ],
        notification_required=True,
        approval_required=False
    )
    
    print(f"Created revocation policy: {policy.name}")
    
    # Process a revocation event
    event_result = await security_manager.permission_revocation_manager.process_revocation_event(
        "demo_agent",
        "security_violation",
        {"severity": "high", "violation_type": "unauthorized_access"}
    )
    
    print(f"Event processing result: {event_result}")
    
    # Get pending revocations
    pending = await security_manager.permission_revocation_manager.get_pending_revocations()
    print(f"Pending revocations: {len(pending)}")
    
    return policy


async def demo_security_alerts():
    """Demonstrate security alerts"""
    print("\n=== Security Alerts Demo ===")
    
    # Create an automated response
    response = await security_manager.security_alert_manager.create_automated_response(
        name="Demo Automated Response",
        description="Demo automated response for security alerts",
        trigger_conditions={
            "alert_type": "security_violation",
            "severity": "high"
        },
        actions=[
            {
                "type": "escalate_alert",
                "reason": "High severity security violation detected"
            },
            {
                "type": "create_alert",
                "title": "Follow-up Investigation Required",
                "description": "Manual investigation needed for security violation",
                "severity": "warning",
                "alert_type": "follow_up"
            }
        ],
        severity_threshold=AlertSeverity.WARNING
    )
    
    print(f"Created automated response: {response.name}")
    
    # Create a security alert
    alert = await security_manager.create_security_alert(
        title="Demo Security Violation",
        description="This is a demo security violation for testing",
        severity="high",
        alert_type="security_violation",
        source_id="demo_agent",
        source_type="agent",
        details={
            "violation_type": "unauthorized_access",
            "resource": "/api/sensitive",
            "ip_address": "192.168.1.100"
        }
    )
    
    print(f"Created security alert: {alert.title} (ID: {alert.id})")
    
    # Get alerts
    alerts = await security_manager.get_security_alerts(hours=1)
    print(f"Active alerts in last hour: {len(alerts)}")
    
    # Get alert statistics
    stats = await security_manager.security_alert_manager.get_alert_statistics()
    print(f"Alert statistics: {stats}")
    
    return alert


async def demo_phase_7_2_metrics():
    """Demonstrate Phase 7.2 metrics"""
    print("\n=== Phase 7.2 Metrics Demo ===")
    
    # Get comprehensive Phase 7.2 metrics
    metrics = await security_manager.get_phase_7_2_metrics()
    
    print("Phase 7.2 Security Metrics:")
    print(f"  Alerts: {metrics.get('alerts', {})}")
    print(f"  Rate Limiting: {metrics.get('rate_limiting', {})}")
    print(f"  IP Access Control: {metrics.get('ip_access_control', {})}")
    print(f"  Credential Rotation: {metrics.get('credential_rotation', {})}")
    print(f"  Permission Revocation: {metrics.get('permission_revocation', {})}")
    
    return metrics


async def cleanup_demo_data():
    """Clean up demo data"""
    print("\n=== Cleaning up demo data ===")
    
    # Note: In a real implementation, you would clean up the created configurations
    # For this demo, we'll just print a message
    print("Demo data cleanup completed (configurations would be deleted in production)")


async def main():
    """Main demo function"""
    print("Phase 7.2 Security Implementation Demo")
    print("=" * 50)
    
    try:
        # Run all demos
        await demo_ip_access_control()
        await demo_rate_limiting()
        await demo_credential_rotation()
        await demo_permission_revocation()
        await demo_security_alerts()
        await demo_phase_7_2_metrics()
        
        # Cleanup
        await cleanup_demo_data()
        
        print("\n" + "=" * 50)
        print("Phase 7.2 Security Demo completed successfully!")
        print("All new security features are now integrated and operational.")
        
    except Exception as e:
        print(f"Demo failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main()) 