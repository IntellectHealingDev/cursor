"""
Hierarchical Orchestrator implementation for Phase 3.1.

This orchestrator implements the top-level hierarchical management system
that coordinates the entire development process through sub-orchestrators.
"""

from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum
import asyncio
from datetime import datetime, timedelta

from pydantic import BaseModel, Field
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from mcp_agent.workflows.llm.augmented_llm import RequestParams
from .base import BaseDevAgent, TaskMetadata
from .planner import PlannerAgent, ProjectPlan, TaskNode
from .requirements import RequirementSpec
from .development import FrontendDevAgent, BackendDevAgent, DatabaseDevAgent, TestingAgent
from .test_quality_critic import TestQualityCriticAgent
from .code_reviewer import CodeReviewerAgent
from .library_evaluation import LibraryEvaluationAgent, EvaluationCriteria

class TaskStatus(Enum):
    """Status of a task in the hierarchical system"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"

class TaskPriority(Enum):
    """Priority levels for tasks"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

@dataclass
class TaskProgress:
    """Progress tracking for a task"""
    task_id: str
    status: TaskStatus
    progress_percentage: float = 0.0
    start_time: Optional[datetime] = None
    estimated_completion: Optional[datetime] = None
    actual_completion: Optional[datetime] = None
    dependencies_completed: List[str] = None
    blocking_tasks: List[str] = None
    error_count: int = 0
    last_error: Optional[str] = None
    
    def __post_init__(self):
        if self.dependencies_completed is None:
            self.dependencies_completed = []
        if self.blocking_tasks is None:
            self.blocking_tasks = []

class SubOrchestratorType(Enum):
    """Types of sub-orchestrators"""
    PLANNING = "planning"
    DEVELOPMENT = "development"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    INTEGRATION = "integration"
    LIBRARY_EVALUATION = "library_evaluation"

class SubOrchestrator(BaseModel):
    """Represents a sub-orchestrator in the hierarchical system"""
    id: str
    name: str
    orchestrator_type: SubOrchestratorType
    capabilities: List[str]
    assigned_tasks: List[str] = []
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.now)
    last_activity: Optional[datetime] = None

class HierarchicalTask(BaseModel):
    """Enhanced task model for hierarchical orchestration"""
    id: str
    title: str
    description: str
    priority: TaskPriority = TaskPriority.MEDIUM
    dependencies: List[str] = []
    required_capabilities: List[str] = []
    assigned_orchestrator: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    progress: Optional[TaskProgress] = None
    metadata: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class ProjectState(BaseModel):
    """Current state of the entire project"""
    project_id: str
    requirements: RequirementSpec
    plan: Optional[ProjectPlan] = None
    tasks: Dict[str, HierarchicalTask] = {}
    sub_orchestrators: Dict[str, SubOrchestrator] = {}
    overall_progress: float = 0.0
    status: TaskStatus = TaskStatus.PENDING
    start_time: Optional[datetime] = None
    estimated_completion: Optional[datetime] = None
    risk_factors: List[str] = []
    active_issues: List[str] = []

