#!/usr/bin/env python3
"""
Phase 3.2 Communication System Demo

This script demonstrates the key features of the communication system
implemented in Phase 3.2, including workflows, state management, and
inter-agent communication.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any

from src.models.task import Task, TaskStatus
from src.workflows.communication_system import (
    WorkflowManager, SignalType, QueryType, WorkflowState
)
from src.workflows.state_manager import (
    state_store, state_coordinator, recovery_manager, state_monitor
)
from src.workflows.communication_protocols import (
    communication_protocol, TaskRequestMessage, HelpRequestMessage,
    MessageType, MessagePriority
)


async def demo_communication_system():
    """Demonstrate the communication system functionality"""
    
    print("🚀 Phase 3.2 Communication System Demo")
    print("=" * 50)
    
    # 1. Initialize communication protocol
    print("\n1. Starting Communication Protocol...")
    await communication_protocol.start()
    
    # 2. Register agents
    print("\n2. Registering Agents...")
    communication_protocol.register_agent(
        "frontend_agent",
        ["react", "typescript", "frontend_development"],
        [MessageType.TASK_REQUEST, MessageType.HELP_REQUEST, MessageType.TASK_RESPONSE]
    )
    
    communication_protocol.register_agent(
        "backend_agent",
        ["python", "fastapi", "backend_development"],
        [MessageType.TASK_REQUEST, MessageType.HELP_REQUEST, MessageType.TASK_RESPONSE]
    )
    
    communication_protocol.register_agent(
        "qa_agent",
        ["testing", "code_review", "quality_assurance"],
        [MessageType.TASK_REQUEST, MessageType.HELP_REQUEST, MessageType.TASK_RESPONSE]
    )
    
    print(f"   Registered agents: {communication_protocol.get_active_agents()}")
    
    # 3. Demonstrate state management
    print("\n3. State Management Demo...")
    
    # Create sample tasks
    frontend_task = Task(
        id="frontend-task-1",
        description="Create React login component",
        expected_outputs=["LoginForm.tsx", "LoginForm.test.tsx"],
        success_criteria=["Component renders correctly", "Tests pass"],
        context={"framework": "react", "language": "typescript"}
    )
    
    backend_task = Task(
        id="backend-task-1",
        description="Create authentication API endpoint",
        expected_outputs=["auth_router.py", "auth_models.py"],
        success_criteria=["API responds correctly", "Tests pass"],
        context={"framework": "fastapi", "language": "python"}
    )
    
    # Create workflow states
    frontend_state = WorkflowState(
        workflow_id="frontend-workflow-1",
        task=frontend_task,
        status=TaskStatus.IN_PROGRESS,
        current_agent_id="frontend_agent"
    )
    
    backend_state = WorkflowState(
        workflow_id="backend-workflow-1",
        task=backend_task,
        status=TaskStatus.PENDING,
        current_agent_id="backend_agent"
    )
    
    # Store states
    state_store.set_state("frontend-workflow-1", frontend_state)
    state_store.set_state("backend-workflow-1", backend_state)
    
    print(f"   Created {len(state_store.get_all_states())} workflow states")
    
    # 4. Demonstrate state monitoring
    print("\n4. State Monitoring Demo...")
    
    system_metrics = state_monitor.get_system_metrics()
    print(f"   System Metrics:")
    print(f"     - Total workflows: {system_metrics['total_workflows']}")
    print(f"     - Active workflows: {system_metrics['active_workflows']}")
    print(f"     - Completed workflows: {system_metrics['completed_workflows']}")
    print(f"     - Failed workflows: {system_metrics['failed_workflows']}")
    
    # 5. Demonstrate inter-agent communication
    print("\n5. Inter-Agent Communication Demo...")
    
    # Send task request
    task_request = TaskRequestMessage(
        sender_id="orchestrator",
        receiver_id="",
        task=frontend_task,
        agent_capabilities=["frontend_development"],
        priority=MessagePriority.HIGH
    )
    
    recipients = await communication_protocol.send_message(task_request)
    print(f"   Task request sent to {len(recipients)} agents")
    
    # Send help request
    help_request = HelpRequestMessage(
        sender_id="backend_agent",
        receiver_id="",
        problem_description="Need help with API integration patterns",
        requested_capabilities=["frontend_development"],
        urgency=MessagePriority.NORMAL
    )
    
    recipients = await communication_protocol.send_message(help_request)
    print(f"   Help request sent to {len(recipients)} agents")
    
    # 6. Demonstrate state updates
    print("\n6. State Updates Demo...")
    
    # Update frontend task progress
    state_store.update_state("frontend-workflow-1", {
        "status": TaskStatus.IN_PROGRESS,
        "metadata": {"progress": 75, "current_step": "styling"}
    })
    
    # Update backend task status
    state_store.update_state("backend-workflow-1", {
        "status": TaskStatus.IN_PROGRESS,
        "current_agent_id": "backend_agent"
    })
    
    # Get updated metrics
    updated_metrics = state_monitor.get_system_metrics()
    print(f"   Updated active workflows: {updated_metrics['active_workflows']}")
    
    # 7. Demonstrate error handling and recovery
    print("\n7. Error Handling and Recovery Demo...")
    
    # Create a failed workflow state
    failed_task = Task(
        id="failed-task-1",
        description="This task will fail",
        expected_outputs=["output.txt"],
        success_criteria=["Task completes"]
    )
    
    failed_state = WorkflowState(
        workflow_id="failed-workflow-1",
        task=failed_task,
        status=TaskStatus.FAILED,
        error_count=1
    )
    
    state_store.set_state("failed-workflow-1", failed_state)
    
    # Attempt recovery
    recovery_success = await recovery_manager.recover_workflow_state("failed-workflow-1")
    print(f"   Recovery attempt successful: {recovery_success}")
    
    recovered_state = state_store.get_state("failed-workflow-1")
    print(f"   Recovered state status: {recovered_state.status}")
    
    # 8. Demonstrate performance metrics
    print("\n8. Performance Metrics Demo...")
    
    # Simulate some completed workflows
    for i in range(3):
        completed_task = Task(
            id=f"completed-task-{i}",
            description=f"Completed task {i}",
            expected_outputs=[f"output-{i}.txt"],
            success_criteria=["Task completed"]
        )
        
        completed_state = WorkflowState(
            workflow_id=f"completed-workflow-{i}",
            task=completed_task,
            status=TaskStatus.COMPLETED
        )
        
        # Simulate different completion times
        completed_state.task.created_at = datetime.utcnow() - timedelta(minutes=i+1)
        completed_state.task.updated_at = datetime.utcnow()
        
        state_store.set_state(f"completed-workflow-{i}", completed_state)
    
    # Get performance metrics
    performance_metrics = state_monitor.get_performance_metrics(timedelta(hours=1))
    print(f"   Performance Metrics:")
    print(f"     - Workflows completed: {performance_metrics['workflows_completed']}")
    print(f"     - Average duration: {performance_metrics['avg_workflow_duration']:.2f} seconds")
    print(f"     - Error rate: {performance_metrics['error_rate']:.2%}")
    
    # 9. Demonstrate state consistency checking
    print("\n9. State Consistency Demo...")
    
    # Create an inconsistent state (orphaned child)
    parent_state = WorkflowState(
        workflow_id="parent-workflow",
        task=Task(
            id="parent-task",
            description="Parent task",
            expected_outputs=["output"],
            success_criteria=["success"]
        )
    )
    parent_state.metadata["child_workflows"] = ["orphaned-child"]
    state_store.set_state("parent-workflow", parent_state)
    
    # Check for inconsistencies
    inconsistencies = await recovery_manager.check_state_consistency()
    print(f"   Found {len(inconsistencies)} state inconsistencies:")
    for inc in inconsistencies:
        print(f"     - {inc}")
    
    # 10. Cleanup and shutdown
    print("\n10. Cleanup and Shutdown...")
    
    # Stop communication protocol
    await communication_protocol.stop()
    
    # Clean up test states
    test_workflow_ids = [
        "frontend-workflow-1", "backend-workflow-1", "failed-workflow-1",
        "parent-workflow"
    ] + [f"completed-workflow-{i}" for i in range(3)]
    
    for workflow_id in test_workflow_ids:
        state_store.remove_state(workflow_id)
    
    print("   Cleanup completed")
    
    print("\n✅ Phase 3.2 Communication System Demo Completed!")
    print("\nKey Features Demonstrated:")
    print("  • Inter-agent communication with capability-based routing")
    print("  • Persistent state management with automatic recovery")
    print("  • Real-time monitoring and performance metrics")
    print("  • Error handling and state consistency checking")
    print("  • Scalable message queuing and processing")


async def demo_workflow_manager():
    """Demonstrate workflow manager functionality (requires Temporal)"""
    
    print("\n🔄 Workflow Manager Demo (Temporal Integration)")
    print("=" * 50)
    
    try:
        from temporalio.client import Client
        
        # Connect to Temporal (if available)
        client = await Client.connect("localhost:7233")
        manager = WorkflowManager(client)
        
        print("   Connected to Temporal server")
        print("   Workflow manager initialized")
        
        # Note: Full workflow execution would require Temporal worker setup
        print("   Note: Full workflow execution requires Temporal worker setup")
        
    except Exception as e:
        print(f"   Temporal connection failed: {e}")
        print("   This is expected if Temporal is not running")


def main():
    """Main demo function"""
    print("Phase 3.2 Communication System Demo")
    print("This demo showcases the communication infrastructure implemented in Phase 3.2")
    
    # Run the main demo
    asyncio.run(demo_communication_system())
    
    # Run workflow manager demo
    asyncio.run(demo_workflow_manager())
    
    print("\n📚 For more information, see:")
    print("  • Documentation: orchestrator/docs/phase_3.2_communication_system.md")
    print("  • Source code: orchestrator/src/workflows/")
    print("  • Tests: orchestrator/tests/test_communication_system.py")


if __name__ == "__main__":
    main() 