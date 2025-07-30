"""
Sub-orchestrators for specialized development phases.

These orchestrators handle specific phases of development and are managed
by the top-level hierarchical orchestrator.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum
import asyncio
from datetime import datetime

from pydantic import BaseModel, Field
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from mcp_agent.workflows.llm.augmented_llm import RequestParams
from ..agents.base import BaseDevAgent
from ..agents.development import FrontendDevAgent, BackendDevAgent, DatabaseDevAgent, TestingAgent
from ..agents.test_quality_critic import TestQualityCriticAgent
from ..agents.code_reviewer import CodeReviewerAgent
from ..agents.planner import PlannerAgent, CriticAgent
from .hierarchical_orchestrator import TaskStatus, TaskPriority, HierarchicalTask

class SubOrchestratorType(Enum):
    """Types of sub-orchestrators"""
    PLANNING = "planning"
    DEVELOPMENT = "development"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    INTEGRATION = "integration"

@dataclass
class SubOrchestratorResult:
    """Result from a sub-orchestrator execution"""
    success: bool
    task_id: str
    result_data: Dict[str, Any]
    execution_time: float
    error_message: Optional[str] = None
    artifacts: List[str] = None
    
    def __post_init__(self):
        if self.artifacts is None:
            self.artifacts = []

class PlanningOrchestrator(Orchestrator):
    """
    Sub-orchestrator responsible for planning and task decomposition.
    
    Handles:
    - Initial project planning
    - Task breakdown and refinement
    - Dependency analysis
    - Risk assessment
    """
    
    def __init__(self):
        super().__init__(
            name="planning_orchestrator",
            instruction="""You are a Planning Orchestrator responsible for project planning
            and task decomposition. You work with planning agents to create detailed,
            actionable project plans with clear dependencies and success criteria.
            
            Your responsibilities:
            1. Coordinate with planning agents
            2. Refine and validate project plans
            3. Break down complex tasks
            4. Identify dependencies and critical paths
            5. Assess risks and mitigation strategies""",
            server_names=["zen", "github"],
            llm_factory=AnthropicAugmentedLLM,
            plan_type="full"
        )
        
        self.planner_agent = PlannerAgent()
        self.critic_agent = CriticAgent()

    async def execute_planning_task(self, task: HierarchicalTask) -> SubOrchestratorResult:
        """Execute a planning-related task."""
        start_time = datetime.now()
        
        try:
            # Determine planning action based on task description
            if "initial_plan" in task.description.lower():
                result = await self._create_initial_plan(task)
            elif "refine_plan" in task.description.lower():
                result = await self._refine_plan(task)
            elif "dependency_analysis" in task.description.lower():
                result = await self._analyze_dependencies(task)
            else:
                result = await self._general_planning_task(task)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=True,
                task_id=task.id,
                result_data=result,
                execution_time=execution_time
            )
            
        except Exception as e:
            logger.exception(f"Error in planning orchestrator for task {task.id}")
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=False,
                task_id=task.id,
                result_data={},
                execution_time=execution_time,
                error_message=str(e)
            )

    async def _create_initial_plan(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Create initial project plan."""
        # This would typically work with requirements from task metadata
        requirements_data = task.metadata.get("requirements", {})
        
        # Use planner agent to create plan
        plan_result = await self.planner_agent.execute(
            task_input=f"Create initial project plan: {task.description}",
            task_id=task.id
        )
        
        return {
            "plan": plan_result,
            "planning_phase": "initial",
            "tasks_created": True
        }

    async def _refine_plan(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Refine existing project plan."""
        original_plan = task.metadata.get("original_plan", {})
        feedback = task.metadata.get("feedback", "")
        
        # Use critic agent to review and planner to refine
        review_result = await self.critic_agent.execute(
            task_input=f"Review plan and provide feedback: {original_plan}",
            task_id=f"{task.id}_review"
        )
        
        refined_result = await self.planner_agent.execute(
            task_input=f"Refine plan based on feedback: {feedback}",
            task_id=f"{task.id}_refine"
        )
        
        return {
            "original_plan": original_plan,
            "review_feedback": review_result,
            "refined_plan": refined_result,
            "planning_phase": "refinement"
        }

    async def _analyze_dependencies(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Analyze task dependencies."""
        tasks_data = task.metadata.get("tasks", [])
        
        # Use Zen's analysis tools for dependency analysis
        analysis_result = await self.run_tool(
            "zen",
            "analyze",
            {
                "content": str(tasks_data),
                "analysis_type": "dependency_analysis"
            }
        )
        
        return {
            "dependency_analysis": analysis_result,
            "critical_path": self._extract_critical_path(tasks_data),
            "risk_factors": self._identify_risk_factors(tasks_data)
        }

    async def _general_planning_task(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Handle general planning tasks."""
        result = await self.planner_agent.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        return {
            "planning_result": result,
            "task_type": "general_planning"
        }

    def _extract_critical_path(self, tasks_data: List[Dict]) -> List[str]:
        """Extract critical path from tasks."""
        # Simplified critical path analysis
        # In a real implementation, this would use proper graph algorithms
        return [task.get("id", "") for task in tasks_data if task.get("critical", False)]

    def _identify_risk_factors(self, tasks_data: List[Dict]) -> List[str]:
        """Identify potential risk factors."""
        risks = []
        for task in tasks_data:
            if task.get("complexity", 0) >= 4:
                risks.append(f"High complexity task: {task.get('id', 'unknown')}")
            if len(task.get("dependencies", [])) > 3:
                risks.append(f"Many dependencies: {task.get('id', 'unknown')}")
        return risks

class DevelopmentOrchestrator(Orchestrator):
    """
    Sub-orchestrator responsible for development tasks.
    
    Handles:
    - Frontend development
    - Backend development
    - Database development
    - Code integration
    """
    
    def __init__(self):
        super().__init__(
            name="development_orchestrator",
            instruction="""You are a Development Orchestrator responsible for coordinating
            development tasks across frontend, backend, and database components.
            
            Your responsibilities:
            1. Coordinate development agents
            2. Manage code generation and integration
            3. Ensure code quality and standards
            4. Handle development environment setup
            5. Coordinate with testing orchestrator""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM,
            plan_type="iterative"
        )
        
        self.frontend_dev = FrontendDevAgent()
        self.backend_dev = BackendDevAgent()
        self.database_dev = DatabaseDevAgent()
        self.code_reviewer = CodeReviewerAgent()

    async def execute_development_task(self, task: HierarchicalTask) -> SubOrchestratorResult:
        """Execute a development-related task."""
        start_time = datetime.now()
        
        try:
            # Determine development type and delegate to appropriate agent
            if "frontend" in task.required_capabilities:
                result = await self._execute_frontend_task(task)
            elif "backend" in task.required_capabilities:
                result = await self._execute_backend_task(task)
            elif "database" in task.required_capabilities:
                result = await self._execute_database_task(task)
            else:
                result = await self._execute_general_development_task(task)
            
            # Perform code review
            review_result = await self._review_generated_code(result, task)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=True,
                task_id=task.id,
                result_data={
                    **result,
                    "code_review": review_result
                },
                execution_time=execution_time,
                artifacts=result.get("artifacts", [])
            )
            
        except Exception as e:
            logger.exception(f"Error in development orchestrator for task {task.id}")
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=False,
                task_id=task.id,
                result_data={},
                execution_time=execution_time,
                error_message=str(e)
            )

    async def _execute_frontend_task(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute frontend development task."""
        result = await self.frontend_dev.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        return {
            "development_type": "frontend",
            "code_result": result,
            "artifacts": [f"frontend_{task.id}.jsx", f"frontend_{task.id}.css"]
        }

    async def _execute_backend_task(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute backend development task."""
        result = await self.backend_dev.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        return {
            "development_type": "backend",
            "code_result": result,
            "artifacts": [f"backend_{task.id}.py", f"backend_{task.id}_tests.py"]
        }

    async def _execute_database_task(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute database development task."""
        result = await self.database_dev.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        return {
            "development_type": "database",
            "code_result": result,
            "artifacts": [f"database_{task.id}.sql", f"database_{task.id}_migration.py"]
        }

    async def _execute_general_development_task(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute general development task."""
        # Default to backend development
        result = await self.backend_dev.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        return {
            "development_type": "general",
            "code_result": result,
            "artifacts": [f"general_{task.id}.py"]
        }

    async def _review_generated_code(self, result: Dict[str, Any], task: HierarchicalTask) -> Dict[str, Any]:
        """Review generated code for quality and standards."""
        code_content = result.get("code_result", "")
        
        review_result = await self.code_reviewer.review_code(
            code=code_content,
            file_path=f"{result.get('development_type', 'unknown')}_{task.id}",
            context={
                "task_id": task.id,
                "development_type": result.get("development_type", "unknown")
            }
        )
        
        return {
            "review_passed": review_result.quality_score >= 0.8,
            "quality_score": review_result.quality_score,
            "issues": review_result.issues,
            "recommendations": review_result.recommendations
        }

class TestingOrchestrator(Orchestrator):
    """
    Sub-orchestrator responsible for testing and quality assurance.
    
    Handles:
    - Unit testing
    - Integration testing
    - Quality assurance
    - Test quality evaluation
    """
    
    def __init__(self):
        super().__init__(
            name="testing_orchestrator",
            instruction="""You are a Testing Orchestrator responsible for coordinating
            testing activities and ensuring code quality.
            
            Your responsibilities:
            1. Coordinate testing agents
            2. Manage test generation and execution
            3. Evaluate test quality
            4. Ensure comprehensive coverage
            5. Coordinate with development orchestrator""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM,
            plan_type="iterative"
        )
        
        self.testing_agent = TestingAgent()
        self.test_quality_critic = TestQualityCriticAgent()

    async def execute_testing_task(self, task: HierarchicalTask) -> SubOrchestratorResult:
        """Execute a testing-related task."""
        start_time = datetime.now()
        
        try:
            # Determine testing type
            if "unit_test" in task.description.lower():
                result = await self._execute_unit_testing(task)
            elif "integration_test" in task.description.lower():
                result = await self._execute_integration_testing(task)
            elif "quality_assurance" in task.description.lower():
                result = await self._execute_quality_assurance(task)
            else:
                result = await self._execute_general_testing(task)
            
            # Evaluate test quality
            quality_result = await self._evaluate_test_quality(result, task)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=True,
                task_id=task.id,
                result_data={
                    **result,
                    "quality_evaluation": quality_result
                },
                execution_time=execution_time,
                artifacts=result.get("artifacts", [])
            )
            
        except Exception as e:
            logger.exception(f"Error in testing orchestrator for task {task.id}")
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=False,
                task_id=task.id,
                result_data={},
                execution_time=execution_time,
                error_message=str(e)
            )

    async def _execute_unit_testing(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute unit testing task."""
        result = await self.testing_agent.execute(
            task_input=f"Generate and execute unit tests: {task.description}",
            task_id=task.id
        )
        
        return {
            "testing_type": "unit",
            "test_result": result,
            "artifacts": [f"unit_tests_{task.id}.py", f"unit_test_results_{task.id}.json"]
        }

    async def _execute_integration_testing(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute integration testing task."""
        result = await self.testing_agent.execute(
            task_input=f"Generate and execute integration tests: {task.description}",
            task_id=task.id
        )
        
        return {
            "testing_type": "integration",
            "test_result": result,
            "artifacts": [f"integration_tests_{task.id}.py", f"integration_test_results_{task.id}.json"]
        }

    async def _execute_quality_assurance(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute quality assurance task."""
        result = await self.testing_agent.execute(
            task_input=f"Perform quality assurance: {task.description}",
            task_id=task.id
        )
        
        return {
            "testing_type": "quality_assurance",
            "qa_result": result,
            "artifacts": [f"qa_report_{task.id}.json"]
        }

    async def _execute_general_testing(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute general testing task."""
        result = await self.testing_agent.execute(
            task_input=task.description,
            task_id=task.id
        )
        
        return {
            "testing_type": "general",
            "test_result": result,
            "artifacts": [f"general_tests_{task.id}.py"]
        }

    async def _evaluate_test_quality(self, result: Dict[str, Any], task: HierarchicalTask) -> Dict[str, Any]:
        """Evaluate the quality of generated tests."""
        test_content = result.get("test_result", "")
        
        quality_result = await self.test_quality_critic.evaluate_tests(
            test_code=test_content,
            target_code=task.metadata.get("target_code", ""),
            context={
                "task_id": task.id,
                "testing_type": result.get("testing_type", "unknown")
            }
        )
        
        return {
            "quality_score": quality_result.quality_score,
            "coverage_score": quality_result.coverage_score,
            "issues": quality_result.issues,
            "recommendations": quality_result.recommendations
        }

class IntegrationOrchestrator(Orchestrator):
    """
    Sub-orchestrator responsible for code integration and deployment.
    
    Handles:
    - Code integration
    - Conflict resolution
    - Deployment preparation
    - System integration
    """
    
    def __init__(self):
        super().__init__(
            name="integration_orchestrator",
            instruction="""You are an Integration Orchestrator responsible for coordinating
            code integration, conflict resolution, and deployment preparation.
            
            Your responsibilities:
            1. Coordinate code integration
            2. Resolve merge conflicts
            3. Prepare deployment packages
            4. Ensure system integration
            5. Coordinate with all other orchestrators""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM,
            plan_type="iterative"
        )

    async def execute_integration_task(self, task: HierarchicalTask) -> SubOrchestratorResult:
        """Execute an integration-related task."""
        start_time = datetime.now()
        
        try:
            # Determine integration type
            if "code_integration" in task.description.lower():
                result = await self._execute_code_integration(task)
            elif "conflict_resolution" in task.description.lower():
                result = await self._execute_conflict_resolution(task)
            elif "deployment_prep" in task.description.lower():
                result = await self._execute_deployment_preparation(task)
            else:
                result = await self._execute_general_integration(task)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=True,
                task_id=task.id,
                result_data=result,
                execution_time=execution_time,
                artifacts=result.get("artifacts", [])
            )
            
        except Exception as e:
            logger.exception(f"Error in integration orchestrator for task {task.id}")
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return SubOrchestratorResult(
                success=False,
                task_id=task.id,
                result_data={},
                execution_time=execution_time,
                error_message=str(e)
            )

    async def _execute_code_integration(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute code integration task."""
        # This would typically involve Git operations and code merging
        integration_result = await self.run_tool(
            "github",
            "merge_branch",
            {
                "repository": task.metadata.get("repository", ""),
                "base_branch": "main",
                "head_branch": task.metadata.get("feature_branch", "")
            }
        )
        
        return {
            "integration_type": "code_integration",
            "integration_result": integration_result,
            "artifacts": ["integration_report.json"]
        }

    async def _execute_conflict_resolution(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute conflict resolution task."""
        # Use Zen's analysis tools for conflict resolution
        conflict_analysis = await self.run_tool(
            "zen",
            "analyze",
            {
                "content": task.metadata.get("conflict_data", ""),
                "analysis_type": "conflict_resolution"
            }
        )
        
        return {
            "integration_type": "conflict_resolution",
            "conflict_analysis": conflict_analysis,
            "resolved_conflicts": True,
            "artifacts": ["conflict_resolution_report.json"]
        }

    async def _execute_deployment_preparation(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute deployment preparation task."""
        # Prepare deployment artifacts
        deployment_config = {
            "version": task.metadata.get("version", "1.0.0"),
            "environment": task.metadata.get("environment", "production"),
            "artifacts": task.metadata.get("artifacts", [])
        }
        
        return {
            "integration_type": "deployment_preparation",
            "deployment_config": deployment_config,
            "artifacts": ["deployment_config.json", "deployment_artifacts.zip"]
        }

    async def _execute_general_integration(self, task: HierarchicalTask) -> Dict[str, Any]:
        """Execute general integration task."""
        # General integration logic
        integration_result = await self.run_tool(
            "zen",
            "analyze",
            {
                "content": task.description,
                "analysis_type": "integration_analysis"
            }
        )
        
        return {
            "integration_type": "general",
            "integration_result": integration_result,
            "artifacts": ["general_integration_report.json"]
        } 