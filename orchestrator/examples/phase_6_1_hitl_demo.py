"""
Phase 6.1 HITL System Demo.

This demo showcases the comprehensive Human-in-the-Loop system implementation,
including request management, load balancing, workflow integration, and MCP tools.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from loguru import logger

from src.models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType,
    HITLWorkloadMetrics, HITLSystemMetrics
)
from src.agents.hitl_manager import HITLManagerAgent
from src.agents.hitl_load_balancer import HITLLoadBalancerAgent, LoadBalancingStrategy
from src.tools.hitl_tools import HITLTools


class HITLDemo:
    """Demo class for showcasing HITL system capabilities"""
    
    def __init__(self):
        """Initialize demo components"""
        self.hitl_manager = None
        self.load_balancer = None
        self.hitl_tools = None
        
    async def setup(self):
        """Setup demo environment"""
        logger.info("Setting up HITL Demo...")
        
        # Initialize HITL Manager
        self.hitl_manager = HITLManagerAgent()
        await self.hitl_manager.start()
        
        # Initialize Load Balancer
        self.load_balancer = HITLLoadBalancerAgent()
        await self.load_balancer.start()
        
        # Register operators with load balancer
        operator_metrics = await self.hitl_manager.get_all_operator_metrics()
        for operator_id, metrics in operator_metrics.items():
            await self.load_balancer.register_operator(operator_id, metrics)
        
        # Initialize HITL Tools
        self.hitl_tools = HITLTools()
        await self.hitl_tools.initialize()
        
        logger.info("HITL Demo setup complete!")
    
    async def cleanup(self):
        """Cleanup demo environment"""
        logger.info("Cleaning up HITL Demo...")
        
        if self.hitl_tools:
            await self.hitl_tools.cleanup()
        if self.load_balancer:
            await self.load_balancer.stop()
        if self.hitl_manager:
            await self.hitl_manager.stop()
        
        logger.info("HITL Demo cleanup complete!")
    
    async def demo_basic_request_flow(self):
        """Demo basic HITL request flow"""
        logger.info("\n=== Demo 1: Basic Request Flow ===")
        
        # Create a simple approval request
        request = await self.hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Demo Approval Request",
            description="This is a demo approval request for testing the HITL system.",
            source_agent_id="demo-agent",
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL,
            context={
                "project": "Demo Project",
                "priority": "Normal",
                "estimated_impact": "Low"
            },
            tags=["demo", "approval", "test"]
        )
        
        logger.info(f"Created request: {request.id}")
        logger.info(f"Title: {request.title}")
        logger.info(f"Status: {request.status}")
        logger.info(f"Priority Score: {request.priority_score:.2f}")
        
        # Select operator via load balancer
        selected_operator = await self.load_balancer.select_operator(request)
        logger.info(f"Selected operator: {selected_operator}")
        
        # Simulate human response
        response = await self.hitl_manager.submit_response(
            request_id=request.id,
            response_type=HITLResponseType.APPROVED,
            decision="Approved for demo purposes",
            responder_id="demo-human",
            responder_name="Demo Human",
            reasoning="This is a demo request and looks good for testing."
        )
        
        logger.info(f"Response submitted: {response.id}")
        logger.info(f"Decision: {response.decision}")
        logger.info(f"Response time: {response.response_time:.2f} seconds")
        
        # Get final request summary
        summary = await self.hitl_manager.get_request_summary(request.id)
        logger.info(f"Final status: {summary.status}")
        logger.info(f"Processing time: {summary.processing_time:.2f} seconds")
        logger.info(f"Outcome: {summary.outcome}")
    
    async def demo_load_balancing_strategies(self):
        """Demo different load balancing strategies"""
        logger.info("\n=== Demo 2: Load Balancing Strategies ===")
        
        # Create multiple requests
        requests = []
        for i in range(3):
            request = await self.hitl_manager.create_request(
                request_type=HITLRequestType.DECISION,
                title=f"Load Balance Test {i+1}",
                description=f"Testing load balancing strategy {i+1}",
                source_agent_id="load-test-agent",
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH
            )
            requests.append(request)
        
        # Test different strategies
        strategies = [
            LoadBalancingStrategy.LEAST_LOADED,
            LoadBalancingStrategy.SPECIALIZATION_BASED,
            LoadBalancingStrategy.PERFORMANCE_BASED,
            LoadBalancingStrategy.HYBRID
        ]
        
        for strategy in strategies:
            logger.info(f"\nTesting strategy: {strategy.value}")
            await self.load_balancer.set_strategy(strategy)
            
            selected_operators = []
            for request in requests:
                operator = await self.load_balancer.select_operator(request)
                selected_operators.append(operator)
                logger.info(f"Request {request.id[:8]} -> Operator {operator}")
            
            # Show distribution
            unique_operators = set(selected_operators)
            logger.info(f"Distribution: {len(unique_operators)} operators used")
    
    async def demo_operator_management(self):
        """Demo operator management features"""
        logger.info("\n=== Demo 3: Operator Management ===")
        
        # Get all operator metrics
        operator_metrics = await self.hitl_manager.get_all_operator_metrics()
        logger.info(f"Total operators: {len(operator_metrics)}")
        
        for operator_id, metrics in operator_metrics.items():
            logger.info(f"\nOperator: {metrics.operator_name} ({operator_id})")
            logger.info(f"  Specializations: {metrics.specializations}")
            logger.info(f"  Current load: {metrics.in_progress_requests}/{metrics.max_concurrent_requests}")
            logger.info(f"  Completed today: {metrics.completed_today}")
            logger.info(f"  Average response time: {metrics.average_response_time:.2f}s" if metrics.average_response_time else "  Average response time: N/A")
            logger.info(f"  Available: {metrics.is_available}")
        
        # Test operator availability
        logger.info("\nTesting operator availability...")
        await self.load_balancer.set_operator_availability("operator_1", False)
        
        operator_state = await self.load_balancer.get_operator_state("operator_1")
        logger.info(f"Operator 1 state: {operator_state}")
        
        # Re-enable operator
        await self.load_balancer.set_operator_availability("operator_1", True)
        operator_state = await self.load_balancer.get_operator_state("operator_1")
        logger.info(f"Operator 1 state after re-enabling: {operator_state}")
    
    async def demo_system_metrics(self):
        """Demo system metrics and monitoring"""
        logger.info("\n=== Demo 4: System Metrics ===")
        
        # Get system metrics
        system_metrics = await self.hitl_manager.get_system_metrics()
        logger.info("System Metrics:")
        logger.info(f"  Total requests: {system_metrics.total_requests}")
        logger.info(f"  Active requests: {system_metrics.active_requests}")
        logger.info(f"  Pending requests: {system_metrics.pending_requests}")
        logger.info(f"  Completed requests: {system_metrics.completed_requests}")
        logger.info(f"  Timed out requests: {system_metrics.timed_out_requests}")
        logger.info(f"  Active operators: {system_metrics.active_operators}")
        logger.info(f"  Total operators: {system_metrics.total_operators}")
        logger.info(f"  Operator utilization: {system_metrics.operator_utilization:.2%}")
        logger.info(f"  Average response time: {system_metrics.average_response_time:.2f}s" if system_metrics.average_response_time else "  Average response time: N/A")
        logger.info(f"  Throughput (24h): {system_metrics.throughput_24h:.2f} requests/hour")
        
        # Get load balancer metrics
        balancer_metrics = await self.load_balancer.get_load_balancer_metrics()
        logger.info("\nLoad Balancer Metrics:")
        logger.info(f"  Total requests processed: {balancer_metrics.total_requests_processed}")
        logger.info(f"  Requests distributed: {balancer_metrics.requests_distributed}")
        logger.info(f"  Requests rejected: {balancer_metrics.requests_rejected}")
        logger.info(f"  Average distribution time: {balancer_metrics.average_distribution_time:.3f}s" if balancer_metrics.average_distribution_time else "  Average distribution time: N/A")
        
        # Get recommendations
        recommendations = await self.load_balancer.get_load_balancing_recommendations()
        if recommendations:
            logger.info("\nLoad Balancing Recommendations:")
            for i, rec in enumerate(recommendations, 1):
                logger.info(f"  {i}. {rec}")
        else:
            logger.info("\nNo load balancing recommendations at this time.")
    
    async def demo_mcp_tools(self):
        """Demo MCP tools integration"""
        logger.info("\n=== Demo 5: MCP Tools Integration ===")
        
        # Test create request tool
        create_args = {
            "request_type": "approval",
            "title": "MCP Tool Demo Request",
            "description": "Testing MCP tool integration",
            "source_agent_id": "mcp-demo-agent",
            "severity": "medium",
            "urgency": "normal",
            "timeout_minutes": 10
        }
        
        create_result = await self.hitl_tools._create_hitl_request(create_args)
        logger.info(f"Create request result: {create_result}")
        
        # Extract request ID
        request_id = create_result.split("Request ID: ")[1]
        
        # Test get request tool
        get_result = await self.hitl_tools._get_hitl_request({"request_id": request_id})
        logger.info(f"Get request result: {get_result[:200]}...")
        
        # Test system metrics tool
        metrics_result = await self.hitl_tools._get_hitl_system_metrics({})
        logger.info(f"System metrics result: {metrics_result[:200]}...")
        
        # Test operator metrics tool
        op_metrics_result = await self.hitl_tools._get_hitl_operator_metrics({"operator_id": "operator_1"})
        logger.info(f"Operator metrics result: {op_metrics_result[:200]}...")
        
        # Test load balancer metrics tool
        lb_metrics_result = await self.hitl_tools._get_load_balancer_metrics({})
        logger.info(f"Load balancer metrics result: {lb_metrics_result[:200]}...")
    
    async def demo_timeout_and_escalation(self):
        """Demo timeout handling and escalation"""
        logger.info("\n=== Demo 6: Timeout and Escalation ===")
        
        # Create emergency request with short timeout
        emergency_request = await self.hitl_manager.create_request(
            request_type=HITLRequestType.EMERGENCY,
            title="Emergency Demo Request",
            description="Testing emergency timeout and escalation",
            source_agent_id="emergency-demo-agent",
            severity=HITLRequestSeverity.CRITICAL,
            urgency=HITLRequestUrgency.URGENT,
            timeout=timedelta(seconds=3),
            default_action="Emergency auto-approval"
        )
        
        logger.info(f"Created emergency request: {emergency_request.id}")
        logger.info(f"Timeout: {emergency_request.timeout_at}")
        logger.info(f"Default action: {emergency_request.default_action}")
        
        # Wait for timeout
        logger.info("Waiting for timeout...")
        await asyncio.sleep(4)
        
        # Check result
        updated_request = await self.hitl_manager.get_request(emergency_request.id)
        logger.info(f"Final status: {updated_request.status}")
        
        if updated_request.status == HITLRequestStatus.TIMEOUT:
            response = await self.hitl_manager.get_response(emergency_request.id)
            logger.info(f"Default action executed: {response.decision}")
        
        # Test escalation (simulate by creating a request and not responding)
        escalation_request = await self.hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Escalation Test",
            description="Testing escalation mechanism",
            source_agent_id="escalation-demo-agent",
            severity=HITLRequestSeverity.HIGH,
            urgency=HITLRequestUrgency.HIGH
        )
        
        # Manually assign to operator and simulate delay
        escalation_request.assigned_to = "operator_1"
        escalation_request.status = HITLRequestStatus.IN_PROGRESS
        escalation_request.updated_at = datetime.utcnow() - timedelta(minutes=15)  # Simulate old assignment
        
        logger.info(f"Created escalation test request: {escalation_request.id}")
        logger.info("Escalation would trigger after 10 minutes of inactivity")
    
    async def demo_request_types_and_templates(self):
        """Demo different request types and templates"""
        logger.info("\n=== Demo 7: Request Types and Templates ===")
        
        request_types = [
            (HITLRequestType.APPROVAL, "Approval Request", "Please approve this change"),
            (HITLRequestType.DECISION, "Decision Request", "Please make a decision on this matter"),
            (HITLRequestType.CLARIFICATION, "Clarification Request", "Please clarify this requirement"),
            (HITLRequestType.REVIEW, "Review Request", "Please review this code"),
            (HITLRequestType.CONFIGURATION, "Configuration Request", "Please configure this setting"),
            (HITLRequestType.EMERGENCY, "Emergency Request", "URGENT: Immediate action required")
        ]
        
        for req_type, title, description in request_types:
            request = await self.hitl_manager.create_request(
                request_type=req_type,
                title=title,
                description=description,
                source_agent_id="template-demo-agent"
            )
            
            logger.info(f"\n{req_type.value.upper()} Request:")
            logger.info(f"  ID: {request.id}")
            logger.info(f"  Title: {request.title}")
            logger.info(f"  Severity: {request.severity}")
            logger.info(f"  Urgency: {request.urgency}")
            logger.info(f"  Priority Score: {request.priority_score:.2f}")
            logger.info(f"  Timeout: {request.timeout_at}")
    
    async def run_full_demo(self):
        """Run the complete HITL demo"""
        try:
            await self.setup()
            
            logger.info("🚀 Starting HITL System Demo")
            logger.info("=" * 50)
            
            # Run all demo sections
            await self.demo_basic_request_flow()
            await self.demo_load_balancing_strategies()
            await self.demo_operator_management()
            await self.demo_system_metrics()
            await self.demo_mcp_tools()
            await self.demo_timeout_and_escalation()
            await self.demo_request_types_and_templates()
            
            logger.info("\n" + "=" * 50)
            logger.info("✅ HITL System Demo completed successfully!")
            logger.info("\nKey Features Demonstrated:")
            logger.info("• Request creation and management")
            logger.info("• Load balancing across operators")
            logger.info("• Operator management and monitoring")
            logger.info("• System metrics and analytics")
            logger.info("• MCP tools integration")
            logger.info("• Timeout handling and escalation")
            logger.info("• Multiple request types and templates")
            
        except Exception as e:
            logger.exception("Error during HITL demo")
        finally:
            await self.cleanup()


async def main():
    """Main demo function"""
    demo = HITLDemo()
    await demo.run_full_demo()


if __name__ == "__main__":
    asyncio.run(main()) 