"""
Phase 10.1.2 Integration Workflow - Inter-Agent Communication System

This module demonstrates the complete integration of:
1. Communication Protocol Implementation
2. State Management Integration
3. Progress Tracking Integration

This workflow shows how all components work together in a unified system.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity, exceptions
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus, TaskType, TaskComplexity
from .inter_agent_communication_system import (
    InterAgentCommunicationSystem, IntegrationEventType,
    get_inter_agent_communication_system
)
from .communication_protocols import (
    MessageType, MessagePriority, AgentMessage, TaskRequestMessage,
    TaskResponseMessage, TaskUpdateMessage
)
from .communication_system import (
    SignalType, WorkflowSignal, WorkflowQuery, QueryType
)


@activity.defn
async def initialize_integration_system(project_id: str) -> Dict[str, Any]:
    """Initialize the inter-agent communication system"""
    try:
        # Get the global communication system
        comm_system = await get_inter_agent_communication_system(project_id)
        
        logger.info(f"Initialized inter-agent communication system for project {project_id}")
        
        return {
            "status": "initialized",
            "project_id": project_id,
            "system_status": "running"
        }
        
    except Exception as e:
        logger.error(f"Failed to initialize integration system: {e}")
        raise


@activity.defn
async def register_test_agents(project_id: str) -> Dict[str, Any]:
    """Register test agents with the communication system"""
    try:
        comm_system = await get_inter_agent_communication_system(project_id)
        
        # Register different types of agents
        agents = [
            {
                "id": "frontend_dev_agent",
                "capabilities": ["react_development", "ui_design", "frontend_testing"],
                "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE, MessageType.HELP_REQUEST]
            },
            {
                "id": "backend_dev_agent", 
                "capabilities": ["api_development", "database_design", "backend_testing"],
                "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE, MessageType.HELP_REQUEST]
            },
            {
                "id": "testing_agent",
                "capabilities": ["unit_testing", "integration_testing", "e2e_testing"],
                "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE, MessageType.TASK_UPDATE]
            },
            {
                "id": "orchestrator_agent",
                "capabilities": ["task_coordination", "workflow_management", "progress_tracking"],
                "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE, MessageType.TASK_UPDATE, MessageType.STATUS_QUERY]
            }
        ]
        
        registered_agents = []
        for agent in agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"],
                agent_type="development"
            )
            registered_agents.append(agent["id"])
            
        logger.info(f"Registered {len(registered_agents)} test agents")
        
        return {
            "registered_agents": registered_agents,
            "total_agents": len(registered_agents)
        }
        
    except Exception as e:
        logger.error(f"Failed to register test agents: {e}")
        raise


@activity.defn
async def create_test_tasks() -> List[Task]:
    """Create test tasks for the integration workflow"""
    try:
        tasks = [
            Task(
                id="task_001",
                description="Create React login component",
                expected_outputs=["login_component.tsx", "login_component.test.tsx"],
                success_criteria=[
                    "Component renders without errors",
                    "Form validation works correctly",
                    "Unit tests pass with >90% coverage"
                ],
                task_type=TaskType.CODE_GENERATION,
                complexity=TaskComplexity.MODERATE,
                priority=5
            ),
            Task(
                id="task_002", 
                description="Implement user authentication API",
                expected_outputs=["auth_controller.py", "auth_service.py", "auth_tests.py"],
                success_criteria=[
                    "API endpoints respond correctly",
                    "JWT token generation works",
                    "Integration tests pass"
                ],
                task_type=TaskType.CODE_GENERATION,
                complexity=TaskComplexity.COMPLEX,
                priority=4
            ),
            Task(
                id="task_003",
                description="Write comprehensive test suite",
                expected_outputs=["test_suite.py", "test_coverage_report.html"],
                success_criteria=[
                    "All tests pass",
                    "Coverage >90%",
                    "No critical bugs found"
                ],
                task_type=TaskType.TESTING,
                complexity=TaskComplexity.MODERATE,
                priority=6
            )
        ]
        
        logger.info(f"Created {len(tasks)} test tasks")
        return tasks
        
    except Exception as e:
        logger.error(f"Failed to create test tasks: {e}")
        raise


@activity.defn
async def simulate_agent_communication(project_id: str, tasks: List[Task]) -> Dict[str, Any]:
    """Simulate agent communication and task execution"""
    try:
        comm_system = await get_inter_agent_communication_system(project_id)
        
        communication_results = []
        
        for task in tasks:
            # Create workflow state
            workflow_id = f"workflow_{task.id}"
            await comm_system.update_workflow_state(workflow_id, task, "orchestrator_agent")
            
            # Simulate task request
            task_request = TaskRequestMessage(
                sender_id="orchestrator_agent",
                receiver_id="",  # Will be routed by the system
                task=task,
                agent_capabilities=["code_generation", "testing"],
                expected_duration=timedelta(minutes=30),
                priority=MessagePriority.HIGH
            )
            
            recipients = await comm_system.send_message(task_request)
            
            # Simulate task response
            task_response = TaskResponseMessage(
                sender_id="frontend_dev_agent" if "React" in task.description else "backend_dev_agent",
                receiver_id="orchestrator_agent",
                reply_to_message_id=task_request.message_id,
                accepted=True,
                estimated_duration=timedelta(minutes=25)
            )
            
            await comm_system.send_message(task_response)
            
            # Simulate task progress updates
            for progress in [25, 50, 75, 100]:
                await asyncio.sleep(0.1)  # Small delay for simulation
                
                task_update = TaskUpdateMessage(
                    sender_id=task_response.sender_id,
                    receiver_id="orchestrator_agent",
                    task_id=task.id,
                    progress_percentage=progress,
                    status=TaskStatus.IN_PROGRESS if progress < 100 else TaskStatus.COMPLETED
                )
                
                await comm_system.send_message(task_update)
                
                # Update progress in the system
                await comm_system.update_task_progress(
                    task.id,
                    task_update.status,
                    task_update.progress_percentage,
                    execution_time=progress * 0.5  # Simulated execution time
                )
            
            communication_results.append({
                "task_id": task.id,
                "recipients": recipients,
                "accepted_by": task_response.sender_id,
                "progress_updates": 4,
                "status": "completed"
            })
            
        logger.info(f"Simulated communication for {len(tasks)} tasks")
        
        return {
            "communication_results": communication_results,
            "total_messages_sent": len(tasks) * 6,  # request + response + 4 updates
            "successful_communications": len(communication_results)
        }
        
    except Exception as e:
        logger.error(f"Failed to simulate agent communication: {e}")
        raise


@activity.defn
async def test_workflow_signals(project_id: str) -> Dict[str, Any]:
    """Test workflow signal communication"""
    try:
        comm_system = await get_inter_agent_communication_system(project_id)
        
        signal_results = []
        
        # Test different types of signals
        signal_types = [
            SignalType.TASK_UPDATE,
            SignalType.PROGRESS_REPORT,
            SignalType.ERROR_REPORT,
            SignalType.TASK_COMPLETION
        ]
        
        for signal_type in signal_types:
            signal = WorkflowSignal(
                signal_type=signal_type,
                sender_id="test_workflow_001",
                receiver_id="orchestrator_workflow",
                payload={
                    "test_data": f"Test payload for {signal_type.value}",
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            await comm_system.send_workflow_signal(signal)
            signal_results.append({
                "signal_type": signal_type.value,
                "sent": True,
                "timestamp": signal.timestamp.isoformat()
            })
            
        # Test workflow queries
        query = WorkflowQuery(
            query_type=QueryType.STATUS,
            requester_id="test_requester",
            target_id="test_workflow_001",
            parameters={"include_details": True}
        )
        
        response = await comm_system.handle_workflow_query(query)
        
        logger.info(f"Tested {len(signal_types)} signal types and 1 query type")
        
        return {
            "signals_sent": len(signal_results),
            "signal_results": signal_results,
            "query_response": response
        }
        
    except Exception as e:
        logger.error(f"Failed to test workflow signals: {e}")
        raise


@activity.defn
async def test_state_management(project_id: str) -> Dict[str, Any]:
    """Test state management integration"""
    try:
        comm_system = await get_inter_agent_communication_system(project_id)
        
        # Create test workflow states
        test_tasks = [
            Task(
                id="state_test_001",
                description="Test state management",
                expected_outputs=["state_test_result.json"],
                success_criteria=["State properly managed"],
                status=TaskStatus.IN_PROGRESS
            ),
            Task(
                id="state_test_002", 
                description="Test state recovery",
                expected_outputs=["recovery_test_result.json"],
                success_criteria=["Recovery successful"],
                status=TaskStatus.FAILED
            )
        ]
        
        state_results = []
        
        for task in test_tasks:
            workflow_id = f"state_workflow_{task.id}"
            
            # Update state
            await comm_system.update_workflow_state(workflow_id, task, "test_agent")
            
            # Get state status
            state_status = await comm_system.get_workflow_status(workflow_id)
            
            state_results.append({
                "workflow_id": workflow_id,
                "task_id": task.id,
                "status": task.status.value,
                "state_managed": state_status is not None
            })
            
            # Test recovery for failed tasks
            if task.status == TaskStatus.FAILED:
                recovery_success = await comm_system.attempt_recovery(workflow_id)
                state_results[-1]["recovery_attempted"] = True
                state_results[-1]["recovery_success"] = recovery_success
        
        logger.info(f"Tested state management for {len(test_tasks)} workflows")
        
        return {
            "state_results": state_results,
            "total_workflows": len(test_tasks),
            "recovery_attempts": len([r for r in state_results if r.get("recovery_attempted", False)])
        }
        
    except Exception as e:
        logger.error(f"Failed to test state management: {e}")
        raise


@activity.defn
async def test_progress_tracking(project_id: str) -> Dict[str, Any]:
    """Test progress tracking integration"""
    try:
        comm_system = await get_inter_agent_communication_system(project_id)
        
        # Create test progress updates
        progress_tasks = [
            {"id": "progress_001", "status": TaskStatus.IN_PROGRESS, "progress": 25},
            {"id": "progress_002", "status": TaskStatus.IN_PROGRESS, "progress": 50},
            {"id": "progress_003", "status": TaskStatus.COMPLETED, "progress": 100},
            {"id": "progress_004", "status": TaskStatus.FAILED, "progress": 0}
        ]
        
        progress_results = []
        
        for task_info in progress_tasks:
            # Update progress
            await comm_system.update_task_progress(
                task_info["id"],
                task_info["status"],
                task_info["progress"],
                execution_time=task_info["progress"] * 0.5
            )
            
            progress_results.append({
                "task_id": task_info["id"],
                "status": task_info["status"].value,
                "progress": task_info["progress"],
                "updated": True
            })
        
        # Get system status
        system_status = await comm_system.get_system_status()
        
        logger.info(f"Tested progress tracking for {len(progress_tasks)} tasks")
        
        return {
            "progress_results": progress_results,
            "system_status": system_status,
            "total_progress_updates": len(progress_tasks)
        }
        
    except Exception as e:
        logger.error(f"Failed to test progress tracking: {e}")
        raise


@activity.defn
async def get_integration_metrics(project_id: str) -> Dict[str, Any]:
    """Get comprehensive integration metrics"""
    try:
        comm_system = await get_inter_agent_communication_system(project_id)
        
        # Get system status
        system_status = await comm_system.get_system_status()
        
        # Get agent statuses
        agent_statuses = {}
        for agent_id in ["frontend_dev_agent", "backend_dev_agent", "testing_agent", "orchestrator_agent"]:
            agent_status = await comm_system.get_agent_status(agent_id)
            agent_statuses[agent_id] = agent_status
        
        # Calculate integration metrics
        total_events = len(comm_system.integration_events)
        event_types = {}
        for event in comm_system.integration_events:
            event_type = event.event_type.value
            event_types[event_type] = event_types.get(event_type, 0) + 1
        
        metrics = {
            "system_status": system_status,
            "agent_statuses": agent_statuses,
            "integration_metrics": {
                "total_events": total_events,
                "event_type_distribution": event_types,
                "active_agents": len(comm_system.active_agents),
                "active_workflows": len(comm_system.active_workflows),
                "total_messages": sum(len(messages) for messages in comm_system.message_history.values()),
                "error_count": comm_system.error_count,
                "recovery_attempts": comm_system.recovery_attempts
            },
            "performance_metrics": {
                "avg_message_latency_ms": system_status.get("performance", {}).get("avg_message_latency_ms", 0),
                "avg_state_latency_ms": system_status.get("performance", {}).get("avg_state_latency_ms", 0),
                "avg_progress_latency_ms": system_status.get("performance", {}).get("avg_progress_latency_ms", 0)
            }
        }
        
        logger.info(f"Generated integration metrics with {total_events} events")
        
        return metrics
        
    except Exception as e:
        logger.error(f"Failed to get integration metrics: {e}")
        raise


@workflow.defn
class Phase1012IntegrationWorkflow:
    """Main workflow for Phase 10.1.2 integration testing"""
    
    @workflow.run
    async def run(self, project_id: str) -> Dict[str, Any]:
        """Execute the complete Phase 10.1.2 integration workflow"""
        
        try:
            # Step 1: Initialize the integration system
            init_result = await workflow.execute_activity(
                initialize_integration_system,
                project_id,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Step 2: Register test agents
            agent_result = await workflow.execute_activity(
                register_test_agents,
                project_id,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Step 3: Create test tasks
            tasks = await workflow.execute_activity(
                create_test_tasks,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Step 4: Simulate agent communication
            comm_result = await workflow.execute_activity(
                simulate_agent_communication,
                project_id,
                tasks,
                start_to_close_timeout=timedelta(minutes=10)
            )
            
            # Step 5: Test workflow signals
            signal_result = await workflow.execute_activity(
                test_workflow_signals,
                project_id,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Step 6: Test state management
            state_result = await workflow.execute_activity(
                test_state_management,
                project_id,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Step 7: Test progress tracking
            progress_result = await workflow.execute_activity(
                test_progress_tracking,
                project_id,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Step 8: Get comprehensive metrics
            metrics = await workflow.execute_activity(
                get_integration_metrics,
                project_id,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Compile final results
            results = {
                "phase": "10.1.2",
                "project_id": project_id,
                "workflow_id": workflow.info().workflow_id,
                "status": "completed",
                "timestamp": datetime.utcnow().isoformat(),
                "results": {
                    "initialization": init_result,
                    "agent_registration": agent_result,
                    "task_creation": {"total_tasks": len(tasks)},
                    "communication_simulation": comm_result,
                    "signal_testing": signal_result,
                    "state_management": state_result,
                    "progress_tracking": progress_result,
                    "integration_metrics": metrics
                },
                "summary": {
                    "total_agents_registered": agent_result["total_agents"],
                    "total_tasks_created": len(tasks),
                    "total_messages_sent": comm_result["total_messages_sent"],
                    "total_signals_sent": signal_result["signals_sent"],
                    "total_workflows_tested": state_result["total_workflows"],
                    "total_progress_updates": progress_result["total_progress_updates"],
                    "total_integration_events": metrics["integration_metrics"]["total_events"]
                }
            }
            
            logger.info(f"Phase 10.1.2 integration workflow completed successfully")
            return results
            
        except Exception as e:
            logger.error(f"Phase 10.1.2 integration workflow failed: {e}")
            
            # Return error results
            return {
                "phase": "10.1.2",
                "project_id": project_id,
                "workflow_id": workflow.info().workflow_id,
                "status": "failed",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }


class Phase1012IntegrationManager:
    """Manager for Phase 10.1.2 integration testing"""
    
    def __init__(self, client):
        self.client = client
        self.task_queue = "phase-10-1-2-task-queue"
        
    async def run_integration_test(self, project_id: str) -> str:
        """Run the Phase 10.1.2 integration test"""
        workflow_id = f"phase-10-1-2-{project_id}-{datetime.utcnow().timestamp()}"
        
        await self.client.start_workflow(
            Phase1012IntegrationWorkflow.run,
            project_id,
            id=workflow_id,
            task_queue=self.task_queue,
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=10),
                maximum_interval=timedelta(minutes=5),
                maximum_attempts=2
            )
        )
        
        logger.info(f"Started Phase 10.1.2 integration workflow: {workflow_id}")
        return workflow_id
        
    async def get_integration_results(self, workflow_id: str) -> Dict[str, Any]:
        """Get results from the integration workflow"""
        try:
            result = await self.client.wait_for_workflow(workflow_id)
            return result
        except exceptions.WorkflowError as e:
            logger.error(f"Workflow {workflow_id} failed: {e}")
            return {"error": str(e)}


# Export key components
__all__ = [
    "Phase1012IntegrationWorkflow",
    "Phase1012IntegrationManager",
    "initialize_integration_system",
    "register_test_agents", 
    "create_test_tasks",
    "simulate_agent_communication",
    "test_workflow_signals",
    "test_state_management",
    "test_progress_tracking",
    "get_integration_metrics"
] 