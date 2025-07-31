"""
HITL Notification Tools for Phase 7.3.

This module provides enhanced notification capabilities for the HITL system,
including escalation notifications, operator delivery, and integration
with error analysis and stalemate resolution.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from loguru import logger

from mcp import StdioServerParameters
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.types import (
    CallToolRequest, CallToolResult, ListToolsRequest, ListToolsResult,
    Tool, TextContent, ImageContent, EmbeddedResource
)

from ..models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType,
    HITLSystemMetrics, HITLWorkloadMetrics
)
from ..agents.hitl_manager import HITLManagerAgent
from ..agents.hitl_load_balancer import HITLLoadBalancerAgent, LoadBalancingStrategy
from ..workflows.hitl_workflow import HITLWorkflowManager
from ..agents.error_analysis import ErrorAnalysisAgent, ErrorAnalysisResult
from ..utils.error_handling import Error, ErrorSeverity, ErrorCode


class HITLNotificationTools:
    """
    Enhanced HITL notification tools for Phase 7.3 integration.
    
    This class provides advanced notification capabilities including:
    - Escalation notifications
    - Operator notification delivery
    - Error analysis integration
    - Stalemate resolution
    - Critical error human review
    """
    
    def __init__(self):
        """Initialize HITL notification tools"""
        self.hitl_manager: Optional[HITLManagerAgent] = None
        self.load_balancer: Optional[HITLLoadBalancerAgent] = None
        self.workflow_manager: Optional[HITLWorkflowManager] = None
        self.error_analysis_agent: Optional[ErrorAnalysisAgent] = None
        
        # Initialize tools
        self.tools = [
            Tool(
                name="send_escalation_notification",
                description="Send an escalation notification to emergency operators",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "ID of the HITL request to escalate"
                        },
                        "escalation_reason": {
                            "type": "string",
                            "description": "Reason for escalation"
                        },
                        "urgency_level": {
                            "type": "string",
                            "enum": ["high", "urgent", "emergency"],
                            "description": "Escalation urgency level"
                        },
                        "additional_context": {
                            "type": "object",
                            "description": "Additional context for escalation"
                        }
                    },
                    "required": ["request_id", "escalation_reason", "urgency_level"]
                }
            ),
            Tool(
                name="notify_operator_delivery",
                description="Send notification to operator about new HITL request",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "ID of the HITL request"
                        },
                        "operator_id": {
                            "type": "string",
                            "description": "ID of the operator to notify"
                        },
                        "notification_type": {
                            "type": "string",
                            "enum": ["new_request", "escalation", "reminder", "timeout_warning"],
                            "description": "Type of notification"
                        },
                        "message": {
                            "type": "string",
                            "description": "Custom notification message"
                        }
                    },
                    "required": ["request_id", "operator_id", "notification_type"]
                }
            ),
            Tool(
                name="create_error_analysis_hitl",
                description="Create HITL request for error analysis review",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "error_id": {
                            "type": "string",
                            "description": "ID of the error to review"
                        },
                        "analysis_result": {
                            "type": "object",
                            "description": "Error analysis result"
                        },
                        "confidence_score": {
                            "type": "number",
                            "description": "Confidence score of the analysis"
                        },
                        "proposed_action": {
                            "type": "string",
                            "description": "Proposed action for the error"
                        },
                        "timeout_minutes": {
                            "type": "integer",
                            "description": "Timeout in minutes (default: 30)"
                        }
                    },
                    "required": ["error_id", "analysis_result", "confidence_score", "proposed_action"]
                }
            ),
            Tool(
                name="create_stalemate_resolution_hitl",
                description="Create HITL request for stalemate resolution",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "stalemate_type": {
                            "type": "string",
                            "enum": ["infinite_loop", "resource_exhaustion", "conflicting_decisions", "ambiguous_requirements"],
                            "description": "Type of stalemate"
                        },
                        "affected_agents": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of affected agent IDs"
                        },
                        "stalemate_context": {
                            "type": "object",
                            "description": "Context about the stalemate"
                        },
                        "attempted_resolutions": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of attempted resolution strategies"
                        },
                        "timeout_minutes": {
                            "type": "integer",
                            "description": "Timeout in minutes (default: 60)"
                        }
                    },
                    "required": ["stalemate_type", "affected_agents", "stalemate_context"]
                }
            ),
            Tool(
                name="create_critical_error_review_hitl",
                description="Create HITL request for critical error human review",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "error_id": {
                            "type": "string",
                            "description": "ID of the critical error"
                        },
                        "error_severity": {
                            "type": "string",
                            "enum": ["critical", "high"],
                            "description": "Error severity level"
                        },
                        "error_context": {
                            "type": "object",
                            "description": "Error context and details"
                        },
                        "impact_assessment": {
                            "type": "string",
                            "description": "Assessment of error impact"
                        },
                        "recovery_options": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Available recovery options"
                        },
                        "timeout_minutes": {
                            "type": "integer",
                            "description": "Timeout in minutes (default: 45)"
                        }
                    },
                    "required": ["error_id", "error_severity", "error_context", "impact_assessment"]
                }
            ),
            Tool(
                name="get_notification_status",
                description="Get status of notification delivery",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "notification_id": {
                            "type": "string",
                            "description": "ID of the notification"
                        }
                    },
                    "required": ["notification_id"]
                }
            ),
            Tool(
                name="cancel_notification",
                description="Cancel a pending notification",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "notification_id": {
                            "type": "string",
                            "description": "ID of the notification to cancel"
                        },
                        "reason": {
                            "type": "string",
                            "description": "Reason for cancellation"
                        }
                    },
                    "required": ["notification_id"]
                }
            )
        ]
        
        # Notification tracking
        self.notification_history: Dict[str, Dict[str, Any]] = {}
        self.escalation_queue: List[Dict[str, Any]] = []
        
    async def initialize(self):
        """Initialize HITL notification tools"""
        try:
            # Initialize HITL components
            self.hitl_manager = HITLManagerAgent()
            self.load_balancer = HITLLoadBalancerAgent()
            self.workflow_manager = HITLWorkflowManager()
            self.error_analysis_agent = ErrorAnalysisAgent()
            
            # Initialize components
            await self.hitl_manager.initialize()
            await self.load_balancer.initialize()
            await self.workflow_manager.initialize()
            await self.error_analysis_agent.initialize()
            
            logger.info("HITL notification tools initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize HITL notification tools: {e}")
            raise
    
    async def cleanup(self):
        """Cleanup HITL notification tools"""
        try:
            if self.hitl_manager:
                await self.hitl_manager.cleanup()
            if self.load_balancer:
                await self.load_balancer.cleanup()
            if self.workflow_manager:
                await self.workflow_manager.cleanup()
            if self.error_analysis_agent:
                await self.error_analysis_agent.cleanup()
                
            logger.info("HITL notification tools cleaned up successfully")
            
        except Exception as e:
            logger.error(f"Error during HITL notification tools cleanup: {e}")
    
    async def list_tools(self, request: ListToolsRequest) -> ListToolsResult:
        """List available HITL notification tools"""
        return ListToolsResult(tools=self.tools)
    
    async def call_tool(self, request: CallToolRequest) -> CallToolResult:
        """Call HITL notification tool"""
        try:
            tool_name = request.name
            arguments = request.arguments or {}
            
            if tool_name == "send_escalation_notification":
                result = await self._send_escalation_notification(arguments)
            elif tool_name == "notify_operator_delivery":
                result = await self._notify_operator_delivery(arguments)
            elif tool_name == "create_error_analysis_hitl":
                result = await self._create_error_analysis_hitl(arguments)
            elif tool_name == "create_stalemate_resolution_hitl":
                result = await self._create_stalemate_resolution_hitl(arguments)
            elif tool_name == "create_critical_error_review_hitl":
                result = await self._create_critical_error_review_hitl(arguments)
            elif tool_name == "get_notification_status":
                result = await self._get_notification_status(arguments)
            elif tool_name == "cancel_notification":
                result = await self._cancel_notification(arguments)
            else:
                raise ValueError(f"Unknown tool: {tool_name}")
            
            return CallToolResult(content=[TextContent(type="text", text=result)])
            
        except Exception as e:
            logger.error(f"Error calling HITL notification tool {request.name}: {e}")
            return CallToolResult(
                content=[TextContent(type="text", text=f"Error: {str(e)}")],
                isError=True
            )
    
    async def _send_escalation_notification(self, arguments: Dict[str, Any]) -> str:
        """Send escalation notification to emergency operators"""
        try:
            request_id = arguments["request_id"]
            escalation_reason = arguments["escalation_reason"]
            urgency_level = arguments["urgency_level"]
            additional_context = arguments.get("additional_context", {})
            
            # Get the original request
            request = await self.hitl_manager.get_request(request_id)
            if not request:
                raise ValueError(f"HITL request {request_id} not found")
            
            # Create escalation notification
            notification_id = str(uuid.uuid4())
            escalation_data = {
                "notification_id": notification_id,
                "request_id": request_id,
                "escalation_reason": escalation_reason,
                "urgency_level": urgency_level,
                "original_request": request.model_dump(),
                "additional_context": additional_context,
                "timestamp": datetime.utcnow().isoformat(),
                "status": "pending"
            }
            
            # Add to escalation queue
            self.escalation_queue.append(escalation_data)
            
            # Find emergency operators
            emergency_operators = await self.load_balancer.get_emergency_operators()
            
            # Send notifications to emergency operators
            notifications_sent = []
            for operator in emergency_operators:
                notification_result = await self._send_operator_notification(
                    operator["operator_id"],
                    "escalation",
                    f"ESCALATION: {escalation_reason} - Request {request_id}",
                    escalation_data
                )
                notifications_sent.append(notification_result)
            
            # Update notification status
            escalation_data["status"] = "sent"
            escalation_data["notifications_sent"] = notifications_sent
            self.notification_history[notification_id] = escalation_data
            
            return f"Escalation notification sent. Notification ID: {notification_id}. Sent to {len(notifications_sent)} emergency operators."
            
        except Exception as e:
            logger.error(f"Error sending escalation notification: {e}")
            raise
    
    async def _notify_operator_delivery(self, arguments: Dict[str, Any]) -> str:
        """Send notification to operator about new HITL request"""
        try:
            request_id = arguments["request_id"]
            operator_id = arguments["operator_id"]
            notification_type = arguments["notification_type"]
            message = arguments.get("message", "")
            
            # Get request details
            request = await self.hitl_manager.get_request(request_id)
            if not request:
                raise ValueError(f"HITL request {request_id} not found")
            
            # Create notification content
            notification_content = {
                "type": notification_type,
                "request_id": request_id,
                "request_title": request.title,
                "request_description": request.description,
                "severity": request.severity.value,
                "urgency": request.urgency.value,
                "message": message,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Send notification
            result = await self._send_operator_notification(
                operator_id,
                notification_type,
                f"{notification_type.upper()}: {request.title}",
                notification_content
            )
            
            return f"Operator notification sent. Result: {result}"
            
        except Exception as e:
            logger.error(f"Error notifying operator delivery: {e}")
            raise
    
    async def _create_error_analysis_hitl(self, arguments: Dict[str, Any]) -> str:
        """Create HITL request for error analysis review"""
        try:
            error_id = arguments["error_id"]
            analysis_result = arguments["analysis_result"]
            confidence_score = arguments["confidence_score"]
            proposed_action = arguments["proposed_action"]
            timeout_minutes = arguments.get("timeout_minutes", 30)
            
            # Create HITL request for error analysis review
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.REVIEW,
                title=f"Error Analysis Review - {error_id}",
                description=f"Review error analysis for {error_id}. Confidence: {confidence_score}. Proposed action: {proposed_action}",
                source_agent_id="error_analysis_agent",
                severity=HITLRequestSeverity.HIGH if confidence_score < 0.7 else HITLRequestSeverity.MEDIUM,
                urgency=HITLRequestUrgency.HIGH if confidence_score < 0.5 else HITLRequestUrgency.NORMAL,
                timeout=timedelta(minutes=timeout_minutes),
                default_action="Proceed with proposed action",
                context={
                    "error_id": error_id,
                    "analysis_result": analysis_result,
                    "confidence_score": confidence_score,
                    "proposed_action": proposed_action,
                    "review_type": "error_analysis"
                }
            )
            
            return f"Error analysis HITL request created. Request ID: {request.request_id}"
            
        except Exception as e:
            logger.error(f"Error creating error analysis HITL: {e}")
            raise
    
    async def _create_stalemate_resolution_hitl(self, arguments: Dict[str, Any]) -> str:
        """Create HITL request for stalemate resolution"""
        try:
            stalemate_type = arguments["stalemate_type"]
            affected_agents = arguments["affected_agents"]
            stalemate_context = arguments["stalemate_context"]
            attempted_resolutions = arguments.get("attempted_resolutions", [])
            timeout_minutes = arguments.get("timeout_minutes", 60)
            
            # Create HITL request for stalemate resolution
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.DECISION,
                title=f"Stalemate Resolution - {stalemate_type}",
                description=f"Resolve stalemate of type {stalemate_type}. Affected agents: {', '.join(affected_agents)}. Attempted resolutions: {', '.join(attempted_resolutions)}",
                source_agent_id="stalemate_detection_agent",
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                timeout=timedelta(minutes=timeout_minutes),
                default_action="Halt affected tasks and report failure",
                context={
                    "stalemate_type": stalemate_type,
                    "affected_agents": affected_agents,
                    "stalemate_context": stalemate_context,
                    "attempted_resolutions": attempted_resolutions,
                    "review_type": "stalemate_resolution"
                }
            )
            
            return f"Stalemate resolution HITL request created. Request ID: {request.request_id}"
            
        except Exception as e:
            logger.error(f"Error creating stalemate resolution HITL: {e}")
            raise
    
    async def _create_critical_error_review_hitl(self, arguments: Dict[str, Any]) -> str:
        """Create HITL request for critical error human review"""
        try:
            error_id = arguments["error_id"]
            error_severity = arguments["error_severity"]
            error_context = arguments["error_context"]
            impact_assessment = arguments["impact_assessment"]
            recovery_options = arguments.get("recovery_options", [])
            timeout_minutes = arguments.get("timeout_minutes", 45)
            
            # Map error severity to HITL severity
            severity_mapping = {
                "critical": HITLRequestSeverity.CRITICAL,
                "high": HITLRequestSeverity.HIGH
            }
            
            # Create HITL request for critical error review
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.EMERGENCY,
                title=f"Critical Error Review - {error_id}",
                description=f"Review critical error {error_id}. Impact: {impact_assessment}. Recovery options: {', '.join(recovery_options)}",
                source_agent_id="error_analysis_agent",
                severity=severity_mapping.get(error_severity, HITLRequestSeverity.CRITICAL),
                urgency=HITLRequestUrgency.URGENT,
                timeout=timedelta(minutes=timeout_minutes),
                default_action="Halt system and initiate emergency procedures",
                context={
                    "error_id": error_id,
                    "error_severity": error_severity,
                    "error_context": error_context,
                    "impact_assessment": impact_assessment,
                    "recovery_options": recovery_options,
                    "review_type": "critical_error"
                }
            )
            
            return f"Critical error review HITL request created. Request ID: {request.request_id}"
            
        except Exception as e:
            logger.error(f"Error creating critical error review HITL: {e}")
            raise
    
    async def _get_notification_status(self, arguments: Dict[str, Any]) -> str:
        """Get status of notification delivery"""
        try:
            notification_id = arguments["notification_id"]
            
            if notification_id in self.notification_history:
                status = self.notification_history[notification_id]
                return f"Notification {notification_id}: {status['status']}"
            else:
                return f"Notification {notification_id} not found"
                
        except Exception as e:
            logger.error(f"Error getting notification status: {e}")
            raise
    
    async def _cancel_notification(self, arguments: Dict[str, Any]) -> str:
        """Cancel a pending notification"""
        try:
            notification_id = arguments["notification_id"]
            reason = arguments.get("reason", "No reason provided")
            
            if notification_id in self.notification_history:
                self.notification_history[notification_id]["status"] = "cancelled"
                self.notification_history[notification_id]["cancellation_reason"] = reason
                return f"Notification {notification_id} cancelled. Reason: {reason}"
            else:
                return f"Notification {notification_id} not found"
                
        except Exception as e:
            logger.error(f"Error cancelling notification: {e}")
            raise
    
    async def _send_operator_notification(self, operator_id: str, notification_type: str, title: str, content: Dict[str, Any]) -> str:
        """Send notification to a specific operator"""
        try:
            # Use HITL MCP server for actual notification delivery
            if self.hitl_manager and hasattr(self.hitl_manager, 'context') and self.hitl_manager.context:
                try:
                    result = await self.hitl_manager.call_tool(
                        name="send_operator_notification",
                        arguments={
                            "operator_id": operator_id,
                            "notification_type": notification_type,
                            "title": title,
                            "message": content.get("message", str(content)),
                            "request_id": content.get("request_id"),
                            "priority": content.get("priority", "normal"),
                            "channels": content.get("channels", ["console"]),
                            "timeout_seconds": content.get("timeout_seconds", 300)
                        },
                        server_name="hitl"
                    )
                    
                    # Store notification details
                    notification_id = str(uuid.uuid4())
                    notification_data = {
                        "notification_id": notification_id,
                        "operator_id": operator_id,
                        "notification_type": notification_type,
                        "title": title,
                        "content": content,
                        "timestamp": datetime.utcnow().isoformat(),
                        "status": "delivered",
                        "mcp_result": result
                    }
                    
                    self.notification_history[notification_id] = notification_data
                    
                    logger.info(f"Notification sent to operator {operator_id} via MCP server: {title}")
                    return f"Notification delivered to operator {operator_id} via MCP server"
                    
                except Exception as e:
                    logger.error(f"Failed to send notification via MCP server: {e}")
                    # Fallback to simulation
                    return await self._send_simulated_notification(operator_id, notification_type, title, content)
            else:
                # Fallback to simulation
                return await self._send_simulated_notification(operator_id, notification_type, title, content)
            
        except Exception as e:
            logger.error(f"Error sending operator notification: {e}")
            raise
    
    async def _send_simulated_notification(self, operator_id: str, notification_type: str, title: str, content: Dict[str, Any]) -> str:
        """Send simulated notification (fallback)"""
        notification_id = str(uuid.uuid4())
        
        # Store notification details
        notification_data = {
            "notification_id": notification_id,
            "operator_id": operator_id,
            "notification_type": notification_type,
            "title": title,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "simulated"
        }
        
        self.notification_history[notification_id] = notification_data
        
        logger.info(f"Simulated notification sent to operator {operator_id}: {title}")
        
        return f"Simulated notification delivered to operator {operator_id}"


async def create_hitl_notification_server() -> Server:
    """Create HITL notification server"""
    server = Server(StdioServerParameters())
    tools = HITLNotificationTools()
    
    @server.list_tools()
    async def handle_list_tools(request: ListToolsRequest) -> ListToolsResult:
        return await tools.list_tools(request)
    
    @server.call_tool()
    async def handle_call_tool(request: CallToolRequest) -> CallToolResult:
        return await tools.call_tool(request)
    
    @server.on_initialize()
    async def handle_initialize(init_options: InitializationOptions) -> None:
        await tools.initialize()
    
    return server


async def main():
    """Main entry point for HITL notification server"""
    server = await create_hitl_notification_server()
    async with server.run_stdio() as streams:
        await server.run(
            streams.stdin,
            streams.stdout,
        )


if __name__ == "__main__":
    asyncio.run(main()) 