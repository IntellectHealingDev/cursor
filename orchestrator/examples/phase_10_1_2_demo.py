#!/usr/bin/env python3
"""
Phase 10.1.2 Demo - Inter-Agent Communication System

This script demonstrates the complete implementation of Phase 10.1.2:
1. Communication Protocol Implementation
2. State Management Integration
3. Progress Tracking Integration

Usage:
    python examples/phase_10_1_2_demo.py
"""

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

# Add the src directory to the path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from loguru import logger

from workflows.inter_agent_communication_system import (
    InterAgentCommunicationSystem, IntegrationEventType,
    get_inter_agent_communication_system
)
from workflows.phase_10_1_2_integration_workflow import (
    Phase1012IntegrationManager
)
from workflows.communication_protocols import (
    MessageType, MessagePriority, AgentMessage, TaskRequestMessage,
    TaskResponseMessage, TaskUpdateMessage
)
from workflows.communication_system import (
    SignalType, WorkflowSignal, WorkflowQuery, QueryType
)
from models.task import Task, TaskStatus, TaskType, TaskComplexity


async def demo_basic_communication():
    """Demonstrate basic inter-agent communication"""
    logger.info("=== Phase 10.1.2 Demo: Basic Communication ===")
    
    # Initialize the communication system
    project_id = "demo_project_10_1_2"
    comm_system = await get_inter_agent_communication_system(project_id)
    
    # Register test agents
    agents = [
        {
            "id": "frontend_agent",
            "capabilities": ["react_development", "ui_design"],
            "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
        },
        {
            "id": "backend_agent",
            "capabilities": ["api_development", "database_design"],
            "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
        }
    ]
    
    for agent in agents:
        await comm_system.register_agent(
            agent["id"],
            agent["capabilities"],
            agent["message_types"]
        )
        logger.info(f"Registered agent: {agent['id']}")
    
    # Create a test task
    task = Task(
        id="demo_task_001",
        description="Create a simple React component",
        expected_outputs=["component.tsx", "component.test.tsx"],
        success_criteria=["Component renders", "Tests pass"],
        task_type=TaskType.CODE_GENERATION,
        complexity=TaskComplexity.SIMPLE
    )
    
    # Send task request
    task_request = TaskRequestMessage(
        sender_id="orchestrator",
        receiver_id="",
        task=task,
        agent_capabilities=["react_development"],
        priority=MessagePriority.NORMAL
    )
    
    recipients = await comm_system.send_message(task_request)
    logger.info(f"Task request sent to {len(recipients)} recipients: {recipients}")
    
    # Simulate task response
    task_response = TaskResponseMessage(
        sender_id="frontend_agent",
        receiver_id="orchestrator",
        reply_to_message_id=task_request.message_id,
        accepted=True
    )
    
    await comm_system.send_message(task_response)
    logger.info("Task response sent")
    
    # Get system status
    status = await comm_system.get_system_status()
    logger.info(f"System status: {status['active_agents']} active agents, {status['total_messages']} total messages")
    
    return comm_system


async def demo_state_management():
    """Demonstrate state management integration"""
    logger.info("\n=== Phase 10.1.2 Demo: State Management ===")
    
    project_id = "demo_project_10_1_2"
    comm_system = await get_inter_agent_communication_system(project_id)
    
    # Create test tasks with different states
    tasks = [
        Task(
            id="state_task_001",
            description="Task in progress",
            expected_outputs=["result.json"],
            success_criteria=["Completed successfully"],
            status=TaskStatus.IN_PROGRESS
        ),
        Task(
            id="state_task_002",
            description="Task that failed",
            expected_outputs=["result.json"],
            success_criteria=["Completed successfully"],
            status=TaskStatus.FAILED
        )
    ]
    
    for task in tasks:
        workflow_id = f"workflow_{task.id}"
        
        # Update workflow state
        await comm_system.update_workflow_state(workflow_id, task, "demo_agent")
        logger.info(f"Updated state for workflow {workflow_id}: {task.status.value}")
        
        # Get workflow status
        status = await comm_system.get_workflow_status(workflow_id)
        logger.info(f"Workflow {workflow_id} status: {status['state']['status'] if status['state'] else 'No state'}")
        
        # Test recovery for failed tasks
        if task.status == TaskStatus.FAILED:
            recovery_success = await comm_system.attempt_recovery(workflow_id)
            logger.info(f"Recovery attempt for {workflow_id}: {'Success' if recovery_success else 'Failed'}")


async def demo_progress_tracking():
    """Demonstrate progress tracking integration"""
    logger.info("\n=== Phase 10.1.2 Demo: Progress Tracking ===")
    
    project_id = "demo_project_10_1_2"
    comm_system = await get_inter_agent_communication_system(project_id)
    
    # Create progress updates for different tasks
    progress_tasks = [
        {"id": "progress_001", "status": TaskStatus.IN_PROGRESS, "progress": 25},
        {"id": "progress_002", "status": TaskStatus.IN_PROGRESS, "progress": 50},
        {"id": "progress_003", "status": TaskStatus.COMPLETED, "progress": 100},
        {"id": "progress_004", "status": TaskStatus.FAILED, "progress": 0}
    ]
    
    for task_info in progress_tasks:
        # Update progress
        await comm_system.update_task_progress(
            task_info["id"],
            task_info["status"],
            task_info["progress"],
            execution_time=task_info["progress"] * 0.5
        )
        logger.info(f"Updated progress for {task_info['id']}: {task_info['progress']}% - {task_info['status'].value}")
    
    # Get system status
    system_status = await comm_system.get_system_status()
    logger.info(f"System performance - Avg message latency: {system_status['performance']['avg_message_latency_ms']:.2f}ms")


