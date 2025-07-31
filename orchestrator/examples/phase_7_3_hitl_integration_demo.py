"""
Phase 7.3: HITL System Integration Demo

This demo showcases the enhanced HITL system integration features including:
1. HITL notification tools for escalation and operator delivery
2. Error analysis agent integration with HITL
3. Stalemate detection and resolution
4. Critical error human review
5. Emergency HITL workflow
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any
from loguru import logger

from src.tools.hitl_notification_tools import HITLNotificationTools
from src.agents.error_analysis import ErrorAnalysisAgent, ErrorAnalysisResult, AnalysisType
from src.workflows.hitl_integration_workflow import (
    HITLIntegrationWorkflow, HITLEmergencyWorkflow,
    monitor_errors_for_hitl, detect_stalemates_and_escalate
)
from src.models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType
)
from src.utils.error_handling import Error, ErrorSeverity, ErrorCode


class Phase73HITLIntegrationDemo:
    """Demo class for Phase 7.3 HITL integration features"""
    
    def __init__(self):
        self.notification_tools = None
        self.error_agent = None
        self.demo_results = {}
    
    async def initialize(self):
        """Initialize demo components"""
        logger.info("Initializing Phase 7.3 HITL Integration Demo...")
        
        # Initialize HITL notification tools
        self.notification_tools = HITLNotificationTools()
        await self.notification_tools.initialize()
        
        # Initialize error analysis agent
        self.error_agent = ErrorAnalysisAgent()
        await self.error_agent.initialize()
        
        logger.info("Demo components initialized successfully")
    
    async def cleanup(self):
        """Cleanup demo components"""
        if self.notification_tools:
            await self.notification_tools.cleanup()
        if self.error_agent:
            await self.error_agent.cleanup()
        logger.info("Demo cleanup completed")
    
    async def demo_hitl_notification_tools(self):
        """Demo HITL notification tools functionality"""
        logger.info("=== Demo: HITL Notification Tools ===")
        
        # Demo 1: Escalation notification
        logger.info("1. Testing escalation notification...")
        escalation_result = await self.notification_tools._send_escalation_notification({
            "request_id": "demo-request-123",
            "escalation_reason": "Demo escalation for testing",
            "urgency_level": "high",
            "additional_context": {"demo": True, "phase": "7.3"}
        })
        logger.info(f"Escalation result: {escalation_result}")
        
        # Demo 2: Operator notification delivery
        logger.info("2. Testing operator notification delivery...")
        operator_result = await self.notification_tools._notify_operator_delivery({
            "request_id": "demo-request-123",
            "operator_id": "demo-operator-1",
            "notification_type": "new_request",
            "message": "Demo notification for Phase 7.3 testing"
        })
        logger.info(f"Operator notification result: {operator_result}")
        
        # Demo 3: Error analysis HITL creation
        logger.info("3. Testing error analysis HITL creation...")
        error_analysis_result = await self.notification_tools._create_error_analysis_hitl({
            "error_id": "demo-error-456",
            "analysis_result": {
                "analysis_type": "triage",
                "confidence_score": 0.4,
                "root_cause": "Demo root cause",
                "recovery_actions": ["retry", "restart"]
            },
            "confidence_score": 0.4,
            "proposed_action": "Manual review required due to low confidence",
            "timeout_minutes": 30
        })
        logger.info(f"Error analysis HITL result: {error_analysis_result}")
        
        # Demo 4: Stalemate resolution HITL creation
        logger.info("4. Testing stalemate resolution HITL creation...")
        stalemate_result = await self.notification_tools._create_stalemate_resolution_hitl({
            "stalemate_type": "infinite_loop",
            "affected_agents": ["demo-agent-1", "demo-agent-2"],
            "stalemate_context": {
                "detection_time": datetime.utcnow().isoformat(),
                "error_count": 15,
                "stalemate_type": "infinite_loop"
            },
            "attempted_resolutions": [
                "Automatic retry",
                "Error analysis",
                "Recovery strategy execution"
            ],
            "timeout_minutes": 60
        })
        logger.info(f"Stalemate resolution HITL result: {stalemate_result}")
        
        # Demo 5: Critical error review HITL creation
        logger.info("5. Testing critical error review HITL creation...")
        critical_error_result = await self.notification_tools._create_critical_error_review_hitl({
            "error_id": "demo-critical-error-789",
            "error_severity": "critical",
            "error_context": {
                "endpoint": "/api/critical",
                "status_code": 500,
                "user_impact": "high"
            },
            "impact_assessment": "Critical error affecting production system",
            "recovery_options": [
                "emergency_halt",
                "rollback_deployment",
                "restart_services"
            ],
            "timeout_minutes": 45
        })
        logger.info(f"Critical error review HITL result: {critical_error_result}")
        
        self.demo_results["notification_tools"] = {
            "escalation": escalation_result,
            "operator_notification": operator_result,
            "error_analysis_hitl": error_analysis_result,
            "stalemate_resolution_hitl": stalemate_result,
            "critical_error_review_hitl": critical_error_result
        }
    
    async def demo_error_analysis_hitl_integration(self):
        """Demo error analysis agent HITL integration"""
        logger.info("=== Demo: Error Analysis Agent HITL Integration ===")
        
        # Create test errors
        test_errors = [
            Error(
                error_id="demo-api-error-1",
                error_code=ErrorCode.API_ERROR,
                severity=ErrorSeverity.HIGH,
                message="High severity API error in demo",
                source_agent_id="demo-api-agent",
                details={"endpoint": "/api/demo", "status_code": 500}
            ),
            Error(
                error_id="demo-critical-error-1",
                error_code=ErrorCode.SECURITY_ERROR,
                severity=ErrorSeverity.CRITICAL,
                message="Critical security error in demo",
                source_agent_id="demo-security-agent",
                details={"vulnerability": "demo_vuln", "risk_level": "critical"}
            ),
            Error(
                error_id="demo-resource-error-1",
                error_code=ErrorCode.RESOURCE_ERROR,
                severity=ErrorSeverity.MEDIUM,
                message="Resource exhaustion in demo",
                source_agent_id="demo-resource-agent",
                details={"resource": "memory", "usage": "95%"}
            )
        ]
        
        # Demo error triage and HITL integration
        for i, error in enumerate(test_errors, 1):
            logger.info(f"{i}. Processing error: {error.error_id}")
            
            # Perform triage
            triage_result = await self.error_agent._perform_triage(error)
            logger.info(f"   Triage confidence: {triage_result.confidence_score}")
            logger.info(f"   Requires human review: {triage_result.requires_human_review}")
            
            # Create HITL request if needed
            if triage_result.requires_human_review:
                logger.info(f"   Creating HITL request for {error.error_id}...")
                with patch.object(self.error_agent, 'call_tool') as mock_call_tool:
                    mock_call_tool.return_value = f"HITL request created for {error.error_id}"
                    await self.error_agent._create_hitl_request_for_error(error, triage_result)
                    logger.info(f"   HITL request created successfully")
            
            # Create critical error HITL for critical errors
            if error.severity == ErrorSeverity.CRITICAL:
                logger.info(f"   Creating critical error HITL for {error.error_id}...")
                with patch.object(self.error_agent, 'call_tool') as mock_call_tool:
                    mock_call_tool.return_value = f"Critical error HITL created for {error.error_id}"
                    await self.error_agent._create_critical_error_hitl(error, triage_result)
                    logger.info(f"   Critical error HITL created successfully")
        
        # Demo stalemate detection
        logger.info("6. Testing stalemate detection...")
        
        # Create multiple errors from same agent (simulating infinite loop)
        loop_errors = [
            Error(
                error_id=f"loop-error-{i}",
                error_code=ErrorCode.API_ERROR,
                severity=ErrorSeverity.MEDIUM,
                message="Repeated API error",
                source_agent_id="stuck-demo-agent",
                details={"attempt": i}
            ) for i in range(6)  # More than 5 errors
        ]
        
        # Detect infinite loops
        infinite_loop_agents = self.error_agent._detect_infinite_loops(loop_errors)
        logger.info(f"   Detected infinite loop agents: {infinite_loop_agents}")
        
        if infinite_loop_agents:
            logger.info("   Creating stalemate resolution HITL...")
            with patch.object(self.error_agent, 'call_tool') as mock_call_tool:
                mock_call_tool.return_value = "Stalemate HITL created for stuck-demo-agent"
                await self.error_agent._create_stalemate_hitl("infinite_loop", infinite_loop_agents)
                logger.info("   Stalemate resolution HITL created successfully")
        
        self.demo_results["error_analysis_integration"] = {
            "errors_processed": len(test_errors),
            "infinite_loop_agents_detected": infinite_loop_agents,
            "triage_results": [result.confidence_score for result in [await self.error_agent._perform_triage(error) for error in test_errors]]
        }
    
    async def demo_hitl_integration_workflow(self):
        """Demo HITL integration workflow activities"""
        logger.info("=== Demo: HITL Integration Workflow ===")
        
        # Demo 1: Error monitoring for HITL
        logger.info("1. Testing error monitoring for HITL...")
        with patch('src.workflows.hitl_integration_workflow.ErrorAnalysisAgent') as mock_agent_class:
            mock_agent = Mock()
            mock_agent._get_recent_errors.return_value = []
            mock_agent.analysis_history = {}
            mock_agent._perform_triage = AsyncMock()
            mock_agent._create_hitl_request_for_error = AsyncMock()
            mock_agent._create_critical_error_hitl = AsyncMock()
            mock_agent.cleanup = AsyncMock()
            mock_agent_class.return_value = mock_agent
            
            monitoring_result = await monitor_errors_for_hitl()
            logger.info(f"   Monitoring result: {monitoring_result}")
        
        # Demo 2: Stalemate detection and escalation
        logger.info("2. Testing stalemate detection and escalation...")
        with patch('src.workflows.hitl_integration_workflow.ErrorAnalysisAgent') as mock_agent_class:
            mock_agent = Mock()
            mock_agent._get_recent_errors.return_value = []
            mock_agent._detect_infinite_loops.return_value = ["demo-stuck-agent"]
            mock_agent._detect_resource_exhaustion.return_value = []
            mock_agent._detect_conflicting_decisions.return_value = []
            mock_agent._create_stalemate_hitl = AsyncMock()
            mock_agent.cleanup = AsyncMock()
            mock_agent_class.return_value = mock_agent
            
            stalemate_result = await detect_stalemates_and_escalate()
            logger.info(f"   Stalemate detection result: {stalemate_result}")
        
        self.demo_results["workflow_integration"] = {
            "error_monitoring": monitoring_result,
            "stalemate_detection": stalemate_result
        }
    
    async def demo_emergency_hitl_workflow(self):
        """Demo emergency HITL workflow"""
        logger.info("=== Demo: Emergency HITL Workflow ===")
        
        # Demo emergency workflow creation
        logger.info("1. Testing emergency HITL workflow...")
        
        emergency_context = {
            "system": "demo-system",
            "severity": "critical",
            "affected_components": ["api-gateway", "database"],
            "user_impact": "complete_outage"
        }
        
        with patch('src.workflows.hitl_integration_workflow.HITLManagerAgent') as mock_manager_class:
            mock_manager = Mock()
            mock_request = Mock()
            mock_request.request_id = "emergency-demo-123"
            mock_manager.create_request = AsyncMock(return_value=mock_request)
            mock_manager.cleanup = AsyncMock()
            mock_manager_class.return_value = mock_manager
            
            # Test emergency response waiting
            from src.workflows.hitl_integration_workflow import _wait_for_emergency_response
            
            with patch('src.workflows.hitl_integration_workflow.HITLManagerAgent') as mock_wait_manager:
                mock_wait_manager_instance = Mock()
                mock_wait_manager_instance.get_request.return_value = Mock(status=HITLRequestStatus.COMPLETED)
                mock_wait_manager_instance.get_response.return_value = Mock(model_dump=lambda: {
                    "response_type": "approved",
                    "decision": {"selected_recovery": "emergency_halt"}
                })
                mock_wait_manager_instance.cleanup = AsyncMock()
                mock_wait_manager.return_value = mock_wait_manager_instance
                
                emergency_response = await _wait_for_emergency_response("emergency-demo-123")
                logger.info(f"   Emergency response: {emergency_response}")
        
        self.demo_results["emergency_workflow"] = {
            "emergency_context": emergency_context,
            "emergency_response": emergency_response
        }
    
    async def demo_notification_status_tracking(self):
        """Demo notification status tracking"""
        logger.info("=== Demo: Notification Status Tracking ===")
        
        # Add test notifications
        test_notifications = [
            {
                "notification_id": "demo-notification-1",
                "status": "sent",
                "timestamp": datetime.utcnow().isoformat()
            },
            {
                "notification_id": "demo-notification-2",
                "status": "pending",
                "timestamp": datetime.utcnow().isoformat()
            }
        ]
        
        for notification in test_notifications:
            self.notification_tools.notification_history[notification["notification_id"]] = notification
        
        # Demo status retrieval
        logger.info("1. Testing notification status retrieval...")
        for notification_id in ["demo-notification-1", "demo-notification-2"]:
            status_result = await self.notification_tools._get_notification_status({
                "notification_id": notification_id
            })
            logger.info(f"   {notification_id}: {status_result}")
        
        # Demo notification cancellation
        logger.info("2. Testing notification cancellation...")
        cancel_result = await self.notification_tools._cancel_notification({
            "notification_id": "demo-notification-2",
            "reason": "Demo cancellation test"
        })
        logger.info(f"   Cancellation result: {cancel_result}")
        
        self.demo_results["notification_tracking"] = {
            "notifications_added": len(test_notifications),
            "cancellation_result": cancel_result
        }
    
    async def run_full_demo(self):
        """Run the complete Phase 7.3 HITL integration demo"""
        logger.info("Starting Phase 7.3 HITL Integration Demo")
        logger.info("=" * 60)
        
        try:
            await self.initialize()
            
            # Run all demo sections
            await self.demo_hitl_notification_tools()
            await self.demo_error_analysis_hitl_integration()
            await self.demo_hitl_integration_workflow()
            await self.demo_emergency_hitl_workflow()
            await self.demo_notification_status_tracking()
            
            # Display demo summary
            await self.display_demo_summary()
            
        except Exception as e:
            logger.error(f"Demo failed: {e}")
            raise
        finally:
            await self.cleanup()
    
    async def display_demo_summary(self):
        """Display demo summary"""
        logger.info("=" * 60)
        logger.info("Phase 7.3 HITL Integration Demo Summary")
        logger.info("=" * 60)
        
        summary = {
            "demo_timestamp": datetime.utcnow().isoformat(),
            "phase": "7.3",
            "features_demonstrated": [
                "HITL notification tools",
                "Error analysis agent HITL integration",
                "Stalemate detection and resolution",
                "Critical error human review",
                "Emergency HITL workflow",
                "Notification status tracking"
            ],
            "results": self.demo_results
        }
        
        logger.info("Demo completed successfully!")
        logger.info(f"Features demonstrated: {len(summary['features_demonstrated'])}")
        logger.info(f"Total demo results: {len(self.demo_results)}")
        
        # Save demo results to file
        with open("phase_7_3_demo_results.json", "w") as f:
            json.dump(summary, f, indent=2, default=str)
        
        logger.info("Demo results saved to phase_7_3_demo_results.json")


# Import required for mocking
from unittest.mock import Mock, AsyncMock, patch


async def main():
    """Main demo function"""
    demo = Phase73HITLIntegrationDemo()
    await demo.run_full_demo()


if __name__ == "__main__":
    asyncio.run(main()) 