"""
Main application entry point for Orchestrator AI with Temporal integration.

This module serves as the main entry point for the Orchestrator AI system,
integrating all components with Temporal workflows for Phase 10.1.1.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
import signal
import json
from loguru import logger

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from temporalio.client import Client as TemporalClient
from temporalio.worker import Worker

from src.workflows.temporal_core_integration import (
    TemporalCoreIntegration,
    create_temporal_worker,
    WorkflowType
)
from src.models.task import Task, TaskType, TaskStatus
from src.agents.hierarchical_orchestrator import HierarchicalOrchestrator
from src.agents.requirements import RequirementsAgent
from src.agents.planner import PlannerAgent
from src.workflows.planning_workflow import PlanningWorkflow
from src.workflows.requirements_integration_workflow import RequirementsIntegrationWorkflow
from src.workflows.monitoring_workflow import MonitoringWorkflow
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.workflows.error_handling_workflow import ErrorHandlingWorkflow
from src.workflows.hitl_workflow import HITLWorkflow
from src.workflows.cookbook_workflow import CookbookWorkflow
from src.workflows.library_evaluation_workflow import LibraryEvaluationWorkflow
from src.workflows.performance_optimization_workflow import PerformanceOptimizationWorkflow
from src.workflows.mutation_testing_workflow import MutationTestingWorkflow
from src.workflows.agent_workflows import AgentWorkflowFactory


class OrchestratorAIApplication:
    """Main application class for Orchestrator AI with Temporal integration"""
    
    def __init__(self):
        self.temporal_client: Optional[TemporalClient] = None
        self.temporal_integration: Optional[TemporalCoreIntegration] = None
        self.worker: Optional[Worker] = None
        self.running = False
        self.active_workflows: Dict[str, str] = {}  # project_id -> workflow_id
        
    async def initialize(self):
        """Initialize the application and Temporal client"""
        try:
            logger.info("Initializing Orchestrator AI with Temporal integration...")
            
            # Connect to Temporal
            self.temporal_client = await TemporalClient.connect(
                "localhost:7233",
                namespace="default"
            )
            logger.info("Connected to Temporal server")
            
            # Initialize Temporal integration
            self.temporal_integration = TemporalCoreIntegration(self.temporal_client)
            logger.info("Initialized Temporal core integration")
            
            # Create and start worker
            self.worker = await create_temporal_worker(
                self.temporal_client,
                "orchestrator-task-queue"
            )
            
            logger.info("Orchestrator AI initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Orchestrator AI: {e}")
            raise
    
    async def start_worker(self):
        """Start the Temporal worker"""
        if not self.worker:
            raise RuntimeError("Worker not initialized")
        
        logger.info("Starting Temporal worker...")
        await self.worker.run()
    
    async def start_project(
        self, 
        project_id: str, 
        initial_request: str,
        project_config: Optional[Dict[str, Any]] = None
    ) -> str:
        """Start a new project with the hierarchical orchestrator"""
        if not self.temporal_integration:
            raise RuntimeError("Temporal integration not initialized")
        
        try:
            logger.info(f"Starting project {project_id} with request: {initial_request}")
            
            # Start the main hierarchical orchestrator workflow
            workflow_id = await self.temporal_integration.start_hierarchical_orchestrator_workflow(
                project_id=project_id,
                initial_request=initial_request
            )
            
            # Track the active workflow
            self.active_workflows[project_id] = workflow_id
            
            logger.info(f"Started project {project_id} with workflow {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start project {project_id}: {e}")
            raise
    
    async def get_project_status(self, project_id: str) -> Dict[str, Any]:
        """Get the status of a project"""
        if not self.temporal_integration:
            raise RuntimeError("Temporal integration not initialized")
        
        if project_id not in self.active_workflows:
            return {"error": "Project not found"}
        
        workflow_id = self.active_workflows[project_id]
        
        try:
            # Query the workflow status
            status = await self.temporal_integration.query_workflow_status(workflow_id)
            
            # Get execution state
            execution_state = await self.temporal_integration.get_execution_state(workflow_id)
            
            return {
                "project_id": project_id,
                "workflow_id": workflow_id,
                "status": status,
                "execution_state": execution_state.dict() if execution_state else None
            }
            
        except Exception as e:
            logger.error(f"Failed to get status for project {project_id}: {e}")
            return {"error": str(e)}
    
    async def cancel_project(self, project_id: str) -> bool:
        """Cancel a project"""
        if not self.temporal_integration:
            raise RuntimeError("Temporal integration not initialized")
        
        if project_id not in self.active_workflows:
            logger.warning(f"Project {project_id} not found in active workflows")
            return False
        
        workflow_id = self.active_workflows[project_id]
        
        try:
            success = await self.temporal_integration.cancel_workflow(workflow_id)
            if success:
                del self.active_workflows[project_id]
                logger.info(f"Cancelled project {project_id}")
            return success
            
        except Exception as e:
            logger.error(f"Failed to cancel project {project_id}: {e}")
            return False
    
    async def get_all_projects_status(self) -> Dict[str, Any]:
        """Get status of all active projects"""
        if not self.temporal_integration:
            raise RuntimeError("Temporal integration not initialized")
        
        try:
            all_states = await self.temporal_integration.get_all_execution_states()
            
            return {
                "active_projects": list(self.active_workflows.keys()),
                "execution_states": {
                    workflow_id: state.dict() 
                    for workflow_id, state in all_states.items()
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get all projects status: {e}")
            return {"error": str(e)}
    
    async def start_demo_project(self) -> str:
        """Start a demo project for testing"""
        project_id = f"demo-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        initial_request = """
        Build a simple e-commerce web application with the following features:
        - User authentication (login/register)
        - Product catalog with search and filtering
        - Shopping cart functionality
        - Order management
        - Admin panel for product management
        
        Use modern web technologies:
        - Frontend: React with TypeScript
        - Backend: FastAPI with Python
        - Database: PostgreSQL
        - Authentication: JWT tokens
        - Styling: Tailwind CSS
        """
        
        return await self.start_project(project_id, initial_request)
    
    async def cleanup(self):
        """Clean up resources"""
        logger.info("Cleaning up Orchestrator AI application...")
        
        try:
            # Cancel all active workflows
            for project_id in list(self.active_workflows.keys()):
                await self.cancel_project(project_id)
            
            # Clean up completed workflows
            if self.temporal_integration:
                await self.temporal_integration.cleanup_completed_workflows()
            
            # Close Temporal client
            if self.temporal_client:
                await self.temporal_client.close()
            
            logger.info("Cleanup completed")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")


# Global application instance
app = OrchestratorAIApplication()


async def main():
    """Main entry point"""
    try:
        # Initialize the application
        await app.initialize()
        
        # Start the worker in the background
        worker_task = asyncio.create_task(app.start_worker())
        
        # Start a demo project
        logger.info("Starting demo project...")
        workflow_id = await app.start_demo_project()
        logger.info(f"Demo project started with workflow ID: {workflow_id}")
        
        # Keep the application running
        logger.info("Orchestrator AI is running. Press Ctrl+C to stop.")
        
        # Set up signal handlers for graceful shutdown
        def signal_handler(signum, frame):
            logger.info("Received shutdown signal")
            app.running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Main loop
        while app.running:
            try:
                # Check project status every 30 seconds
                status = await app.get_all_projects_status()
                logger.info(f"Application status: {json.dumps(status, indent=2, default=str)}")
                
                await asyncio.sleep(30)
                
            except KeyboardInterrupt:
                logger.info("Received keyboard interrupt")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                await asyncio.sleep(5)
        
    except Exception as e:
        logger.error(f"Application error: {e}")
        raise
    finally:
        # Cleanup
        await app.cleanup()
        
        # Cancel worker task
        if 'worker_task' in locals():
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Orchestrator AI application stopped")


if __name__ == "__main__":
    # Set up logging
    logger.add(
        "logs/orchestrator-ai.log",
        rotation="1 day",
        retention="7 days",
        level="INFO"
    )
    
    # Run the application
    asyncio.run(main()) 