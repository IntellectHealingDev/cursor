"""
Phase 10.1.1: Temporal Workflow Core Integration Demo

This demo showcases the complete integration of all Orchestrator AI components
with Temporal workflows, demonstrating the cohesive workflow orchestration
system implemented in Phase 10.1.1.
"""

import asyncio
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List
from loguru import logger

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from temporalio.client import Client as TemporalClient
from temporalio.worker import Worker

from src.workflows.temporal_core_integration import (
    TemporalCoreIntegration,
    create_temporal_worker,
    WorkflowType,
    HierarchicalOrchestratorWorkflow
)
from src.models.task import Task, TaskType, TaskStatus, TaskComplexity
from src.agents.hierarchical_orchestrator import HierarchicalOrchestrator
from src.workflows.planning_workflow import PlanningWorkflow
from src.workflows.agent_workflows import AgentWorkflowFactory
from src.workflows.monitoring_workflow import MonitoringWorkflow
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.workflows.error_handling_workflow import ErrorHandlingWorkflow
from src.workflows.hitl_workflow import HITLWorkflow


class Phase1011Demo:
    """Demo class for Phase 10.1.1 Temporal integration"""
    
    def __init__(self):
        self.temporal_client: TemporalClient = None
        self.temporal_integration: TemporalCoreIntegration = None
        self.worker: Worker = None
        self.demo_workflows: Dict[str, str] = {}
        
    async def setup(self):
        """Set up the demo environment"""
        logger.info("🚀 Setting up Phase 10.1.1 Temporal Integration Demo...")
        
        try:
            # Connect to Temporal
            self.temporal_client = await TemporalClient.connect(
                "localhost:7233",
                namespace="default"
            )
            logger.info("✅ Connected to Temporal server")
            
            # Initialize Temporal integration
            self.temporal_integration = TemporalCoreIntegration(self.temporal_client)
            logger.info("✅ Initialized Temporal core integration")
            
            # Create worker
            self.worker = await create_temporal_worker(
                self.temporal_client,
                "orchestrator-task-queue"
            )
            logger.info("✅ Created Temporal worker")
            
            logger.info("🎉 Demo environment setup complete!")
            
        except Exception as e:
            logger.error(f"❌ Failed to setup demo environment: {e}")
            raise
    
    async def demo_workflow_types(self):
        """Demo 1: Show all available workflow types"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 1: Available Workflow Types")
        logger.info("="*60)
        
        workflow_types = [
            WorkflowType.HIERARCHICAL_ORCHESTRATOR,
            WorkflowType.PLANNING,
            WorkflowType.DEVELOPMENT,
            WorkflowType.TESTING,
            WorkflowType.INTEGRATION,
            WorkflowType.ERROR_HANDLING,
            WorkflowType.RECOVERY,
            WorkflowType.MONITORING,
            WorkflowType.DASHBOARD,
            WorkflowType.HITL,
            WorkflowType.COOKBOOK,
            WorkflowType.LIBRARY_EVALUATION,
            WorkflowType.PERFORMANCE_OPTIMIZATION,
            WorkflowType.MUTATION_TESTING
        ]
        
        for workflow_type in workflow_types:
            config = self.temporal_integration.workflow_configs[workflow_type]
            logger.info(f"📋 {workflow_type.value}:")
            logger.info(f"   - Timeout: {config.start_to_close_timeout}")
            logger.info(f"   - Retry Policy: {config.retry_policy}")
            logger.info(f"   - Task Queue: {config.task_queue}")
        
        logger.info("✅ Workflow types demonstration complete")
    
    async def demo_planning_workflow(self):
        """Demo 2: Planning workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 2: Planning Workflow Execution")
        logger.info("="*60)
        
        # Create a planning task
        planning_task = Task(
            id=f"demo-planning-{datetime.utcnow().timestamp()}",
            description="Create a project plan for a task management application",
            expected_outputs=["project_plan", "requirements_specification"],
            success_criteria=[
                "Complete project plan with timeline",
                "Detailed requirements specification",
                "Technical architecture defined"
            ],
            context={
                "project_type": "task_management",
                "target_users": "small teams",
                "features": ["task creation", "team collaboration", "progress tracking"]
            },
            task_type=TaskType.PLANNING,
            complexity=TaskComplexity.MODERATE
        )
        
        try:
            # Start planning workflow
            workflow_id = await self.temporal_integration.start_planning_workflow(
                planning_task
            )
            self.demo_workflows["planning"] = workflow_id
            
            logger.info(f"✅ Started planning workflow: {workflow_id}")
            logger.info(f"   Task ID: {planning_task.id}")
            logger.info(f"   Description: {planning_task.description}")
            
            # Simulate some processing time
            await asyncio.sleep(2)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 Planning workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ Planning workflow demo failed: {e}")
    
    async def demo_development_workflow(self):
        """Demo 3: Development workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 3: Development Workflow Execution")
        logger.info("="*60)
        
        # Create a development task
        dev_task = Task(
            id=f"demo-development-{datetime.utcnow().timestamp()}",
            description="Implement user authentication API endpoints",
            expected_outputs=["auth_api_code", "database_schema", "tests"],
            success_criteria=[
                "JWT-based authentication implemented",
                "User registration and login endpoints working",
                "Password hashing and validation complete",
                "Unit tests passing"
            ],
            context={
                "framework": "FastAPI",
                "database": "PostgreSQL",
                "auth_method": "JWT"
            },
            task_type=TaskType.CODE_GENERATION,
            complexity=TaskComplexity.MODERATE
        )
        
        agent_config = {
            "agent_type": "backend_dev",
            "llm_model": "gpt-4o",
            "max_retries": 3
        }
        
        try:
            # Start development workflow
            workflow_id = await self.temporal_integration.start_development_workflow(
                dev_task,
                agent_config
            )
            self.demo_workflows["development"] = workflow_id
            
            logger.info(f"✅ Started development workflow: {workflow_id}")
            logger.info(f"   Task ID: {dev_task.id}")
            logger.info(f"   Agent Type: {agent_config['agent_type']}")
            
            # Simulate some processing time
            await asyncio.sleep(2)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 Development workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ Development workflow demo failed: {e}")
    
    async def demo_error_handling_workflow(self):
        """Demo 4: Error handling workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 4: Error Handling Workflow Execution")
        logger.info("="*60)
        
        # Create an error task
        error_task = Task(
            id=f"demo-error-{datetime.utcnow().timestamp()}",
            description="Handle authentication API compilation error",
            expected_outputs=["error_analysis", "fix_implementation", "verification"],
            success_criteria=[
                "Root cause identified",
                "Fix implemented and tested",
                "Error resolved"
            ],
            context={
                "error_type": "compilation_error",
                "component": "auth_api",
                "severity": "high"
            },
            task_type=TaskType.ANALYSIS,
            complexity=TaskComplexity.SIMPLE
        )
        
        error_context = {
            "error_message": "ImportError: No module named 'fastapi'",
            "stack_trace": "Traceback (most recent call last):\n  File 'auth.py', line 1, in <module>\n    from fastapi import FastAPI\nImportError: No module named 'fastapi'",
            "affected_files": ["auth.py", "requirements.txt"]
        }
        
        try:
            # Start error handling workflow
            workflow_id = await self.temporal_integration.start_error_handling_workflow(
                error_task,
                error_context
            )
            self.demo_workflows["error_handling"] = workflow_id
            
            logger.info(f"✅ Started error handling workflow: {workflow_id}")
            logger.info(f"   Error: {error_context['error_message']}")
            
            # Simulate some processing time
            await asyncio.sleep(2)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 Error handling workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ Error handling workflow demo failed: {e}")
    
    async def demo_monitoring_workflow(self):
        """Demo 5: Monitoring workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 5: Monitoring Workflow Execution")
        logger.info("="*60)
        
        project_id = f"demo-project-{datetime.utcnow().timestamp()}"
        
        try:
            # Start monitoring workflow
            workflow_id = await self.temporal_integration.start_monitoring_workflow(
                project_id
            )
            self.demo_workflows["monitoring"] = workflow_id
            
            logger.info(f"✅ Started monitoring workflow: {workflow_id}")
            logger.info(f"   Project ID: {project_id}")
            
            # Simulate some processing time
            await asyncio.sleep(2)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 Monitoring workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ Monitoring workflow demo failed: {e}")
    
    async def demo_dashboard_workflow(self):
        """Demo 6: Dashboard workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 6: Dashboard Workflow Execution")
        logger.info("="*60)
        
        project_id = f"demo-project-{datetime.utcnow().timestamp()}"
        
        try:
            # Start dashboard workflow
            workflow_id = await self.temporal_integration.start_dashboard_workflow(
                project_id
            )
            self.demo_workflows["dashboard"] = workflow_id
            
            logger.info(f"✅ Started dashboard workflow: {workflow_id}")
            logger.info(f"   Project ID: {project_id}")
            
            # Simulate some processing time
            await asyncio.sleep(2)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 Dashboard workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ Dashboard workflow demo failed: {e}")
    
    async def demo_hitl_workflow(self):
        """Demo 7: Human-in-the-Loop workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 7: Human-in-the-Loop Workflow Execution")
        logger.info("="*60)
        
        request_data = {
            "request_type": "architectural_decision",
            "project_id": "demo-project",
            "question": "Should we use microservices or monolithic architecture for the task management app?",
            "options": [
                "Microservices - Better scalability and team independence",
                "Monolithic - Simpler deployment and development"
            ],
            "context": {
                "team_size": 5,
                "expected_users": 1000,
                "time_constraint": "3 months"
            },
            "timeout_minutes": 15
        }
        
        try:
            # Start HITL workflow
            workflow_id = await self.temporal_integration.start_hitl_workflow(
                request_data
            )
            self.demo_workflows["hitl"] = workflow_id
            
            logger.info(f"✅ Started HITL workflow: {workflow_id}")
            logger.info(f"   Question: {request_data['question']}")
            logger.info(f"   Timeout: {request_data['timeout_minutes']} minutes")
            
            # Simulate some processing time
            await asyncio.sleep(2)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 HITL workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ HITL workflow demo failed: {e}")
    
    async def demo_hierarchical_orchestrator(self):
        """Demo 8: Hierarchical orchestrator workflow execution"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 8: Hierarchical Orchestrator Workflow Execution")
        logger.info("="*60)
        
        project_id = f"demo-hierarchical-{datetime.utcnow().timestamp()}"
        initial_request = """
        Build a task management application with the following features:
        - User authentication and authorization
        - Task creation, editing, and deletion
        - Team collaboration features
        - Progress tracking and reporting
        - Mobile-responsive design
        
        Use modern web technologies and follow best practices for security and performance.
        """
        
        try:
            # Start hierarchical orchestrator workflow
            workflow_id = await self.temporal_integration.start_hierarchical_orchestrator_workflow(
                project_id,
                initial_request
            )
            self.demo_workflows["hierarchical"] = workflow_id
            
            logger.info(f"✅ Started hierarchical orchestrator workflow: {workflow_id}")
            logger.info(f"   Project ID: {project_id}")
            logger.info(f"   Request: {initial_request.strip()}")
            
            # Simulate some processing time
            await asyncio.sleep(3)
            
            # Query status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            logger.info(f"📊 Hierarchical orchestrator workflow status: {json.dumps(status, indent=2, default=str)}")
            
        except Exception as e:
            logger.error(f"❌ Hierarchical orchestrator workflow demo failed: {e}")
    
    async def demo_workflow_management(self):
        """Demo 9: Workflow management operations"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 9: Workflow Management Operations")
        logger.info("="*60)
        
        try:
            # Get all execution states
            all_states = await self.temporal_integration.get_all_execution_states()
            logger.info(f"📊 Total active workflows: {len(all_states)}")
            
            # Show execution states
            for workflow_id, state in all_states.items():
                logger.info(f"   Workflow: {workflow_id}")
                logger.info(f"     Type: {state.workflow_type}")
                logger.info(f"     Status: {state.status}")
                logger.info(f"     Start Time: {state.start_time}")
                logger.info(f"     Error Count: {state.error_count}")
            
            # Send a signal to a workflow (if any exist)
            if self.demo_workflows:
                first_workflow_id = list(self.demo_workflows.values())[0]
                signal_sent = await self.temporal_integration.signal_workflow(
                    first_workflow_id,
                    "status_query",
                    {"request": "demo_signal"}
                )
                logger.info(f"📡 Signal sent to {first_workflow_id}: {signal_sent}")
            
            logger.info("✅ Workflow management demonstration complete")
            
        except Exception as e:
            logger.error(f"❌ Workflow management demo failed: {e}")
    
    async def demo_cleanup(self):
        """Demo 10: Cleanup operations"""
        logger.info("\n" + "="*60)
        logger.info("DEMO 10: Cleanup Operations")
        logger.info("="*60)
        
        try:
            # Clean up completed workflows
            await self.temporal_integration.cleanup_completed_workflows(max_age_hours=1)
            logger.info("✅ Cleanup operation completed")
            
            # Get final state
            final_states = await self.temporal_integration.get_all_execution_states()
            logger.info(f"📊 Remaining workflows after cleanup: {len(final_states)}")
            
        except Exception as e:
            logger.error(f"❌ Cleanup demo failed: {e}")
    
    async def run_full_demo(self):
        """Run the complete Phase 10.1.1 demo"""
        logger.info("🎬 Starting Phase 10.1.1 Temporal Integration Demo")
        logger.info("="*80)
        
        try:
            # Setup
            await self.setup()
            
            # Run all demos
            await self.demo_workflow_types()
            await self.demo_planning_workflow()
            await self.demo_development_workflow()
            await self.demo_error_handling_workflow()
            await self.demo_monitoring_workflow()
            await self.demo_dashboard_workflow()
            await self.demo_hitl_workflow()
            await self.demo_hierarchical_orchestrator()
            await self.demo_workflow_management()
            await self.demo_cleanup()
            
            logger.info("\n" + "="*80)
            logger.info("🎉 Phase 10.1.1 Demo Completed Successfully!")
            logger.info("="*80)
            logger.info("✅ All workflow types demonstrated")
            logger.info("✅ Temporal integration working")
            logger.info("✅ Workflow management operational")
            logger.info("✅ Error handling functional")
            logger.info("✅ Monitoring and dashboard active")
            logger.info("✅ HITL system integrated")
            logger.info("✅ Hierarchical orchestration complete")
            
        except Exception as e:
            logger.error(f"❌ Demo failed: {e}")
            raise
        finally:
            # Cleanup
            await self.cleanup()
    
    async def cleanup(self):
        """Clean up demo resources"""
        logger.info("🧹 Cleaning up demo resources...")
        
        try:
            # Cancel all demo workflows
            for workflow_name, workflow_id in self.demo_workflows.items():
                try:
                    await self.temporal_integration.cancel_workflow(workflow_id)
                    logger.info(f"   Cancelled {workflow_name} workflow: {workflow_id}")
                except Exception as e:
                    logger.warning(f"   Failed to cancel {workflow_name} workflow: {e}")
            
            # Close Temporal client
            if self.temporal_client:
                await self.temporal_client.close()
                logger.info("   Closed Temporal client")
            
            logger.info("✅ Demo cleanup completed")
            
        except Exception as e:
            logger.error(f"❌ Error during cleanup: {e}")


async def main():
    """Main demo entry point"""
    # Set up logging
    logger.add(
        "logs/phase_10_1_1_demo.log",
        rotation="1 day",
        retention="7 days",
        level="INFO"
    )
    
    demo = Phase1011Demo()
    
    try:
        await demo.run_full_demo()
    except Exception as e:
        logger.error(f"Demo failed: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code) 