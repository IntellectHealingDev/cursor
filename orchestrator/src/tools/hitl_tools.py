"""
HITL MCP Tools for Phase 6.1.

This module provides MCP tools for Human-in-the-Loop integration,
allowing agents to create requests, submit responses, and monitor
the HITL system through the MCP framework.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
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


class HITLTools:
    """
    HITL MCP Tools for agent integration.
    
    This class provides MCP tools that allow agents to interact with
    the Human-in-the-Loop system through the MCP framework.
    """
    
    def __init__(self):
        """Initialize HITL tools"""
        self.hitl_manager: Optional[HITLManagerAgent] = None
        self.load_balancer: Optional[HITLLoadBalancerAgent] = None
        self.workflow_manager: Optional[HITLWorkflowManager] = None
        
        # Initialize tools
        self.tools = [
            Tool(
                name="create_hitl_request",
                description="Create a new Human-in-the-Loop request for human approval or decision",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_type": {
                            "type": "string",
                            "enum": ["approval", "decision", "clarification", "review", "configuration", "emergency"],
                            "description": "Type of HITL request"
                        },
                        "title": {
                            "type": "string",
                            "description": "Request title"
                        },
                        "description": {
                            "type": "string",
                            "description": "Detailed request description"
                        },
                        "source_agent_id": {
                            "type": "string",
                            "description": "ID of the agent making the request"
                        },
                        "severity": {
                            "type": "string",
                            "enum": ["low", "medium", "high", "critical"],
                            "description": "Request severity level"
                        },
                        "urgency": {
                            "type": "string",
                            "enum": ["low", "normal", "high", "urgent"],
                            "description": "Request urgency level"
                        },
                        "timeout_minutes": {
                            "type": "integer",
                            "description": "Timeout in minutes (default: 15)"
                        },
                        "default_action": {
                            "type": "string",
                            "description": "Default action if timeout occurs"
                        },
                        "context": {
                            "type": "object",
                            "description": "Additional context for the request"
                        },
                        "source_task_id": {
                            "type": "string",
                            "description": "Associated task ID"
                        },
                        "source_workflow_id": {
                            "type": "string",
                            "description": "Associated workflow ID"
                        },
                        "tags": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Request tags"
                        }
                    },
                    "required": ["request_type", "title", "description", "source_agent_id"]
                }
            ),
            Tool(
                name="get_hitl_request",
                description="Get details of a HITL request by ID",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "HITL request ID"
                        }
                    },
                    "required": ["request_id"]
                }
            ),
            Tool(
                name="submit_hitl_response",
                description="Submit a response to a HITL request",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "HITL request ID"
                        },
                        "response_type": {
                            "type": "string",
                            "enum": ["approved", "rejected", "modified", "deferred", "escalated"],
                            "description": "Type of response"
                        },
                        "decision": {
                            "type": "string",
                            "description": "Human decision or response"
                        },
                        "responder_id": {
                            "type": "string",
                            "description": "ID of the human responder"
                        },
                        "reasoning": {
                            "type": "string",
                            "description": "Reasoning behind the decision"
                        },
                        "modifications": {
                            "type": "object",
                            "description": "Any modifications to the original request"
                        },
                        "responder_name": {
                            "type": "string",
                            "description": "Name of the human responder"
                        }
                    },
                    "required": ["request_id", "response_type", "decision", "responder_id"]
                }
            ),
            Tool(
                name="get_hitl_system_metrics",
                description="Get system-wide HITL metrics",
                inputSchema={
                    "type": "object",
                    "properties": {}
                }
            ),
            Tool(
                name="get_hitl_operator_metrics",
                description="Get metrics for a specific human operator",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "operator_id": {
                            "type": "string",
                            "description": "Operator ID"
                        }
                    },
                    "required": ["operator_id"]
                }
            ),
            Tool(
                name="get_all_hitl_operator_metrics",
                description="Get metrics for all human operators",
                inputSchema={
                    "type": "object",
                    "properties": {}
                }
            ),
            Tool(
                name="set_operator_availability",
                description="Set availability of a human operator",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "operator_id": {
                            "type": "string",
                            "description": "Operator ID"
                        },
                        "is_available": {
                            "type": "boolean",
                            "description": "Whether operator is available"
                        }
                    },
                    "required": ["operator_id", "is_available"]
                }
            ),
            Tool(
                name="get_load_balancer_metrics",
                description="Get load balancer metrics and recommendations",
                inputSchema={
                    "type": "object",
                    "properties": {}
                }
            ),
            Tool(
                name="set_load_balancing_strategy",
                description="Set the load balancing strategy",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "strategy": {
                            "type": "string",
                            "enum": ["round_robin", "least_loaded", "weighted_round_robin", "specialization_based", "performance_based", "hybrid"],
                            "description": "Load balancing strategy"
                        }
                    },
                    "required": ["strategy"]
                }
            ),
            Tool(
                name="wait_for_hitl_response",
                description="Wait for a response to a HITL request with timeout",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "HITL request ID"
                        },
                        "timeout_minutes": {
                            "type": "integer",
                            "description": "Timeout in minutes (default: 15)"
                        }
                    },
                    "required": ["request_id"]
                }
            ),
            Tool(
                name="cancel_hitl_request",
                description="Cancel a pending HITL request",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "HITL request ID"
                        }
                    },
                    "required": ["request_id"]
                }
            )
        ]
    
    async def initialize(self):
        """Initialize HITL tools"""
        try:
            # Initialize HITL manager
            self.hitl_manager = HITLManagerAgent()
            await self.hitl_manager.start()
            
            # Initialize load balancer
            self.load_balancer = HITLLoadBalancerAgent()
            await self.load_balancer.start()
            
            # Register operators with load balancer
            operator_metrics = await self.hitl_manager.get_all_operator_metrics()
            for operator_id, metrics in operator_metrics.items():
                await self.load_balancer.register_operator(operator_id, metrics)
            
            logger.info("HITL tools initialized successfully")
            
        except Exception as e:
            logger.exception("Error initializing HITL tools")
            raise
    
    async def cleanup(self):
        """Cleanup HITL tools"""
        try:
            if self.hitl_manager:
                await self.hitl_manager.stop()
            if self.load_balancer:
                await self.load_balancer.stop()
            
            logger.info("HITL tools cleaned up successfully")
            
        except Exception as e:
            logger.exception("Error cleaning up HITL tools")
    
    async def list_tools(self, request: ListToolsRequest) -> ListToolsResult:
        """List available HITL tools"""
        return ListToolsResult(tools=self.tools)
    
    async def call_tool(self, request: CallToolRequest) -> CallToolResult:
        """Call a HITL tool"""
        try:
            tool_name = request.name
            arguments = request.arguments
            
            if tool_name == "create_hitl_request":
                result = await self._create_hitl_request(arguments)
            elif tool_name == "get_hitl_request":
                result = await self._get_hitl_request(arguments)
            elif tool_name == "submit_hitl_response":
                result = await self._submit_hitl_response(arguments)
            elif tool_name == "get_hitl_system_metrics":
                result = await self._get_hitl_system_metrics(arguments)
            elif tool_name == "get_hitl_operator_metrics":
                result = await self._get_hitl_operator_metrics(arguments)
            elif tool_name == "get_all_hitl_operator_metrics":
                result = await self._get_all_hitl_operator_metrics(arguments)
            elif tool_name == "set_operator_availability":
                result = await self._set_operator_availability(arguments)
            elif tool_name == "get_load_balancer_metrics":
                result = await self._get_load_balancer_metrics(arguments)
            elif tool_name == "set_load_balancing_strategy":
                result = await self._set_load_balancing_strategy(arguments)
            elif tool_name == "wait_for_hitl_response":
                result = await self._wait_for_hitl_response(arguments)
            elif tool_name == "cancel_hitl_request":
                result = await self._cancel_hitl_request(arguments)
            else:
                return CallToolResult(
                    content=[TextContent(type="text", text=f"Unknown tool: {tool_name}")]
                )
            
            return CallToolResult(content=[TextContent(type="text", text=result)])
            
        except Exception as e:
            logger.exception(f"Error calling HITL tool {request.name}")
            return CallToolResult(
                content=[TextContent(type="text", text=f"Error: {str(e)}")]
            )
    
    async def _create_hitl_request(self, arguments: Dict[str, Any]) -> str:
        """Create a new HITL request"""
        try:
            # Parse arguments
            request_type = HITLRequestType(arguments["request_type"])
            title = arguments["title"]
            description = arguments["description"]
            source_agent_id = arguments["source_agent_id"]
            
            severity = HITLRequestSeverity(arguments["severity"]) if arguments.get("severity") else None
            urgency = HITLRequestUrgency(arguments["urgency"]) if arguments.get("urgency") else None
            timeout = timedelta(minutes=arguments.get("timeout_minutes", 15))
            default_action = arguments.get("default_action")
            context = arguments.get("context", {})
            source_task_id = arguments.get("source_task_id")
            source_workflow_id = arguments.get("source_workflow_id")
            tags = arguments.get("tags", [])
            
            # Create request
            request = await self.hitl_manager.create_request(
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
                tags=tags
            )
            
            return f"HITL request created successfully. Request ID: {request.id}"
            
        except Exception as e:
            logger.exception("Error creating HITL request")
            return f"Error creating HITL request: {str(e)}"
    
    async def _get_hitl_request(self, arguments: Dict[str, Any]) -> str:
        """Get HITL request details"""
        try:
            request_id = arguments["request_id"]
            request = await self.hitl_manager.get_request(request_id)
            
            if not request:
                return f"HITL request {request_id} not found"
            
            response = await self.hitl_manager.get_response(request_id)
            summary = await self.hitl_manager.get_request_summary(request_id)
            
            result = {
                "request": request.dict(),
                "response": response.dict() if response else None,
                "summary": summary.dict() if summary else None
            }
            
            return f"HITL request details: {result}"
            
        except Exception as e:
            logger.exception("Error getting HITL request")
            return f"Error getting HITL request: {str(e)}"
    
    async def _submit_hitl_response(self, arguments: Dict[str, Any]) -> str:
        """Submit HITL response"""
        try:
            request_id = arguments["request_id"]
            response_type = HITLResponseType(arguments["response_type"])
            decision = arguments["decision"]
            responder_id = arguments["responder_id"]
            reasoning = arguments.get("reasoning")
            modifications = arguments.get("modifications")
            responder_name = arguments.get("responder_name")
            
            response = await self.hitl_manager.submit_response(
                request_id=request_id,
                response_type=response_type,
                decision=decision,
                responder_id=responder_id,
                reasoning=reasoning,
                modifications=modifications,
                responder_name=responder_name
            )
            
            return f"HITL response submitted successfully. Response ID: {response.id}"
            
        except Exception as e:
            logger.exception("Error submitting HITL response")
            return f"Error submitting HITL response: {str(e)}"
    
    async def _get_hitl_system_metrics(self, arguments: Dict[str, Any]) -> str:
        """Get HITL system metrics"""
        try:
            metrics = await self.hitl_manager.get_system_metrics()
            return f"HITL system metrics: {metrics.dict()}"
            
        except Exception as e:
            logger.exception("Error getting HITL system metrics")
            return f"Error getting HITL system metrics: {str(e)}"
    
    async def _get_hitl_operator_metrics(self, arguments: Dict[str, Any]) -> str:
        """Get operator metrics"""
        try:
            operator_id = arguments["operator_id"]
            metrics = await self.hitl_manager.get_operator_metrics(operator_id)
            
            if not metrics:
                return f"Operator {operator_id} not found"
            
            return f"Operator metrics: {metrics.dict()}"
            
        except Exception as e:
            logger.exception("Error getting operator metrics")
            return f"Error getting operator metrics: {str(e)}"
    
    async def _get_all_hitl_operator_metrics(self, arguments: Dict[str, Any]) -> str:
        """Get all operator metrics"""
        try:
            metrics = await self.hitl_manager.get_all_operator_metrics()
            result = {op_id: op.dict() for op_id, op in metrics.items()}
            return f"All operator metrics: {result}"
            
        except Exception as e:
            logger.exception("Error getting all operator metrics")
            return f"Error getting all operator metrics: {str(e)}"
    
    async def _set_operator_availability(self, arguments: Dict[str, Any]) -> str:
        """Set operator availability"""
        try:
            operator_id = arguments["operator_id"]
            is_available = arguments["is_available"]
            
            await self.load_balancer.set_operator_availability(operator_id, is_available)
            return f"Operator {operator_id} availability set to {is_available}"
            
        except Exception as e:
            logger.exception("Error setting operator availability")
            return f"Error setting operator availability: {str(e)}"
    
    async def _get_load_balancer_metrics(self, arguments: Dict[str, Any]) -> str:
        """Get load balancer metrics"""
        try:
            metrics = await self.load_balancer.get_load_balancer_metrics()
            recommendations = await self.load_balancer.get_load_balancing_recommendations()
            
            result = {
                "metrics": metrics.dict(),
                "recommendations": recommendations
            }
            
            return f"Load balancer metrics: {result}"
            
        except Exception as e:
            logger.exception("Error getting load balancer metrics")
            return f"Error getting load balancer metrics: {str(e)}"
    
    async def _set_load_balancing_strategy(self, arguments: Dict[str, Any]) -> str:
        """Set load balancing strategy"""
        try:
            strategy = LoadBalancingStrategy(arguments["strategy"])
            await self.load_balancer.set_strategy(strategy)
            return f"Load balancing strategy set to {strategy.value}"
            
        except Exception as e:
            logger.exception("Error setting load balancing strategy")
            return f"Error setting load balancing strategy: {str(e)}"
    
    async def _wait_for_hitl_response(self, arguments: Dict[str, Any]) -> str:
        """Wait for HITL response"""
        try:
            request_id = arguments["request_id"]
            timeout_minutes = arguments.get("timeout_minutes", 15)
            timeout_seconds = timeout_minutes * 60
            
            # Wait for response
            start_time = datetime.utcnow()
            timeout_at = start_time + timedelta(seconds=timeout_seconds)
            
            while datetime.utcnow() < timeout_at:
                request = await self.hitl_manager.get_request(request_id)
                if request and request.status in [HITLRequestStatus.COMPLETED, HITLRequestStatus.TIMEOUT]:
                    response = await self.hitl_manager.get_response(request_id)
                    return f"Response received: {response.dict() if response else 'No response'}"
                
                await asyncio.sleep(1)
            
            return f"Timeout waiting for response to request {request_id}"
            
        except Exception as e:
            logger.exception("Error waiting for HITL response")
            return f"Error waiting for HITL response: {str(e)}"
    
    async def _cancel_hitl_request(self, arguments: Dict[str, Any]) -> str:
        """Cancel HITL request"""
        try:
            request_id = arguments["request_id"]
            
            # Get request
            request = await self.hitl_manager.get_request(request_id)
            if not request:
                return f"HITL request {request_id} not found"
            
            # Update request status
            request.status = HITLRequestStatus.CANCELLED
            request.updated_at = datetime.utcnow()
            
            return f"HITL request {request_id} cancelled successfully"
            
        except Exception as e:
            logger.exception("Error cancelling HITL request")
            return f"Error cancelling HITL request: {str(e)}"


async def create_hitl_server() -> Server:
    """Create HITL MCP server"""
    # Initialize HITL tools
    hitl_tools = HITLTools()
    await hitl_tools.initialize()
    
    # Create server
    server = Server(StdioServerParameters())
    
    # Register tools
    @server.list_tools()
    async def handle_list_tools(request: ListToolsRequest) -> ListToolsResult:
        return await hitl_tools.list_tools(request)
    
    @server.call_tool()
    async def handle_call_tool(request: CallToolRequest) -> CallToolResult:
        return await hitl_tools.call_tool(request)
    
    # Cleanup on shutdown
    import atexit
    atexit.register(lambda: asyncio.create_task(hitl_tools.cleanup()))
    
    return server


if __name__ == "__main__":
    import asyncio
    
    async def main():
        server = await create_hitl_server()
        await server.run()
    
    asyncio.run(main()) 