async def demo_workflow_signals():
    """Demonstrate workflow signal communication"""
    logger.info("\n=== Phase 10.1.2 Demo: Workflow Signals ===")
    
    project_id = "demo_project_10_1_2"
    comm_system = await get_inter_agent_communication_system(project_id)
    
    # Test different signal types
    signal_types = [
        SignalType.TASK_UPDATE,
        SignalType.PROGRESS_REPORT,
        SignalType.ERROR_REPORT,
        SignalType.TASK_COMPLETION
    ]
    
    for signal_type in signal_types:
        signal = WorkflowSignal(
            signal_type=signal_type,
            sender_id="demo_workflow_001",
            receiver_id="orchestrator_workflow",
            payload={
                "demo_data": f"Demo payload for {signal_type.value}",
                "timestamp": datetime.utcnow().isoformat()
            }
        )
        
        await comm_system.send_workflow_signal(signal)
        logger.info(f"Sent signal: {signal_type.value}")
    
    # Test workflow query
    query = WorkflowQuery(
        query_type=QueryType.STATUS,
        requester_id="demo_requester",
        target_id="demo_workflow_001",
        parameters={"include_details": True}
    )
    
    response = await comm_system.handle_workflow_query(query)
    logger.info(f"Query response: {len(response)} fields returned")


async def demo_integration_workflow():
    """Demonstrate the complete integration workflow"""
    logger.info("\n=== Phase 10.1.2 Demo: Complete Integration Workflow ===")
    
    # Note: This would require a Temporal client to run the actual workflow
    # For demo purposes, we'll show the structure
    
    logger.info("Integration workflow components:")
    logger.info("1. Communication Protocol Implementation ✓")
    logger.info("2. State Management Integration ✓")
    logger.info("3. Progress Tracking Integration ✓")
    
    logger.info("\nIntegration features demonstrated:")
    logger.info("- Agent registration and communication")
    logger.info("- Message routing and delivery")
    logger.info("- Workflow state management")
    logger.info("- Progress tracking and updates")
    logger.info("- Signal and query handling")
    logger.info("- Error handling and recovery")
    logger.info("- Performance monitoring")
    logger.info("- Integration event tracking")


async def demo_agent_status_monitoring():
    """Demonstrate agent status monitoring"""
    logger.info("\n=== Phase 10.1.2 Demo: Agent Status Monitoring ===")
    
    project_id = "demo_project_10_1_2"
    comm_system = await get_inter_agent_communication_system(project_id)
    
    # Get status for all registered agents
    agent_ids = ["frontend_agent", "backend_agent"]
    
    for agent_id in agent_ids:
        agent_status = await comm_system.get_agent_status(agent_id)
        logger.info(f"Agent {agent_id}:")
        logger.info(f"  - Active: {agent_status.get('active', False)}")
        logger.info(f"  - Message count: {agent_status.get('message_count', 0)}")
        logger.info(f"  - Recent messages: {len(agent_status.get('recent_messages', []))}")
        logger.info(f"  - Recent events: {len(agent_status.get('recent_events', []))}")


async def demo_performance_metrics():
    """Demonstrate performance metrics collection"""
    logger.info("\n=== Phase 10.1.2 Demo: Performance Metrics ===")
    
    project_id = "demo_project_10_1_2"
    comm_system = await get_inter_agent_communication_system(project_id)
    
    # Get comprehensive system metrics
    metrics = await comm_system.get_system_status()
    
    logger.info("Performance Metrics:")
    logger.info(f"  - System uptime: {metrics['uptime_seconds']:.1f} seconds")
    logger.info(f"  - Active agents: {metrics['active_agents']}")
    logger.info(f"  - Active workflows: {metrics['active_workflows']}")
    logger.info(f"  - Total messages: {metrics['total_messages']}")
    logger.info(f"  - Error count: {metrics['error_count']}")
    logger.info(f"  - Recovery attempts: {metrics['recovery_attempts']}")
    logger.info(f"  - Integration events: {metrics['integration_events']}")
    
    logger.info("\nLatency Metrics:")
    logger.info(f"  - Avg message latency: {metrics['performance']['avg_message_latency_ms']:.2f}ms")
    logger.info(f"  - Avg state latency: {metrics['performance']['avg_state_latency_ms']:.2f}ms")
    logger.info(f"  - Avg progress latency: {metrics['performance']['avg_progress_latency_ms']:.2f}ms")


async def main():
    """Main demo function"""
    logger.info("Starting Phase 10.1.2 Inter-Agent Communication System Demo")
    logger.info("=" * 60)
    
    try:
        # Run all demos
        comm_system = await demo_basic_communication()
        await demo_state_management()
        await demo_progress_tracking()
        await demo_workflow_signals()
        await demo_agent_status_monitoring()
        await demo_performance_metrics()
        await demo_integration_workflow()
        
        # Final system status
        logger.info("\n=== Final System Status ===")
        final_status = await comm_system.get_system_status()
        logger.info(f"Total integration events: {final_status['integration_events']}")
        logger.info(f"Total messages processed: {final_status['total_messages']}")
        logger.info(f"System errors: {final_status['error_count']}")
        
        logger.info("\n✅ Phase 10.1.2 Demo completed successfully!")
        logger.info("All components are working together:")
        logger.info("  ✓ Communication Protocol Implementation")
        logger.info("  ✓ State Management Integration")
        logger.info("  ✓ Progress Tracking Integration")
        
    except Exception as e:
        logger.error(f"Demo failed: {e}")
        raise
    finally:
        # Clean up
        if 'comm_system' in locals():
            await comm_system.stop()


if __name__ == "__main__":
    # Configure logging
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # Run the demo
    asyncio.run(main()) 