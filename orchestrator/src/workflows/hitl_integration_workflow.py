"""
HITL Integration Workflow for Phase 7.3.

This workflow integrates the HITL system with error handling, stalemate resolution,
and human oversight capabilities for critical system operations.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType
)
from ..agents.error_analysis import ErrorAnalysisAgent, ErrorAnalysisResult
from ..agents.hitl_manager import HITLManagerAgent
from ..agents.hitl_load_balancer import HITLLoadBalancerAgent
from ..utils.error_handling import Error, ErrorSeverity, ErrorCode


@activity.defn
async def monitor_errors_for_hitl() -> Dict[str, Any]:
    """Monitor errors and create HITL requests when needed"""
    try:
        error_agent = ErrorAnalysisAgent()
        await error_agent.initialize()
        
        # Get recent errors that need human review
        recent_errors = await error_agent._get_recent_errors(minutes=10)
        hitl_requests_created = []
        
        for error in recent_errors:
            # Skip if already analyzed
            if error.error_id in error_agent.analysis_history:
                continue
            
            # Perform triage
            triage_result = await error_agent._perform_triage(error)
            error_agent.analysis_history[error.error_id] = triage_result
            
            # Create HITL request if human review is needed
            if triage_result.requires_human_review:
                hitl_request = await error_agent._create_hitl_request_for_error(error, triage_result)
                hitl_requests_created.append({
                    "error_id": error.error_id,
                    "hitl_request": hitl_request,
                    "reason": "Low confidence analysis"
                })
            
            # Create critical error HITL for high severity errors
            if error.severity == ErrorSeverity.CRITICAL:
                critical_hitl = await error_agent._create_critical_error_hitl(error, triage_result)
                hitl_requests_created.append({
                    "error_id": error.error_id,
                    "hitl_request": critical_hitl,
                    "reason": "Critical error severity"
                })
        
        await error_agent.cleanup()
        
        return {
            "errors_analyzed": len(recent_errors),
            "hitl_requests_created": len(hitl_requests_created),
            "hitl_details": hitl_requests_created
        }
        
    except Exception as e:
        logger.error(f"Error in monitor_errors_for_hitl activity: {e}")
        raise


@activity.defn
async def detect_stalemates_and_escalate() -> Dict[str, Any]:
    """Detect stalemate conditions and create HITL requests for resolution"""
    try:
        error_agent = ErrorAnalysisAgent()
        await error_agent.initialize()
        
        # Check for stalemate conditions
        recent_errors = await error_agent._get_recent_errors(minutes=15)
        stalemate_requests = []
        
        # Detect infinite loops
        infinite_loop_agents = error_agent._detect_infinite_loops(recent_errors)
        if infinite_loop_agents:
            stalemate_request = await error_agent._create_stalemate_hitl("infinite_loop", infinite_loop_agents)
            stalemate_requests.append({
                "type": "infinite_loop",
                "affected_agents": infinite_loop_agents,
                "hitl_request": stalemate_request
            })
        
        # Detect resource exhaustion
        resource_exhaustion = error_agent._detect_resource_exhaustion(recent_errors)
        if resource_exhaustion:
            stalemate_request = await error_agent._create_stalemate_hitl("resource_exhaustion", resource_exhaustion)
            stalemate_requests.append({
                "type": "resource_exhaustion",
                "affected_agents": resource_exhaustion,
                "hitl_request": stalemate_request
            })
        
        # Detect conflicting decisions
        conflicting_decisions = error_agent._detect_conflicting_decisions(recent_errors)
        if conflicting_decisions:
            stalemate_request = await error_agent._create_stalemate_hitl("conflicting_decisions", conflicting_decisions)
            stalemate_requests.append({
                "type": "conflicting_decisions",
                "affected_agents": conflicting_decisions,
                "hitl_request": stalemate_request
            })
        
        await error_agent.cleanup()
        
        return {
            "stalemates_detected": len(stalemate_requests),
            "stalemate_details": stalemate_requests
        }
        
    except Exception as e:
        logger.error(f"Error in detect_stalemates_and_escalate activity: {e}")
        raise


@activity.defn
async def process_hitl_responses() -> Dict[str, Any]:
    """Process HITL responses and execute actions"""
    try:
        hitl_manager = HITLManagerAgent()
        await hitl_manager.initialize()
        
        # Get completed HITL requests
        completed_requests = await hitl_manager.get_requests_by_status(HITLRequestStatus.COMPLETED)
        processed_responses = []
        
        for request in completed_requests:
            # Get the response
            response = await hitl_manager.get_response(request.request_id)
            if not response:
                continue
            
            # Process based on request type
            if request.request_type == HITLRequestType.REVIEW:
                # Handle error analysis review
                result = await _handle_error_analysis_response(request, response)
                processed_responses.append({
                    "request_id": request.request_id,
                    "type": "error_analysis",
                    "action": result
                })
            
            elif request.request_type == HITLRequestType.DECISION:
                # Handle stalemate resolution
                result = await _handle_stalemate_response(request, response)
                processed_responses.append({
                    "request_id": request.request_id,
                    "type": "stalemate_resolution",
                    "action": result
                })
            
            elif request.request_type == HITLRequestType.EMERGENCY:
                # Handle critical error review
                result = await _handle_critical_error_response(request, response)
                processed_responses.append({
                    "request_id": request.request_id,
                    "type": "critical_error",
                    "action": result
                })
        
        await hitl_manager.cleanup()
        
        return {
            "responses_processed": len(processed_responses),
            "response_details": processed_responses
        }
        
    except Exception as e:
        logger.error(f"Error in process_hitl_responses activity: {e}")
        raise


@activity.defn
async def _handle_error_analysis_response(request: HITLRequest, response: HITLResponse) -> str:
    """Handle response to error analysis HITL request"""
    try:
        if response.response_type == HITLResponseType.APPROVED:
            # Execute the proposed action
            proposed_action = request.context.get("proposed_action", "Manual review required")
            logger.info(f"Executing approved action for error analysis: {proposed_action}")
            return f"Executed: {proposed_action}"
        
        elif response.response_type == HITLResponseType.MODIFIED:
            # Execute modified action
            modified_action = response.decision.get("modified_action", "Manual review required")
            logger.info(f"Executing modified action for error analysis: {modified_action}")
            return f"Executed modified: {modified_action}"
        
        elif response.response_type == HITLResponseType.REJECTED:
            # Create new task for manual investigation
            logger.info("Error analysis rejected - creating manual investigation task")
            return "Created manual investigation task"
        
        else:
            return "No action taken"
            
    except Exception as e:
        logger.error(f"Error handling error analysis response: {e}")
        return f"Error: {str(e)}"


@activity.defn
async def _handle_stalemate_response(request: HITLRequest, response: HITLResponse) -> str:
    """Handle response to stalemate resolution HITL request"""
    try:
        stalemate_type = request.context.get("stalemate_type", "unknown")
        affected_agents = request.context.get("affected_agents", [])
        
        if response.response_type == HITLResponseType.APPROVED:
            # Execute stalemate resolution
            resolution_action = response.decision.get("resolution_action", "halt_affected_tasks")
            
            if resolution_action == "halt_affected_tasks":
                # Halt affected agents
                for agent_id in affected_agents:
                    logger.info(f"Halting agent {agent_id} due to stalemate resolution")
                    # This would integrate with the agent management system
                
                return f"Halted {len(affected_agents)} agents due to {stalemate_type}"
            
            elif resolution_action == "restart_agents":
                # Restart affected agents
                for agent_id in affected_agents:
                    logger.info(f"Restarting agent {agent_id} due to stalemate resolution")
                    # This would integrate with the agent management system
                
                return f"Restarted {len(affected_agents)} agents due to {stalemate_type}"
            
            else:
                return f"Executed custom resolution: {resolution_action}"
        
        elif response.response_type == HITLResponseType.MODIFIED:
            # Execute modified resolution
            modified_action = response.decision.get("modified_action", "halt_affected_tasks")
            logger.info(f"Executing modified stalemate resolution: {modified_action}")
            return f"Executed modified resolution: {modified_action}"
        
        else:
            return "No stalemate resolution action taken"
            
    except Exception as e:
        logger.error(f"Error handling stalemate response: {e}")
        return f"Error: {str(e)}"


@activity.defn
async def _handle_critical_error_response(request: HITLRequest, response: HITLResponse) -> str:
    """Handle response to critical error review HITL request"""
    try:
        error_id = request.context.get("error_id", "unknown")
        recovery_options = request.context.get("recovery_options", [])
        
        if response.response_type == HITLResponseType.APPROVED:
            # Execute approved recovery action
            selected_recovery = response.decision.get("selected_recovery", "emergency_halt")
            
            if selected_recovery == "emergency_halt":
                logger.critical(f"Emergency halt initiated for critical error {error_id}")
                return "Emergency halt executed"
            
            elif selected_recovery in recovery_options:
                logger.info(f"Executing recovery option '{selected_recovery}' for error {error_id}")
                return f"Executed recovery: {selected_recovery}"
            
            else:
                logger.warning(f"Unknown recovery option '{selected_recovery}' for error {error_id}")
                return f"Unknown recovery option: {selected_recovery}"
        
        elif response.response_type == HITLResponseType.MODIFIED:
            # Execute modified recovery action
            modified_recovery = response.decision.get("modified_recovery", "emergency_halt")
            logger.info(f"Executing modified recovery '{modified_recovery}' for error {error_id}")
            return f"Executed modified recovery: {modified_recovery}"
        
        else:
            return "No critical error recovery action taken"
            
    except Exception as e:
        logger.error(f"Error handling critical error response: {e}")
        return f"Error: {str(e)}"


@activity.defn
async def escalate_urgent_hitl_requests() -> Dict[str, Any]:
    """Escalate urgent HITL requests that are approaching timeout"""
    try:
        hitl_manager = HITLManagerAgent()
        load_balancer = HITLLoadBalancerAgent()
        
        await hitl_manager.initialize()
        await load_balancer.initialize()
        
        # Get pending requests that are approaching timeout
        pending_requests = await hitl_manager.get_requests_by_status(HITLRequestStatus.PENDING)
        escalated_requests = []
        
        current_time = datetime.utcnow()
        
        for request in pending_requests:
            # Check if request is approaching timeout (within 5 minutes)
            time_until_timeout = request.timeout - (current_time - request.created_at)
            
            if time_until_timeout <= timedelta(minutes=5) and time_until_timeout > timedelta(0):
                # Escalate the request
                escalation_result = await load_balancer.escalate_request(request.request_id)
                escalated_requests.append({
                    "request_id": request.request_id,
                    "time_until_timeout": str(time_until_timeout),
                    "escalation_result": escalation_result
                })
        
        await hitl_manager.cleanup()
        await load_balancer.cleanup()
        
        return {
            "requests_escalated": len(escalated_requests),
            "escalation_details": escalated_requests
        }
        
    except Exception as e:
        logger.error(f"Error in escalate_urgent_hitl_requests activity: {e}")
        raise


@workflow.defn
class HITLIntegrationWorkflow:
    """
    Main workflow for HITL system integration.
    
    This workflow coordinates:
    1. Error monitoring and HITL request creation
    2. Stalemate detection and escalation
    3. HITL response processing
    4. Urgent request escalation
    """
    
    @workflow.run
    async def run(self, monitoring_interval_minutes: int = 5) -> Dict[str, Any]:
        """Run the HITL integration workflow"""
        workflow.logger.info("Starting HITL integration workflow")
        
        # Configure retry policy
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=30),
            maximum_interval=timedelta(minutes=5),
            maximum_attempts=3,
            non_retryable_error_types=[ValueError, TypeError]
        )
        
        # Start monitoring loop
        while True:
            try:
                # Monitor errors and create HITL requests
                error_monitoring_result = await workflow.execute_activity(
                    monitor_errors_for_hitl,
                    retry_policy=retry_policy,
                    start_to_close_timeout=timedelta(minutes=10)
                )
                
                workflow.logger.info(f"Error monitoring completed: {error_monitoring_result}")
                
                # Detect stalemates and escalate
                stalemate_result = await workflow.execute_activity(
                    detect_stalemates_and_escalate,
                    retry_policy=retry_policy,
                    start_to_close_timeout=timedelta(minutes=10)
                )
                
                workflow.logger.info(f"Stalemate detection completed: {stalemate_result}")
                
                # Process HITL responses
                response_result = await workflow.execute_activity(
                    process_hitl_responses,
                    retry_policy=retry_policy,
                    start_to_close_timeout=timedelta(minutes=15)
                )
                
                workflow.logger.info(f"HITL response processing completed: {response_result}")
                
                # Escalate urgent requests
                escalation_result = await workflow.execute_activity(
                    escalate_urgent_hitl_requests,
                    retry_policy=retry_policy,
                    start_to_close_timeout=timedelta(minutes=5)
                )
                
                workflow.logger.info(f"Urgent request escalation completed: {escalation_result}")
                
                # Wait for next monitoring cycle
                await workflow.sleep(timedelta(minutes=monitoring_interval_minutes))
                
            except Exception as e:
                workflow.logger.error(f"Error in HITL integration workflow: {e}")
                # Continue monitoring even if there's an error
                await workflow.sleep(timedelta(minutes=monitoring_interval_minutes))


@workflow.defn
class HITLEmergencyWorkflow:
    """
    Emergency workflow for immediate HITL escalation.
    
    This workflow is triggered for critical situations that require
    immediate human intervention.
    """
    
    @workflow.run
    async def run(self, emergency_type: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Run emergency HITL workflow"""
        workflow.logger.critical(f"Starting emergency HITL workflow for: {emergency_type}")
        
        # Create emergency HITL request
        hitl_manager = HITLManagerAgent()
        await hitl_manager.initialize()
        
        try:
            # Create emergency request
            emergency_request = await hitl_manager.create_request(
                request_type=HITLRequestType.EMERGENCY,
                title=f"EMERGENCY: {emergency_type}",
                description=f"Emergency situation detected: {emergency_type}. Immediate human intervention required.",
                source_agent_id="emergency_system",
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                timeout=timedelta(minutes=15),
                default_action="Execute emergency procedures",
                context={
                    "emergency_type": emergency_type,
                    "emergency_context": context,
                    "detection_time": datetime.utcnow().isoformat()
                }
            )
            
            workflow.logger.info(f"Emergency HITL request created: {emergency_request.request_id}")
            
            # Wait for response with shorter timeout
            response = await workflow.execute_activity(
                _wait_for_emergency_response,
                emergency_request.request_id,
                start_to_close_timeout=timedelta(minutes=20)
            )
            
            return {
                "emergency_type": emergency_type,
                "request_id": emergency_request.request_id,
                "response_received": response is not None,
                "response": response
            }
            
        finally:
            await hitl_manager.cleanup()


@activity.defn
async def _wait_for_emergency_response(request_id: str) -> Optional[Dict[str, Any]]:
    """Wait for emergency HITL response"""
    try:
        hitl_manager = HITLManagerAgent()
        await hitl_manager.initialize()
        
        # Wait for response with polling
        start_time = datetime.utcnow()
        timeout = timedelta(minutes=20)
        
        while datetime.utcnow() - start_time < timeout:
            request = await hitl_manager.get_request(request_id)
            
            if request.status == HITLRequestStatus.COMPLETED:
                response = await hitl_manager.get_response(request_id)
                return response.model_dump() if response else None
            
            elif request.status == HITLRequestStatus.TIMEOUT:
                logger.warning(f"Emergency HITL request {request_id} timed out")
                return None
            
            # Wait before polling again
            await asyncio.sleep(30)
        
        logger.warning(f"Emergency HITL request {request_id} timed out")
        return None
        
    except Exception as e:
        logger.error(f"Error waiting for emergency response: {e}")
        return None
    finally:
        await hitl_manager.cleanup() 