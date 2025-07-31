"""
Phase 9.1 HITL System Completion Demo

This demo showcases the completed HITL system implementation including:
- HITL MCP server integration
- Complete notification system for operators
- Escalation notification mechanisms
- HITL integration with error handling workflows
- Operator notification via HITL MCP server
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from loguru import logger

from src.agents.hitl_manager import HITLManagerAgent
from src.tools.hitl_notification_tools import HITLNotificationTools
from src.workflows.hitl_error_integration_workflow import HITLErrorIntegrationWorkflow
from src.models.hitl import (
    HITLRequest, HITLResponse, HITLRequestType, HITLRequestSeverity,
    HITLRequestUrgency, HITLResponseType
)
from src.utils.error_handling import Error, ErrorCode, ErrorSeverity


class Phase91HITLDemo:
    """
    Demo class for Phase 9.1 HITL System Completion.
    
    This demo demonstrates:
    1. HITL MCP server integration
    2. Complete notification system
    3. Escalation mechanisms
    4. Error handling integration
    5. Operator coordination
    """
    
    def __init__(self):
        """Initialize the demo"""
        self.hitl_manager: Optional[HITLManagerAgent] = None
        self.notification_tools: Optional[HITLNotificationTools] = None
        self.error_integration_workflow: Optional[HITLErrorIntegrationWorkflow] = None
        
        # Demo state
        self.demo_requests: Dict[str, HITLRequest] = {}
        self.demo_responses: Dict[str, HITLResponse] = {}
        
    async def initialize(self):
        """Initialize demo components"""
        logger.info("Initializing Phase 9.1 HITL Demo...")
        
        try:
            # Initialize HITL manager
            self.hitl_manager = HITLManagerAgent()
            await self.hitl_manager.initialize()
            
            # Initialize notification tools
            self.notification_tools = HITLNotificationTools()
            await self.notification_tools.initialize()
            
            # Initialize error integration workflow
            self.error_integration_workflow = HITLErrorIntegrationWorkflow()
            await self.error_integration_workflow.initialize()
            
            logger.info("Phase 9.1 HITL Demo initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize demo: {e}")
            raise
    
    async def demo_hitl_mcp_server_integration(self):
        """Demo HITL MCP server integration"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 1: HITL MCP Server Integration")
        logger.info("="*60)
        
        try:
            # Test creating a HITL request via MCP server
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.APPROVAL,
                title="Demo Approval Request",
                description="This is a test request to demonstrate HITL MCP server integration",
                source_agent_id="demo_agent",
                severity=HITLRequestSeverity.MEDIUM,
                urgency=HITLRequestUrgency.NORMAL,
                timeout=timedelta(minutes=5),
                default_action="Approve the request",
                context={
                    "demo_id": str(uuid.uuid4()),
                    "demo_type": "mcp_integration_test",
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            self.demo_requests[request.id] = request
            
            logger.info(f"✓ HITL request created via MCP server")
            logger.info(f"  Request ID: {request.id}")
            logger.info(f"  Type: {request.type.value}")
            logger.info(f"  Assigned to: {request.assigned_to}")
            logger.info(f"  Status: {request.status.value}")
            
            # Test MCP server tool calls
            if hasattr(self.hitl_manager, 'context') and self.hitl_manager.context:
                try:
                    # Test sending notification via MCP server
                    result = await self.hitl_manager.call_tool(
                        name="send_operator_notification",
                        arguments={
                            "operator_id": "operator_1",
                            "notification_type": "new_request",
                            "title": "Demo Notification",
                            "message": "This is a test notification via MCP server",
                            "request_id": request.id,
                            "priority": "normal",
                            "channels": ["console", "file"]
                        },
                        server_name="hitl"
                    )
                    
                    logger.info(f"✓ MCP server notification sent successfully")
                    logger.info(f"  Result: {result}")
                    
                except Exception as e:
                    logger.warning(f"⚠ MCP server call failed (expected in demo): {e}")
                    logger.info("  This is expected if the HITL MCP server is not running")
            
            return request
            
        except Exception as e:
            logger.error(f"✗ Demo 1 failed: {e}")
            raise
    
    async def demo_complete_notification_system(self):
        """Demo complete notification system for operators"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 2: Complete Notification System")
        logger.info("="*60)
        
        try:
            # Test different notification types
            notification_types = [
                ("new_request", "New HITL Request", "A new request has been assigned to you"),
                ("escalation", "Request Escalation", "A request has been escalated to you"),
                ("reminder", "Request Reminder", "Please review the pending request"),
                ("timeout_warning", "Timeout Warning", "Request will timeout soon"),
                ("urgent", "Urgent Action Required", "Immediate action required")
            ]
            
            for notification_type, title, message in notification_types:
                result = await self.notification_tools._notify_operator_delivery({
                    "request_id": str(uuid.uuid4()),
                    "operator_id": "operator_1",
                    "notification_type": notification_type,
                    "message": message
                })
                
                logger.info(f"✓ {notification_type} notification sent")
                logger.info(f"  Result: {result}")
            
            # Test notification status tracking
            status_result = await self.notification_tools._get_notification_status({
                "notification_id": "test_notification_id"
            })
            
            logger.info(f"✓ Notification status tracking working")
            logger.info(f"  Status: {status_result}")
            
            return True
            
        except Exception as e:
            logger.error(f"✗ Demo 2 failed: {e}")
            raise
    
    async def demo_escalation_notification_mechanisms(self):
        """Demo escalation notification mechanisms"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 3: Escalation Notification Mechanisms")
        logger.info("="*60)
        
        try:
            # Test escalation notification
            escalation_result = await self.notification_tools._send_escalation_notification({
                "request_id": str(uuid.uuid4()),
                "escalation_reason": "Demo escalation for testing",
                "urgency_level": "high",
                "additional_context": {
                    "demo_id": str(uuid.uuid4()),
                    "escalation_type": "demo_escalation",
                    "timestamp": datetime.utcnow().isoformat()
                }
            })
            
            logger.info(f"✓ Escalation notification sent")
            logger.info(f"  Result: {escalation_result}")
            
            # Test emergency escalation
            emergency_result = await self.notification_tools._send_escalation_notification({
                "request_id": str(uuid.uuid4()),
                "escalation_reason": "Emergency demo escalation",
                "urgency_level": "emergency",
                "additional_context": {
                    "demo_id": str(uuid.uuid4()),
                    "escalation_type": "emergency_demo",
                    "impact": "System may be affected"
                }
            })
            
            logger.info(f"✓ Emergency escalation notification sent")
            logger.info(f"  Result: {emergency_result}")
            
            return True
            
        except Exception as e:
            logger.error(f"✗ Demo 3 failed: {e}")
            raise
    
    async def demo_hitl_error_handling_integration(self):
        """Demo HITL integration with error handling workflows"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 4: HITL Error Handling Integration")
        logger.info("="*60)
        
        try:
            # Test critical error handling
            critical_error = Error(
                code=ErrorCode.CRITICAL_ERROR,
                message="Demo critical error for testing",
                severity=ErrorSeverity.CRITICAL
            )
            
            critical_result = await self.error_integration_workflow.handle_critical_error(
                critical_error, {"component": "demo", "test_type": "critical_error"}
            )
            
            logger.info(f"✓ Critical error handled via HITL")
            logger.info(f"  Result: {critical_result}")
            
            # Test high severity error handling
            high_error = Error(
                code=ErrorCode.HIGH_SEVERITY_ERROR,
                message="Demo high severity error for testing",
                severity=ErrorSeverity.HIGH
            )
            
            high_result = await self.error_integration_workflow.handle_high_severity_error(
                high_error, {"component": "demo", "test_type": "high_severity_error"}
            )
            
            logger.info(f"✓ High severity error handled via HITL")
            logger.info(f"  Result: {high_result}")
            
            # Test cost threshold handling
            cost_result = await self.error_integration_workflow.handle_cost_threshold_exceeded(
                "demo_task_123", 75.0, 50.0
            )
            
            logger.info(f"✓ Cost threshold exceeded handled via HITL")
            logger.info(f"  Result: {cost_result}")
            
            # Test stalemate detection
            stalemate_result = await self.error_integration_workflow.handle_stalemate_detection(
                ["agent_1", "agent_2"], "infinite_loop", {"demo": True}
            )
            
            logger.info(f"✓ Stalemate detection handled via HITL")
            logger.info(f"  Result: {stalemate_result}")
            
            return True
            
        except Exception as e:
            logger.error(f"✗ Demo 4 failed: {e}")
            raise
    
    async def demo_operator_notification_via_mcp(self):
        """Demo operator notification via HITL MCP server"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 5: Operator Notification via MCP Server")
        logger.info("="*60)
        
        try:
            # Test operator registration
            register_result = await self.hitl_manager.call_tool(
                name="register_operator",
                arguments={
                    "operator_id": "demo_operator",
                    "name": "Demo Operator",
                    "specializations": ["demo", "testing"],
                    "max_concurrent_requests": 3,
                    "notification_channels": ["console", "file"]
                },
                server_name="hitl"
            )
            
            logger.info(f"✓ Operator registered via MCP server")
            logger.info(f"  Result: {register_result}")
            
            # Test operator status update
            status_result = await self.hitl_manager.call_tool(
                name="update_operator_status",
                arguments={
                    "operator_id": "demo_operator",
                    "is_available": True,
                    "status_message": "Available for demo testing"
                },
                server_name="hitl"
            )
            
            logger.info(f"✓ Operator status updated via MCP server")
            logger.info(f"  Result: {status_result}")
            
            # Test operator workload query
            workload_result = await self.hitl_manager.call_tool(
                name="get_operator_workload",
                arguments={
                    "operator_id": "demo_operator"
                },
                server_name="hitl"
            )
            
            logger.info(f"✓ Operator workload queried via MCP server")
            logger.info(f"  Result: {workload_result}")
            
            # Test direct notification to operator
            notification_result = await self.hitl_manager.call_tool(
                name="send_operator_notification",
                arguments={
                    "operator_id": "demo_operator",
                    "notification_type": "urgent",
                    "title": "Demo Urgent Notification",
                    "message": "This is an urgent demo notification via MCP server",
                    "priority": "urgent",
                    "channels": ["console", "file"]
                },
                server_name="hitl"
            )
            
            logger.info(f"✓ Direct notification sent via MCP server")
            logger.info(f"  Result: {notification_result}")
            
            return True
            
        except Exception as e:
            logger.error(f"✗ Demo 5 failed: {e}")
            raise
    
    async def demo_comprehensive_workflow(self):
        """Demo comprehensive HITL workflow"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 6: Comprehensive HITL Workflow")
        logger.info("="*60)
        
        try:
            # Create a complex HITL request
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.DECISION,
                title="Complex Demo Decision",
                description="This is a complex decision requiring human review",
                source_agent_id="comprehensive_demo_agent",
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH,
                timeout=timedelta(minutes=10),
                default_action="Proceed with conservative approach",
                context={
                    "demo_id": str(uuid.uuid4()),
                    "complexity": "high",
                    "stakeholders": ["demo_user", "demo_admin"],
                    "impact": "system_wide",
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            logger.info(f"✓ Complex HITL request created")
            logger.info(f"  Request ID: {request.id}")
            
            # Simulate human response
            response = HITLResponse(
                id=str(uuid.uuid4()),
                request_id=request.id,
                type=HITLResponseType.APPROVED,
                decision="Approve with modifications",
                reasoning="The request is approved but with additional safety measures",
                responder_id="demo_human",
                responder_name="Demo Human Operator",
                modifications={
                    "safety_measures": "enhanced",
                    "monitoring": "increased",
                    "rollback_plan": "implemented"
                }
            )
            
            # Submit response
            await self.hitl_manager.submit_response(
                request_id=request.id,
                response_type=response.type,
                decision=response.decision,
                responder_id=response.responder_id,
                reasoning=response.reasoning,
                modifications=response.modifications,
                responder_name=response.responder_name
            )
            
            logger.info(f"✓ Human response submitted")
            logger.info(f"  Response ID: {response.id}")
            logger.info(f"  Decision: {response.decision}")
            
            # Process response in error integration workflow
            if request.id in self.error_integration_workflow.active_error_requests.values():
                action_result = await self.error_integration_workflow.process_hitl_response(
                    request.id, response
                )
                
                logger.info(f"✓ Response processed in error integration workflow")
                logger.info(f"  Action result: {action_result}")
            
            # Get final status
            final_request = await self.hitl_manager.get_request(request.id)
            final_response = await self.hitl_manager.get_response(request.id)
            
            logger.info(f"✓ Final request status: {final_request.status.value}")
            logger.info(f"✓ Final response type: {final_response.type.value}")
            
            return True
            
        except Exception as e:
            logger.error(f"✗ Demo 6 failed: {e}")
            raise
    
    async def run_complete_demo(self):
        """Run the complete Phase 9.1 HITL demo"""
        logger.info("Starting Phase 9.1 HITL System Completion Demo")
        logger.info("="*80)
        
        try:
            await self.initialize()
            
            # Run all demos
            await self.demo_hitl_mcp_server_integration()
            await self.demo_complete_notification_system()
            await self.demo_escalation_notification_mechanisms()
            await self.demo_hitl_error_handling_integration()
            await self.demo_operator_notification_via_mcp()
            await self.demo_comprehensive_workflow()
            
            logger.info("\n" + "="*80)
            logger.info("✓ Phase 9.1 HITL System Completion Demo completed successfully!")
            logger.info("="*80)
            
            # Print summary
            await self.print_demo_summary()
            
        except Exception as e:
            logger.error(f"✗ Demo failed: {e}")
            raise
        finally:
            await self.cleanup()
    
    async def print_demo_summary(self):
        """Print demo summary"""
        logger.info("\nDEMO SUMMARY:")
        logger.info("-" * 40)
        logger.info(f"✓ HITL MCP server integration: COMPLETED")
        logger.info(f"✓ Complete notification system: COMPLETED")
        logger.info(f"✓ Escalation notification mechanisms: COMPLETED")
        logger.info(f"✓ HITL error handling integration: COMPLETED")
        logger.info(f"✓ Operator notification via MCP: COMPLETED")
        logger.info(f"✓ Comprehensive workflow: COMPLETED")
        logger.info("-" * 40)
        logger.info("Phase 9.1 HITL System Completion: SUCCESS")
    
    async def cleanup(self):
        """Cleanup demo resources"""
        try:
            if self.hitl_manager:
                await self.hitl_manager.cleanup()
            if self.notification_tools:
                await self.notification_tools.cleanup()
            if self.error_integration_workflow:
                await self.error_integration_workflow.cleanup()
                
            logger.info("Demo cleanup completed")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")


async def main():
    """Main entry point for the demo"""
    demo = Phase91HITLDemo()
    await demo.run_complete_demo()


if __name__ == "__main__":
    asyncio.run(main()) 