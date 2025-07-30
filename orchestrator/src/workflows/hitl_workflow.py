"""
HITL Workflow for Phase 6.1.

This workflow provides durable execution for Human-in-the-Loop operations
using Temporal, ensuring reliability and fault tolerance.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy
from dataclasses import dataclass

from ..models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType,
    HITLRequestContext, HITLRequestSummary
)
from ..agents.hitl_manager import HITLManagerAgent
from ..agents.hitl_load_balancer import HITLLoadBalancerAgent, LoadBalancingStrategy
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity


@dataclass
class HITLWorkflowInput:
    """Input for HITL workflow"""
    request_type: HITLRequestType
    title: str
    description: str
    source_agent_id: str
    severity: Optional[HITLRequestSeverity] = None
    urgency: Optional[HITLRequestUrgency] = None
    timeout: Optional[timedelta] = None
    default_action: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    source_task_id: Optional[str] = None
    source_workflow_id: Optional[str] = None
    tags: Optional[List[str]] = None
    workflow_id: Optional[str] = None


@dataclass
class HITLWorkflowOutput:
    """Output from HITL workflow"""
    request_id: str
    status: HITLRequestStatus
    response: Optional[HITLResponse] = None
    summary: Optional[HITLRequestSummary] = None
    error: Optional[str] = None


@activity.defn
async def create_hitl_request_activity(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """Activity to create a HITL request"""
    try:
        # Initialize HITL manager
        hitl_manager = HITLManagerAgent()
        await hitl_manager.start()
        
        # Create request
        request = await hitl_manager.create_request(
            request_type=HITLRequestType(input_data["request_type"]),
            title=input_data["title"],
            description=input_data["description"],
            source_agent_id=input_data["source_agent_id"],
            severity=HITLRequestSeverity(input_data["severity"]) if input_data.get("severity") else None,
            urgency=HITLRequestUrgency(input_data["urgency"]) if input_data.get("urgency") else None,
            timeout=timedelta(seconds=input_data["timeout_seconds"]) if input_data.get("timeout_seconds") else None,
            default_action=input_data.get("default_action"),
            context=input_data.get("context", {}),
            source_task_id=input_data.get("source_task_id"),
            source_workflow_id=input_data.get("source_workflow_id"),
            tags=input_data.get("tags", [])
        )
        
        await hitl_manager.stop()
        
        return {
            "success": True,
            "request_id": request.id,
            "request": request.dict()
        }
        
    except Exception as e:
        logger.exception("Error in create_hitl_request_activity")
        return {
            "success": False,
            "error": str(e)
        }


@activity.defn
async def wait_for_hitl_response_activity(request_id: str, timeout_seconds: int) -> Dict[str, Any]:
    """Activity to wait for HITL response with timeout"""
    try:
        # Initialize HITL manager
        hitl_manager = HITLManagerAgent()
        await hitl_manager.start()
        
        # Wait for response with timeout
        start_time = datetime.utcnow()
        timeout_at = start_time + timedelta(seconds=timeout_seconds)
        
        while datetime.utcnow() < timeout_at:
            # Check if request is completed
            request = await hitl_manager.get_request(request_id)
            if request and request.status in [HITLRequestStatus.COMPLETED, HITLRequestStatus.TIMEOUT]:
                response = await hitl_manager.get_response(request_id)
                summary = await hitl_manager.get_request_summary(request_id)
                
                await hitl_manager.stop()
                
                return {
                    "success": True,
                    "request": request.dict(),
                    "response": response.dict() if response else None,
                    "summary": summary.dict() if summary else None
                }
            
            # Wait before checking again
            await asyncio.sleep(1)
        
        # Timeout reached
        request = await hitl_manager.get_request(request_id)
        await hitl_manager.stop()
        
        return {
            "success": False,
            "timeout": True,
            "request": request.dict() if request else None
        }
        
    except Exception as e:
        logger.exception("Error in wait_for_hitl_response_activity")
        return {
            "success": False,
            "error": str(e)
        }


@activity.defn
async def submit_hitl_response_activity(
    request_id: str,
    response_type: str,
    decision: str,
    responder_id: str,
    reasoning: Optional[str] = None,
    modifications: Optional[Dict[str, Any]] = None,
    responder_name: Optional[str] = None
) -> Dict[str, Any]:
    """Activity to submit a HITL response"""
    try:
        # Initialize HITL manager
        hitl_manager = HITLManagerAgent()
        await hitl_manager.start()
        
        # Submit response
        response = await hitl_manager.submit_response(
            request_id=request_id,
            response_type=HITLResponseType(response_type),
            decision=decision,
            responder_id=responder_id,
            reasoning=reasoning,
            modifications=modifications,
            responder_name=responder_name
        )
        
        await hitl_manager.stop()
        
        return {
            "success": True,
            "response": response.dict()
        }
        
    except Exception as e:
        logger.exception("Error in submit_hitl_response_activity")
        return {
            "success": False,
            "error": str(e)
        }


@activity.defn
async def get_hitl_metrics_activity() -> Dict[str, Any]:
    """Activity to get HITL system metrics"""
    try:
        # Initialize HITL manager
        hitl_manager = HITLManagerAgent()
        await hitl_manager.start()
        
        # Get metrics
        system_metrics = await hitl_manager.get_system_metrics()
        operator_metrics = await hitl_manager.get_all_operator_metrics()
        
        await hitl_manager.stop()
        
        return {
            "success": True,
            "system_metrics": system_metrics.dict(),
            "operator_metrics": {op_id: op.dict() for op_id, op in operator_metrics.items()}
        }
        
    except Exception as e:
        logger.exception("Error in get_hitl_metrics_activity")
        return {
            "success": False,
            "error": str(e)
        }


@workflow.defn
class HITLWorkflow:
    """
    Main HITL workflow that orchestrates human-in-the-loop operations.
    
    This workflow provides durable execution for HITL requests, ensuring
    reliability, fault tolerance, and proper timeout handling.
    """
    
    @workflow.run
    async def run(self, input_data: HITLWorkflowInput) -> HITLWorkflowOutput:
        """Main workflow execution"""
        try:
            # Set workflow ID if not provided
            if not input_data.workflow_id:
                input_data.workflow_id = str(uuid.uuid4())
            
            # Create HITL request
            create_result = await workflow.execute_activity(
                create_hitl_request_activity,
                {
                    "request_type": input_data.request_type.value,
                    "title": input_data.title,
                    "description": input_data.description,
                    "source_agent_id": input_data.source_agent_id,
                    "severity": input_data.severity.value if input_data.severity else None,
                    "urgency": input_data.urgency.value if input_data.urgency else None,
                    "timeout_seconds": input_data.timeout.total_seconds() if input_data.timeout else None,
                    "default_action": input_data.default_action,
                    "context": input_data.context or {},
                    "source_task_id": input_data.source_task_id,
                    "source_workflow_id": input_data.source_workflow_id,
                    "tags": input_data.tags or []
                },
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=1),
                    maximum_interval=timedelta(seconds=10),
                    maximum_attempts=3
                )
            )
            
            if not create_result["success"]:
                return HITLWorkflowOutput(
                    request_id="",
                    status=HITLRequestStatus.FAILED,
                    error=f"Failed to create HITL request: {create_result['error']}"
                )
            
            request_id = create_result["request_id"]
            request_data = create_result["request"]
            
            # Wait for response
            timeout_seconds = input_data.timeout.total_seconds() if input_data.timeout else 900  # 15 minutes default
            wait_result = await workflow.execute_activity(
                wait_for_hitl_response_activity,
                request_id,
                timeout_seconds,
                start_to_close_timeout=timedelta(seconds=timeout_seconds + 60),  # Extra minute for processing
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=5),
                    maximum_interval=timedelta(seconds=30),
                    maximum_attempts=5
                )
            )
            
            if not wait_result["success"]:
                if wait_result.get("timeout"):
                    return HITLWorkflowOutput(
                        request_id=request_id,
                        status=HITLRequestStatus.TIMEOUT,
                        error="HITL request timed out"
                    )
                else:
                    return HITLWorkflowOutput(
                        request_id=request_id,
                        status=HITLRequestStatus.FAILED,
                        error=f"Failed to wait for HITL response: {wait_result['error']}"
                    )
            
            # Extract results
            request = HITLRequest(**wait_result["request"])
            response = HITLResponse(**wait_result["response"]) if wait_result.get("response") else None
            summary = HITLRequestSummary(**wait_result["summary"]) if wait_result.get("summary") else None
            
            return HITLWorkflowOutput(
                request_id=request_id,
                status=request.status,
                response=response,
                summary=summary
            )
            
        except Exception as e:
            logger.exception("Error in HITL workflow")
            return HITLWorkflowOutput(
                request_id=input_data.workflow_id or "",
                status=HITLRequestStatus.FAILED,
                error=f"Workflow error: {str(e)}"
            )


@workflow.defn
class HITLManagerWorkflow:
    """
    HITL Manager workflow for system-wide HITL operations.
    
    This workflow manages the HITL system, including metrics collection,
    load balancing, and system maintenance.
    """
    
    @workflow.run
    async def run(self, operation: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Main workflow execution"""
        try:
            if operation == "get_metrics":
                return await self._get_metrics()
            elif operation == "submit_response":
                return await self._submit_response(data)
            elif operation == "system_maintenance":
                return await self._system_maintenance()
            else:
                return {
                    "success": False,
                    "error": f"Unknown operation: {operation}"
                }
                
        except Exception as e:
            logger.exception("Error in HITL Manager workflow")
            return {
                "success": False,
                "error": f"Workflow error: {str(e)}"
            }
    
    async def _get_metrics(self) -> Dict[str, Any]:
        """Get HITL system metrics"""
        result = await workflow.execute_activity(
            get_hitl_metrics_activity,
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(seconds=10),
                maximum_attempts=3
            )
        )
        
        return result
    
    async def _submit_response(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Submit a HITL response"""
        result = await workflow.execute_activity(
            submit_hitl_response_activity,
            data["request_id"],
            data["response_type"],
            data["decision"],
            data["responder_id"],
            data.get("reasoning"),
            data.get("modifications"),
            data.get("responder_name"),
            start_to_close_timeout=timedelta(minutes=5),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(seconds=10),
                maximum_attempts=3
            )
        )
        
        return result
    
    async def _system_maintenance(self) -> Dict[str, Any]:
        """Perform system maintenance"""
        # This would include cleanup, optimization, etc.
        # For now, just return success
        return {
            "success": True,
            "message": "System maintenance completed"
        }


class HITLWorkflowManager:
    """
    Manager class for HITL workflows.
    
    This class provides a high-level interface for working with HITL workflows,
    including starting workflows, monitoring progress, and handling results.
    """
    
    def __init__(self, client):
        """Initialize with Temporal client"""
        self.client = client
    
    async def create_hitl_request(
        self,
        request_type: HITLRequestType,
        title: str,
        description: str,
        source_agent_id: str,
        severity: Optional[HITLRequestSeverity] = None,
        urgency: Optional[HITLRequestUrgency] = None,
        timeout: Optional[timedelta] = None,
        default_action: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        source_task_id: Optional[str] = None,
        source_workflow_id: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> str:
        """Create a new HITL request workflow"""
        workflow_id = f"hitl-request-{uuid.uuid4()}"
        
        input_data = HITLWorkflowInput(
            request_type=request_type,
            title=title,
            description=description,
            source_agent_id=source_agent_id,
            severity=severity,
            urgency=urgency,
            timeout=timeout,
            default_action=default_action,
            context=context,
            source_task_id=source_task_id,
            source_workflow_id=source_workflow_id,
            tags=tags,
            workflow_id=workflow_id
        )
        
        # Start workflow
        handle = await self.client.start_workflow(
            HITLWorkflow.run,
            input_data,
            id=workflow_id,
            task_queue="hitl-task-queue"
        )
        
        logger.info(f"Started HITL workflow {workflow_id}")
        return workflow_id
    
    async def get_workflow_result(self, workflow_id: str) -> Optional[HITLWorkflowOutput]:
        """Get result from a HITL workflow"""
        try:
            handle = self.client.get_workflow_handle(workflow_id)
            result = await handle.result()
            return result
        except Exception as e:
            logger.exception(f"Error getting workflow result for {workflow_id}")
            return None
    
    async def submit_response(
        self,
        request_id: str,
        response_type: HITLResponseType,
        decision: str,
        responder_id: str,
        reasoning: Optional[str] = None,
        modifications: Optional[Dict[str, Any]] = None,
        responder_name: Optional[str] = None
    ) -> bool:
        """Submit a response to a HITL request"""
        try:
            workflow_id = f"hitl-manager-{uuid.uuid4()}"
            
            data = {
                "request_id": request_id,
                "response_type": response_type.value,
                "decision": decision,
                "responder_id": responder_id,
                "reasoning": reasoning,
                "modifications": modifications,
                "responder_name": responder_name
            }
            
            handle = await self.client.start_workflow(
                HITLManagerWorkflow.run,
                "submit_response",
                data,
                id=workflow_id,
                task_queue="hitl-task-queue"
            )
            
            result = await handle.result()
            return result.get("success", False)
            
        except Exception as e:
            logger.exception(f"Error submitting HITL response for request {request_id}")
            return False
    
    async def get_system_metrics(self) -> Optional[Dict[str, Any]]:
        """Get HITL system metrics"""
        try:
            workflow_id = f"hitl-metrics-{uuid.uuid4()}"
            
            handle = await self.client.start_workflow(
                HITLManagerWorkflow.run,
                "get_metrics",
                None,
                id=workflow_id,
                task_queue="hitl-task-queue"
            )
            
            result = await handle.result()
            return result if result.get("success") else None
            
        except Exception as e:
            logger.exception("Error getting HITL system metrics")
            return None
    
    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a HITL workflow"""
        try:
            handle = self.client.get_workflow_handle(workflow_id)
            await handle.cancel()
            logger.info(f"Cancelled HITL workflow {workflow_id}")
            return True
        except Exception as e:
            logger.exception(f"Error cancelling workflow {workflow_id}")
            return False 