class HierarchicalOrchestrator(Orchestrator):
    """
    Top-level orchestrator that manages the entire development process.
    
    This orchestrator implements Phase 3.1 hierarchical management by:
    1. Coordinating sub-orchestrators for different phases
    2. Managing task delegation and dependencies
    3. Tracking progress across the entire project
    4. Handling escalations and error recovery
    """
    
    def __init__(self):
        super().__init__(
            name="hierarchical_orchestrator",
            instruction="""You are the top-level Hierarchical Orchestrator responsible for
            managing the entire development process. You coordinate sub-orchestrators,
            manage task dependencies, track progress, and ensure successful project delivery.
            
            Your responsibilities:
            1. Initialize and manage sub-orchestrators
            2. Delegate tasks to appropriate sub-orchestrators
            3. Monitor progress and handle dependencies
            4. Manage escalations and error recovery
            5. Ensure project completion within constraints
            
            Always maintain a holistic view of the project and make strategic decisions
            to optimize resource allocation and minimize risks.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM,
            plan_type="iterative"  # Use iterative planning for dynamic management
        )
        
        # Initialize sub-orchestrators
        self.sub_orchestrators: Dict[str, SubOrchestrator] = {}
        self.project_state: Optional[ProjectState] = None
        self.task_queue: List[str] = []
        self.active_tasks: Dict[str, HierarchicalTask] = {}
        
        # Initialize specialized agents
        self.planner_agent = PlannerAgent()
        self.frontend_dev = FrontendDevAgent()
        self.backend_dev = BackendDevAgent()
        self.database_dev = DatabaseDevAgent()
        self.testing_agent = TestingAgent()
        self.test_quality_critic = TestQualityCriticAgent()
        self.code_reviewer = CodeReviewerAgent()

    async def initialize_project(
        self,
        requirements: RequirementSpec,
        project_id: str
    ) -> ProjectState:
        """
        Initialize a new project with requirements.
        
        Args:
            requirements: The project requirements specification
            project_id: Unique identifier for the project
            
        Returns:
            ProjectState representing the initialized project
        """
        logger.info(f"Initializing project {project_id}")
        
        # Create project state
        self.project_state = ProjectState(
            project_id=project_id,
            requirements=requirements,
            start_time=datetime.now()
        )
        
        # Initialize sub-orchestrators
        await self._initialize_sub_orchestrators()
        
        # Generate initial project plan
        plan = await self.planner_agent.create_initial_plan(requirements)
        self.project_state.plan = plan
        
        # Convert plan tasks to hierarchical tasks
        await self._convert_plan_to_tasks(plan)
        
        # Initialize task queue
        await self._initialize_task_queue()
        
        logger.info(f"Project {project_id} initialized with {len(self.project_state.tasks)} tasks")
        return self.project_state

    async def execute_project(self) -> ProjectState:
        """
        Execute the entire project through hierarchical orchestration.
        
        Returns:
            Final ProjectState with completion results
        """
        if not self.project_state:
            raise ValueError("Project not initialized. Call initialize_project first.")
        
        logger.info(f"Starting execution of project {self.project_state.project_id}")
        
        self.project_state.status = TaskStatus.IN_PROGRESS
        
        try:
            # Main execution loop
            while not self._is_project_complete():
                # Process task queue
                await self._process_task_queue()
                
                # Update progress
                await self._update_project_progress()
                
                # Handle escalations
                await self._handle_escalations()
                
                # Check for completion
                if self._is_project_complete():
                    break
                
                # Wait before next iteration
                await asyncio.sleep(1)
            
            # Finalize project
            self.project_state.status = TaskStatus.COMPLETED
            logger.info(f"Project {self.project_state.project_id} completed successfully")
            
        except Exception as e:
            logger.exception(f"Error during project execution: {e}")
            self.project_state.status = TaskStatus.FAILED
            self.project_state.active_issues.append(str(e))
        
        return self.project_state

    async def delegate_task(
        self,
        task_id: str,
        orchestrator_type: SubOrchestratorType
    ) -> bool:
        """
        Delegate a task to a specific sub-orchestrator.
        
        Args:
            task_id: ID of the task to delegate
            orchestrator_type: Type of sub-orchestrator to delegate to
            
        Returns:
            True if delegation was successful
        """
        if task_id not in self.project_state.tasks:
            logger.error(f"Task {task_id} not found")
            return False
        
        task = self.project_state.tasks[task_id]
        
        # Find appropriate sub-orchestrator
        orchestrator = self._find_orchestrator_by_type(orchestrator_type)
        if not orchestrator:
            logger.error(f"No orchestrator found for type {orchestrator_type}")
            return False
        
        # Check if task can be delegated (dependencies met)
        if not await self._check_task_dependencies(task):
            logger.info(f"Task {task_id} dependencies not met, keeping in queue")
            return False
        
        # Delegate the task
        try:
            await self._execute_task_delegation(task, orchestrator)
            return True
        except Exception as e:
            logger.exception(f"Error delegating task {task_id}: {e}")
            return False

    async def get_project_status(self) -> Dict[str, Any]:
        """
        Get comprehensive status of the project.
        
        Returns:
            Dictionary with project status information
        """
        if not self.project_state:
            return {"status": "not_initialized"}
        
        return {
            "project_id": self.project_state.project_id,
            "status": self.project_state.status.value,
            "overall_progress": self.project_state.overall_progress,
            "total_tasks": len(self.project_state.tasks),
            "completed_tasks": len([t for t in self.project_state.tasks.values() 
                                  if t.status == TaskStatus.COMPLETED]),
            "active_tasks": len([t for t in self.project_state.tasks.values() 
                               if t.status == TaskStatus.IN_PROGRESS]),
            "blocked_tasks": len([t for t in self.project_state.tasks.values() 
                                if t.status == TaskStatus.BLOCKED]),
            "active_issues": self.project_state.active_issues,
            "sub_orchestrators": {
                oid: {
                    "name": o.name,
                    "type": o.orchestrator_type.value,
                    "status": o.status.value,
                    "assigned_tasks": len(o.assigned_tasks)
                }
                for oid, o in self.project_state.sub_orchestrators.items()
            }
        }

    async def _initialize_sub_orchestrators(self):
        """Initialize all sub-orchestrators for the project."""
        orchestrators = [
            SubOrchestrator(
                id="planning_orchestrator",
                name="Planning Orchestrator",
                orchestrator_type=SubOrchestratorType.PLANNING,
                capabilities=["planning", "task_decomposition", "dependency_analysis"]
            ),
            SubOrchestrator(
                id="development_orchestrator",
                name="Development Orchestrator",
                orchestrator_type=SubOrchestratorType.DEVELOPMENT,
                capabilities=["frontend_development", "backend_development", "database_development"]
            ),
            SubOrchestrator(
                id="testing_orchestrator",
                name="Testing Orchestrator",
                orchestrator_type=SubOrchestratorType.TESTING,
                capabilities=["unit_testing", "integration_testing", "quality_assurance"]
            ),
            SubOrchestrator(
                id="integration_orchestrator",
                name="Integration Orchestrator",
                orchestrator_type=SubOrchestratorType.INTEGRATION,
                capabilities=["code_integration", "conflict_resolution", "deployment"]
            ),
            SubOrchestrator(
                id="library_evaluation_orchestrator",
                name="Library Evaluation Orchestrator",
                orchestrator_type=SubOrchestratorType.LIBRARY_EVALUATION,
                capabilities=["package_research", "security_analysis", "buy_vs_build_decision", "library_integration"]
            )
        ]
        
        for orchestrator in orchestrators:
            self.project_state.sub_orchestrators[orchestrator.id] = orchestrator

    async def _convert_plan_to_tasks(self, plan: ProjectPlan):
        """Convert project plan tasks to hierarchical tasks."""
        for task_node in plan.tasks:
            hierarchical_task = HierarchicalTask(
                id=task_node.id,
                title=task_node.title,
                description=task_node.description,
                dependencies=task_node.dependencies,
                required_capabilities=task_node.required_capabilities,
                priority=self._determine_priority(task_node.estimated_complexity),
                progress=TaskProgress(
                    task_id=task_node.id,
                    status=TaskStatus.PENDING,
                    dependencies_completed=[],
                    blocking_tasks=[]
                )
            )
            self.project_state.tasks[task_node.id] = hierarchical_task

    async def _initialize_task_queue(self):
        """Initialize the task queue with ready tasks."""
        for task_id, task in self.project_state.tasks.items():
            if not task.dependencies:  # No dependencies
                self.task_queue.append(task_id)

    async def _process_task_queue(self):
        """Process tasks in the queue."""
        tasks_to_remove = []
        
        for task_id in self.task_queue:
            task = self.project_state.tasks[task_id]
            
            # Check if task is ready to be processed
            if await self._check_task_dependencies(task):
                # Determine appropriate orchestrator
                orchestrator_type = self._determine_orchestrator_type(task)
                
                # Delegate task
                if await self.delegate_task(task_id, orchestrator_type):
                    tasks_to_remove.append(task_id)
        
        # Remove processed tasks from queue
        for task_id in tasks_to_remove:
            self.task_queue.remove(task_id)

    async def _check_task_dependencies(self, task: HierarchicalTask) -> bool:
        """Check if all dependencies for a task are completed."""
        for dep_id in task.dependencies:
            if dep_id not in self.project_state.tasks:
                logger.warning(f"Dependency {dep_id} not found for task {task.id}")
                return False
            
            dep_task = self.project_state.tasks[dep_id]
            if dep_task.status != TaskStatus.COMPLETED:
                return False
        
        return True

    async def _execute_task_delegation(self, task: HierarchicalTask, orchestrator: SubOrchestrator):
        """Execute the actual task delegation to a sub-orchestrator."""
        # Update task status
        task.status = TaskStatus.IN_PROGRESS
        task.progress.start_time = datetime.now()
        task.assigned_orchestrator = orchestrator.id
        
        # Update orchestrator
        orchestrator.assigned_tasks.append(task.id)
        orchestrator.status = TaskStatus.IN_PROGRESS
        orchestrator.last_activity = datetime.now()
        
        # Execute task based on orchestrator type
        try:
            if orchestrator.orchestrator_type == SubOrchestratorType.DEVELOPMENT:
                await self._execute_development_task(task)
            elif orchestrator.orchestrator_type == SubOrchestratorType.TESTING:
                await self._execute_testing_task(task)
            elif orchestrator.orchestrator_type == SubOrchestratorType.INTEGRATION:
                await self._execute_integration_task(task)
            elif orchestrator.orchestrator_type == SubOrchestratorType.LIBRARY_EVALUATION:
                await self._execute_library_evaluation_task(task)
            else:
                logger.warning(f"Unknown orchestrator type: {orchestrator.orchestrator_type}")
                
        except Exception as e:
            logger.exception(f"Error executing task {task.id}: {e}")
            task.status = TaskStatus.FAILED
            task.progress.error_count += 1
            task.progress.last_error = str(e)

    async def _execute_development_task(self, task: HierarchicalTask):
        """Execute a development task."""
        # Determine which development agent to use
        if "frontend" in task.required_capabilities:
            agent = self.frontend_dev
        elif "backend" in task.required_capabilities:
            agent = self.backend_dev
        elif "database" in task.required_capabilities:
            agent = self.database_dev
        else:
            agent = self.backend_dev  # Default
        
        # Execute the task
        result = await agent.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        # Update task status
        task.status = TaskStatus.COMPLETED
        task.progress.actual_completion = datetime.now()
        task.metadata["result"] = result

    async def _execute_testing_task(self, task: HierarchicalTask):
        """Execute a testing task."""
        # Use testing agent
        result = await self.testing_agent.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        # Update task status
        task.status = TaskStatus.COMPLETED
        task.progress.actual_completion = datetime.now()
        task.metadata["result"] = result

    async def _execute_integration_task(self, task: HierarchicalTask):
        """Execute an integration task."""
        logger.info(f"Executing integration task: {task.id}")
        # Implementation for integration tasks
        # This would typically involve code integration, conflict resolution, etc.
        pass

    async def _execute_library_evaluation_task(self, task: HierarchicalTask):
        """Execute a library evaluation task."""
        logger.info(f"Executing library evaluation task: {task.id}")
        
        try:
            # Extract requirements and tech stack from task metadata
            requirements = task.metadata.get("requirements", [])
            tech_stack = task.metadata.get("tech_stack", {})
            evaluation_criteria = task.metadata.get("evaluation_criteria", None)
            
            if not requirements:
                logger.warning(f"No requirements found for library evaluation task: {task.id}")
                task.status = TaskStatus.FAILED
                task.progress.last_error = "No requirements specified"
                return
            
            # Create library evaluation agent
            library_agent = LibraryEvaluationAgent(
                name=f"library_eval_{task.id}",
                server_names=["zen", "dockashell", "github", "package-docs", "duckduckgo"]
            )
            
            # Evaluate requirements
            evaluation_results = []
            for requirement in requirements:
                result = await library_agent.evaluate_requirement(
                    requirement, tech_stack, evaluation_criteria
                )
                evaluation_results.append(result)
            
            # Generate evaluation summary
            summary = await library_agent.get_evaluation_summary(requirements[0], tech_stack)
            
            # Update task with results
            task.metadata["evaluation_results"] = [result.dict() for result in evaluation_results]
            task.metadata["evaluation_summary"] = summary
            task.status = TaskStatus.COMPLETED
            task.progress.actual_completion = datetime.now()
            
            logger.info(f"Library evaluation completed for task: {task.id}")
            
        except Exception as e:
            logger.exception(f"Error executing library evaluation task {task.id}: {e}")
            task.status = TaskStatus.FAILED
            task.progress.last_error = str(e)
            task.progress.error_count += 1

    async def _update_project_progress(self):
        """Update overall project progress."""
        if not self.project_state.tasks:
            return
        
        completed_tasks = len([t for t in self.project_state.tasks.values() 
                             if t.status == TaskStatus.COMPLETED])
        total_tasks = len(self.project_state.tasks)
        
        self.project_state.overall_progress = (completed_tasks / total_tasks) * 100

    async def _handle_escalations(self):
        """Handle escalations and error recovery."""
        # Check for failed tasks
        failed_tasks = [t for t in self.project_state.tasks.values() 
                       if t.status == TaskStatus.FAILED]
        
        for task in failed_tasks:
            if task.progress.error_count < 3:  # Retry limit
                # Reset task for retry
                task.status = TaskStatus.PENDING
                task.progress.last_error = None
                self.task_queue.append(task.id)
            else:
                # Escalate to human
                self.project_state.active_issues.append(
                    f"Task {task.id} failed after 3 attempts: {task.progress.last_error}"
                )

    def _is_project_complete(self) -> bool:
        """Check if the project is complete."""
        if not self.project_state:
            return False
        
        return (
            self.project_state.status == TaskStatus.COMPLETED or
            self.project_state.status == TaskStatus.FAILED or
            all(t.status in [TaskStatus.COMPLETED, TaskStatus.CANCELLED] 
                for t in self.project_state.tasks.values())
        )

    def _find_orchestrator_by_type(self, orchestrator_type: SubOrchestratorType) -> Optional[SubOrchestrator]:
        """Find a sub-orchestrator by type."""
        for orchestrator in self.project_state.sub_orchestrators.values():
            if orchestrator.orchestrator_type == orchestrator_type:
                return orchestrator
        return None

    def _determine_orchestrator_type(self, task: HierarchicalTask) -> SubOrchestratorType:
        """Determine which orchestrator type should handle a task."""
        if any(cap in task.required_capabilities for cap in ["frontend", "backend", "database"]):
            return SubOrchestratorType.DEVELOPMENT
        elif any(cap in task.required_capabilities for cap in ["testing", "quality"]):
            return SubOrchestratorType.TESTING
        elif any(cap in task.required_capabilities for cap in ["integration", "deployment"]):
            return SubOrchestratorType.INTEGRATION
        elif any(cap in task.required_capabilities for cap in ["package_research", "security_analysis", "buy_vs_build_decision", "library_integration"]):
            return SubOrchestratorType.LIBRARY_EVALUATION
        else:
            return SubOrchestratorType.DEVELOPMENT  # Default

    def _determine_priority(self, complexity: int) -> TaskPriority:
        """Determine task priority based on complexity."""
        if complexity >= 4:
            return TaskPriority.CRITICAL
        elif complexity >= 3:
            return TaskPriority.HIGH
        elif complexity >= 2:
            return TaskPriority.MEDIUM
        else:
            return TaskPriority.LOW

    async def update_project_requirements(self, scope_changes: Dict[str, Any]) -> bool:
        """Update project requirements based on scope changes."""
        try:
            if not self.project_state:
                logger.error("Project state not available")
                return False
            
            # Update requirements based on scope changes
            for key, value in scope_changes.items():
                if hasattr(self.project_state.requirements, key):
                    setattr(self.project_state.requirements, key, value)
                else:
                    logger.warning(f"Unknown requirement field: {key}")
            
            logger.info(f"Updated project requirements: {scope_changes}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update project requirements: {e}")
            return False

    async def update_project_tasks(self, scope_changes: Dict[str, Any]) -> bool:
        """Update project tasks based on scope changes."""
        try:
            if not self.project_state:
                logger.error("Project state not available")
                return False
            
            # Update tasks based on scope changes
            for task_id, changes in scope_changes.items():
                if task_id in self.project_state.tasks:
                    task = self.project_state.tasks[task_id]
                    for key, value in changes.items():
                        if hasattr(task, key):
                            setattr(task, key, value)
                        else:
                            logger.warning(f"Unknown task field: {key}")
                else:
                    logger.warning(f"Task {task_id} not found")
            
            logger.info(f"Updated project tasks: {scope_changes}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update project tasks: {e}")
            return False

    async def update_project_timeline(self, scope_changes: Dict[str, Any]) -> bool:
        """Update project timeline based on scope changes."""
        try:
            if not self.project_state:
                logger.error("Project state not available")
                return False
            
            # Update timeline based on scope changes
            if "estimated_completion" in scope_changes:
                self.project_state.estimated_completion = scope_changes["estimated_completion"]
            
            if "start_time" in scope_changes:
                self.project_state.start_time = scope_changes["start_time"]
            
            logger.info(f"Updated project timeline: {scope_changes}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update project timeline: {e}")
            return False

    async def pause_workflow(self, workflow_id: str) -> bool:
        """Pause a specific workflow."""
        try:
            # Find the workflow in sub-orchestrators
            for orchestrator in self.sub_orchestrators.values():
                if orchestrator.id == workflow_id:
                    orchestrator.status = TaskStatus.BLOCKED
                    logger.info(f"Paused workflow {workflow_id}")
                    return True
            
            logger.warning(f"Workflow {workflow_id} not found")
            return False
            
        except Exception as e:
            logger.error(f"Failed to pause workflow {workflow_id}: {e}")
            return False

    async def resume_workflow(self, workflow_id: str) -> bool:
        """Resume a specific workflow."""
        try:
            # Find the workflow in sub-orchestrators
            for orchestrator in self.sub_orchestrators.values():
                if orchestrator.id == workflow_id:
                    orchestrator.status = TaskStatus.IN_PROGRESS
                    logger.info(f"Resumed workflow {workflow_id}")
                    return True
            
            logger.warning(f"Workflow {workflow_id} not found")
            return False
            
        except Exception as e:
            logger.error(f"Failed to resume workflow {workflow_id}: {e}")
            return False

    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a specific workflow."""
        try:
            # Find the workflow in sub-orchestrators
            for orchestrator in self.sub_orchestrators.values():
                if orchestrator.id == workflow_id:
                    orchestrator.status = TaskStatus.CANCELLED
                    logger.info(f"Cancelled workflow {workflow_id}")
                    return True
            
            logger.warning(f"Workflow {workflow_id} not found")
            return False
            
        except Exception as e:
            logger.error(f"Failed to cancel workflow {workflow_id}: {e}")
            return False 