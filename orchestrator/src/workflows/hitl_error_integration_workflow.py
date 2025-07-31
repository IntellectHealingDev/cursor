"""
HITL Error Integration Workflow for Phase 9.1.

This workflow integrates the HITL system with error handling,
providing human oversight for critical errors and automated
escalation procedures.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp_agent.workflows.workflow import Workflow
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..agents.hitl_manager import HITLManagerAgent
from ..agents.error_analysis import ErrorAnalysisAgent
from ..tools.hitl_notification_tools import HITLNotificationTools
from ..models.hitl import (
    HITLRequest, HITLResponse, HITLRequestType, HITLRequestSeverity,
    HITLRequestUrgency, HITLResponseType
)
from ..models.task import Task
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity


class HITLErrorIntegrationWorkflow(Workflow):
    """
    Workflow that integrates HITL system with error handling.
    
    This workflow provides:
    - Automatic HITL requests for critical errors
    - Error analysis integration with human review
    - Escalation procedures for unresolved errors
    - Cost monitoring and human intervention triggers
    """
    
    def __init__(self, name: str = "hitl_error_integration"):
        super().__init__(name=name)
        
        # Initialize components
        self.hitl_manager: Optional[HITLManagerAgent] = None
        self.error_analysis_agent: Optional[ErrorAnalysisAgent] = None
        self.notification_tools: Optional[HITLNotificationTools] = None
        
        # Workflow state
        self.active_error_requests: Dict[str, str] = {}  # error_id -> request_id
        self.escalation_history: Dict[str, List[Dict[str, Any]]] = {}
        self.cost_thresholds = {
            "critical": 100.0,  # $100 for critical errors
            "high": 50.0,       # $50 for high severity errors
            "medium": 25.0,     # $25 for medium severity errors
            "low": 10.0         # $10 for low severity errors
        }
    
    async def initialize(self):
        """Initialize the workflow components"""
        try:
            # Initialize HITL manager
            self.hitl_manager = HITLManagerAgent()
            await self.hitl_manager.initialize()
            
            # Initialize error analysis agent
            self.error_analysis_agent = ErrorAnalysisAgent()
            await self.error_analysis_agent.initialize()
            
            # Initialize notification tools
            self.notification_tools = HITLNotificationTools()
            await self.notification_tools.initialize()
            
            logger.info("HITL Error Integration Workflow initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize HITL Error Integration Workflow: {e}")
            raise
    
    async def handle_critical_error(self, error: Error, context: Dict[str, Any]) -> str:
        """Handle a critical error with HITL integration"""
        try:
            error_id = str(uuid.uuid4())
            
            # Create HITL request for critical error review
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.EMERGENCY,
                title=f"Critical Error Review - {error.code.value}",
                description=f"Critical error detected: {error.message}. Context: {context}",
                source_agent_id="error_analysis_agent",
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                timeout=timedelta(minutes=5),
                default_action="Halt system and initiate emergency procedures",
                context={
                    "error_id": error_id,
                    "error_code": error.code.value,
                    "error_message": error.message,
                    "error_severity": error.severity.value,
                    "context": context,
                    "workflow_id": self.id,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            # Store mapping
            self.active_error_requests[error_id] = request.id
            
            # Send escalation notification
            await self.notification_tools._send_escalation_notification({
                "request_id": request.id,
                "escalation_reason": f"Critical error: {error.message}",
                "urgency_level": "emergency",
                "additional_context": {
                    "error_id": error_id,
                    "error_code": error.code.value,
                    "impact": "System halt required"
                }
            })
            
            logger.warning(f"Critical error {error_id} escalated to HITL. Request ID: {request.id}")
            
            return f"Critical error {error_id} handled via HITL. Request ID: {request.id}"
            
        except Exception as e:
            logger.error(f"Error handling critical error: {e}")
            raise
    
    async def handle_high_severity_error(self, error: Error, context: Dict[str, Any]) -> str:
        """Handle a high severity error with HITL integration"""
        try:
            error_id = str(uuid.uuid4())
            
            # Perform error analysis first
            analysis_result = await self.error_analysis_agent.analyze_error(error, context)
            
            # Determine if human review is needed based on confidence
            if analysis_result.confidence_score < 0.7:
                # Create HITL request for error analysis review
                request = await self.hitl_manager.create_request(
                    request_type=HITLRequestType.REVIEW,
                    title=f"Error Analysis Review - {error.code.value}",
                    description=f"High severity error requires human review. Analysis confidence: {analysis_result.confidence_score}",
                    source_agent_id="error_analysis_agent",
                    severity=HITLRequestSeverity.HIGH,
                    urgency=HITLRequestUrgency.HIGH,
                    timeout=timedelta(minutes=15),
                    default_action="Proceed with automated analysis",
                    context={
                        "error_id": error_id,
                        "error_code": error.code.value,
                        "error_message": error.message,
                        "analysis_result": analysis_result.model_dump(),
                        "confidence_score": analysis_result.confidence_score,
                        "proposed_action": analysis_result.recommended_action,
                        "context": context
                    }
                )
                
                # Store mapping
                self.active_error_requests[error_id] = request.id
                
                logger.info(f"High severity error {error_id} sent for human review. Request ID: {request.id}")
                
                return f"High severity error {error_id} sent for human review. Request ID: {request.id}"
            else:
                # Proceed with automated analysis
                logger.info(f"High severity error {error_id} handled automatically. Confidence: {analysis_result.confidence_score}")
                return f"High severity error {error_id} handled automatically"
            
        except Exception as e:
            logger.error(f"Error handling high severity error: {e}")
            raise
    
    async def handle_cost_threshold_exceeded(self, task_id: str, cost: float, threshold: float) -> str:
        """Handle cost threshold exceeded with HITL integration"""
        try:
            # Create HITL request for cost review
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.DECISION,
                title=f"Cost Threshold Exceeded - Task {task_id}",
                description=f"Task {task_id} has exceeded cost threshold. Current cost: ${cost:.2f}, Threshold: ${threshold:.2f}",
                source_agent_id="cost_monitoring_agent",
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH,
                timeout=timedelta(minutes=10),
                default_action="Continue task with cost monitoring",
                context={
                    "task_id": task_id,
                    "current_cost": cost,
                    "threshold": threshold,
                    "excess_amount": cost - threshold,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            # Send notification
            await self.notification_tools._send_escalation_notification({
                "request_id": request.id,
                "escalation_reason": f"Cost threshold exceeded for task {task_id}",
                "urgency_level": "high",
                "additional_context": {
                    "task_id": task_id,
                    "cost": cost,
                    "threshold": threshold
                }
            })
            
            logger.warning(f"Cost threshold exceeded for task {task_id}. HITL request created: {request.id}")
            
            return f"Cost threshold exceeded for task {task_id}. HITL request ID: {request.id}"
            
        except Exception as e:
            logger.error(f"Error handling cost threshold exceeded: {e}")
            raise
    
    async def handle_stalemate_detection(self, affected_agents: List[str], stalemate_type: str, context: Dict[str, Any]) -> str:
        """Handle stalemate detection with HITL integration"""
        try:
            # Create HITL request for stalemate resolution
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.DECISION,
                title=f"Stalemate Resolution - {stalemate_type}",
                description=f"Stalemate detected of type {stalemate_type}. Affected agents: {', '.join(affected_agents)}",
                source_agent_id="stalemate_detection_agent",
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                timeout=timedelta(minutes=30),
                default_action="Halt affected tasks and report failure",
                context={
                    "stalemate_type": stalemate_type,
                    "affected_agents": affected_agents,
                    "stalemate_context": context,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            # Send escalation notification
            await self.notification_tools._send_escalation_notification({
                "request_id": request.id,
                "escalation_reason": f"Stalemate detected: {stalemate_type}",
                "urgency_level": "urgent",
                "additional_context": {
                    "stalemate_type": stalemate_type,
                    "affected_agents": affected_agents,
                    "impact": "System may be stuck in infinite loop"
                }
            })
            
            logger.warning(f"Stalemate {stalemate_type} detected. HITL request created: {request.id}")
            
            return f"Stalemate {stalemate_type} detected. HITL request ID: {request.id}"
            
        except Exception as e:
            logger.error(f"Error handling stalemate detection: {e}")
            raise
    
    async def process_hitl_response(self, request_id: str, response: HITLResponse) -> Dict[str, Any]:
        """Process a HITL response and take appropriate action"""
        try:
            # Get the original request
            request = await self.hitl_manager.get_request(request_id)
            if not request:
                raise ValueError(f"HITL request {request_id} not found")
            
            # Process based on response type
            if response.type == HITLResponseType.APPROVED:
                action_result = await self._execute_approved_action(request, response)
            elif response.type == HITLResponseType.REJECTED:
                action_result = await self._execute_rejected_action(request, response)
            elif response.type == HITLResponseType.MODIFIED:
                action_result = await self._execute_modified_action(request, response)
            elif response.type == HITLResponseType.DEFERRED:
                action_result = await self._execute_deferred_action(request, response)
            else:
                action_result = {"status": "unknown_response_type", "message": f"Unknown response type: {response.type}"}
            
            # Update escalation history
            if request_id not in self.escalation_history:
                self.escalation_history[request_id] = []
            
            self.escalation_history[request_id].append({
                "response": response.model_dump(),
                "action_result": action_result,
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # Remove from active requests if completed
            if response.type in [HITLResponseType.APPROVED, HITLResponseType.REJECTED]:
                for error_id, req_id in list(self.active_error_requests.items()):
                    if req_id == request_id:
                        del self.active_error_requests[error_id]
                        break
            
            logger.info(f"Processed HITL response for request {request_id}. Result: {action_result}")
            
            return action_result
            
        except Exception as e:
            logger.error(f"Error processing HITL response: {e}")
            raise
    
    async def _execute_approved_action(self, request: HITLRequest, response: HITLResponse) -> Dict[str, Any]:
        """Execute action for approved HITL response"""
        try:
            context = request.context
            
            if "error_id" in context:
                # Handle error-related request
                return await self._handle_error_approval(context, response)
            elif "task_id" in context:
                # Handle task-related request
                return await self._handle_task_approval(context, response)
            elif "stalemate_type" in context:
                # Handle stalemate-related request
                return await self._handle_stalemate_approval(context, response)
            else:
                return {"status": "approved", "message": "Generic approval executed"}
                
        except Exception as e:
            logger.error(f"Error executing approved action: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _execute_rejected_action(self, request: HITLRequest, response: HITLResponse) -> Dict[str, Any]:
        """Execute action for rejected HITL response"""
        try:
            context = request.context
            
            if "error_id" in context:
                # Handle error rejection
                return await self._handle_error_rejection(context, response)
            elif "task_id" in context:
                # Handle task rejection
                return await self._handle_task_rejection(context, response)
            else:
                return {"status": "rejected", "message": "Generic rejection executed"}
                
        except Exception as e:
            logger.error(f"Error executing rejected action: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _execute_modified_action(self, request: HITLRequest, response: HITLResponse) -> Dict[str, Any]:
        """Execute action for modified HITL response"""
        try:
            modifications = response.modifications or {}
            
            # Apply modifications to the original request context
            updated_context = {**request.context, **modifications}
            
            # Re-process with modified context
            return await self._execute_approved_action(request, response)
            
        except Exception as e:
            logger.error(f"Error executing modified action: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _execute_deferred_action(self, request: HITLRequest, response: HITLResponse) -> Dict[str, Any]:
        """Execute action for deferred HITL response"""
        try:
            # Schedule for later processing
            deferred_time = datetime.utcnow() + timedelta(hours=1)  # Default 1 hour deferral
            
            # Store deferred request
            if "deferred_requests" not in self.state.metadata:
                self.state.metadata["deferred_requests"] = []
            
            self.state.metadata["deferred_requests"].append({
                "request_id": request.id,
                "response": response.model_dump(),
                "deferred_until": deferred_time.isoformat(),
                "reason": response.reasoning or "Deferred by human operator"
            })
            
            return {"status": "deferred", "message": f"Request deferred until {deferred_time}"}
            
        except Exception as e:
            logger.error(f"Error executing deferred action: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _handle_error_approval(self, context: Dict[str, Any], response: HITLResponse) -> Dict[str, Any]:
        """Handle approval for error-related requests"""
        try:
            error_id = context.get("error_id")
            error_code = context.get("error_code")
            
            # Execute the approved action for the error
            if error_code == ErrorCode.CRITICAL_ERROR.value:
                return {"status": "approved", "action": "system_halt", "message": "System halt approved"}
            elif error_code == ErrorCode.HIGH_SEVERITY_ERROR.value:
                return {"status": "approved", "action": "continue_with_monitoring", "message": "Continue with enhanced monitoring"}
            else:
                return {"status": "approved", "action": "standard_recovery", "message": "Standard error recovery approved"}
                
        except Exception as e:
            logger.error(f"Error handling error approval: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _handle_task_approval(self, context: Dict[str, Any], response: HITLResponse) -> Dict[str, Any]:
        """Handle approval for task-related requests"""
        try:
            task_id = context.get("task_id")
            current_cost = context.get("current_cost", 0.0)
            
            return {
                "status": "approved",
                "action": "continue_task",
                "task_id": task_id,
                "message": f"Task {task_id} continuation approved despite cost ${current_cost:.2f}"
            }
            
        except Exception as e:
            logger.error(f"Error handling task approval: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _handle_stalemate_approval(self, context: Dict[str, Any], response: HITLResponse) -> Dict[str, Any]:
        """Handle approval for stalemate-related requests"""
        try:
            stalemate_type = context.get("stalemate_type")
            affected_agents = context.get("affected_agents", [])
            
            return {
                "status": "approved",
                "action": "resolve_stalemate",
                "stalemate_type": stalemate_type,
                "affected_agents": affected_agents,
                "message": f"Stalemate resolution approved for {stalemate_type}"
            }
            
        except Exception as e:
            logger.error(f"Error handling stalemate approval: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _handle_error_rejection(self, context: Dict[str, Any], response: HITLResponse) -> Dict[str, Any]:
        """Handle rejection for error-related requests"""
        try:
            error_id = context.get("error_id")
            
            return {
                "status": "rejected",
                "action": "halt_operation",
                "error_id": error_id,
                "message": f"Error handling rejected for {error_id}"
            }
            
        except Exception as e:
            logger.error(f"Error handling error rejection: {e}")
            return {"status": "error", "message": str(e)}
    
    async def _handle_task_rejection(self, context: Dict[str, Any], response: HITLResponse) -> Dict[str, Any]:
        """Handle rejection for task-related requests"""
        try:
            task_id = context.get("task_id")
            
            return {
                "status": "rejected",
                "action": "cancel_task",
                "task_id": task_id,
                "message": f"Task {task_id} cancelled due to cost concerns"
            }
            
        except Exception as e:
            logger.error(f"Error handling task rejection: {e}")
            return {"status": "error", "message": str(e)}
    
    async def get_workflow_status(self) -> Dict[str, Any]:
        """Get current workflow status"""
        try:
            return {
                "workflow_id": self.id,
                "active_error_requests": len(self.active_error_requests),
                "escalation_history_count": len(self.escalation_history),
                "deferred_requests_count": len(self.state.metadata.get("deferred_requests", [])),
                "cost_thresholds": self.cost_thresholds,
                "status": "active",
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting workflow status: {e}")
            return {"status": "error", "message": str(e)}
    
    async def cleanup(self):
        """Cleanup workflow resources"""
        try:
            if self.hitl_manager:
                await self.hitl_manager.cleanup()
            if self.error_analysis_agent:
                await self.error_analysis_agent.cleanup()
            if self.notification_tools:
                await self.notification_tools.cleanup()
                
            logger.info("HITL Error Integration Workflow cleaned up successfully")
            
        except Exception as e:
            logger.error(f"Error during workflow cleanup: {e}")


# Example usage and testing
async def test_hitl_error_integration():
    """Test the HITL error integration workflow"""
    workflow = HITLErrorIntegrationWorkflow()
    
    try:
        await workflow.initialize()
        
        # Test critical error handling
        critical_error = Error(
            code=ErrorCode.CRITICAL_ERROR,
            message="Database connection failed",
            severity=ErrorSeverity.CRITICAL
        )
        
        result = await workflow.handle_critical_error(critical_error, {"component": "database"})
        print(f"Critical error result: {result}")
        
        # Test cost threshold handling
        result = await workflow.handle_cost_threshold_exceeded("task_123", 75.0, 50.0)
        print(f"Cost threshold result: {result}")
        
        # Get workflow status
        status = await workflow.get_workflow_status()
        print(f"Workflow status: {status}")
        
    finally:
        await workflow.cleanup()


if __name__ == "__main__":
    asyncio.run(test_hitl_error_integration()) 