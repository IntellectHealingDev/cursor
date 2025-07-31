"""
Library Evaluation Integration Workflow for the Orchestrator AI system.

This workflow provides integration points for library evaluation within the main
orchestration workflow, implementing the "Buy vs. Build" strategy.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..agents.library_evaluation import (
    LibraryEvaluationAgent, EvaluationCriteria, EvaluationResult,
    PackageInfo
)
from ..agents.planner import PlannerAgent
from ..agents.code_reviewer import CodeReviewerAgent
from .communication_system import AgentWorkflow, SignalType, WorkflowSignal, WorkflowState
from .library_evaluation_workflow import LibraryEvaluationWorkflow
from .buy_vs_build_orchestrator import BuyVsBuildOrchestrator


@activity.defn
async def create_library_evaluation_integration_agents(agent_configs: Dict[str, Any]) -> Dict[str, Any]:
    """Activity to create all agents needed for library evaluation integration"""
    try:
        agents = {}
        
        # Create library evaluation agent
        if "library_evaluation" in agent_configs:
            agents["library_evaluation"] = LibraryEvaluationAgent(
                **agent_configs["library_evaluation"]
            )
        
        # Create planner agent for task decomposition
        if "planner" in agent_configs:
            agents["planner"] = PlannerAgent(**agent_configs["planner"])
        
        # Create code reviewer for technical assessment
        if "code_reviewer" in agent_configs:
            agents["code_reviewer"] = CodeReviewerAgent(**agent_configs["code_reviewer"])
        
        return agents
        
    except Exception as e:
        logger.error(f"Error creating library evaluation integration agents: {e}")
        raise


@activity.defn
async def analyze_project_requirements(
    planner: PlannerAgent,
    project_description: str,
    tech_stack: Dict[str, str]
) -> List[str]:
    """Activity to analyze project requirements and identify library evaluation needs"""
    try:
        # Use planner to break down project into requirements
        plan_prompt = f"""
        Analyze the following project description and identify requirements that might benefit from library evaluation:
        
        Project: {project_description}
        Tech Stack: {tech_stack}
        
        For each requirement, determine if it's a good candidate for the "Buy vs. Build" strategy.
        Focus on requirements that are:
        1. Common functionality (authentication, database ORM, UI components, etc.)
        2. Complex enough to warrant evaluation
        3. Not core business logic
        
        Return a list of requirement descriptions that should be evaluated.
        """
        
        result = await planner.execute(plan_prompt, task_id="requirement_analysis")
        
        # Parse the result to extract requirements
        requirements = await _parse_requirements_from_plan(result)
        
        return requirements
        
    except Exception as e:
        logger.error(f"Error analyzing project requirements: {e}")
        raise


@activity.defn
async def evaluate_library_candidates(
    library_agent: LibraryEvaluationAgent,
    requirements: List[str],
    tech_stack: Dict[str, str],
    evaluation_criteria: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """Activity to evaluate library candidates for requirements"""
    try:
        eval_criteria = None
        if evaluation_criteria:
            eval_criteria = EvaluationCriteria(**evaluation_criteria)
        
        results = []
        for requirement in requirements:
            result = await library_agent.evaluate_requirement(
                requirement, tech_stack, eval_criteria
            )
            results.append(result.dict())
        
        return results
        
    except Exception as e:
        logger.error(f"Error evaluating library candidates: {e}")
        raise


@activity.defn
async def generate_library_selection_report(
    evaluation_results: List[Dict[str, Any]],
    requirements: List[str],
    tech_stack: Dict[str, str]
) -> Dict[str, Any]:
    """Activity to generate a comprehensive library selection report"""
    try:
        # Categorize results
        buy_recommendations = []
        build_recommendations = []
        consider_recommendations = []
        
        for i, result in enumerate(evaluation_results):
            requirement = requirements[i]
            recommendation = result.get("recommendation", "build")
            
            item = {
                "requirement": requirement,
                "result": result,
                "package": result.get("package", {}),
                "reasoning": result.get("reasoning", ""),
                "risks": result.get("risks", [])
            }
            
            if recommendation == "buy":
                buy_recommendations.append(item)
            elif recommendation == "consider":
                consider_recommendations.append(item)
            else:
                build_recommendations.append(item)
        
        # Calculate metrics
        total_requirements = len(requirements)
        buy_count = len(buy_recommendations)
        build_count = len(build_recommendations)
        consider_count = len(consider_recommendations)
        
        # Estimate savings
        estimated_savings_hours = 0
        for item in buy_recommendations:
            time_estimate = item["result"].get("estimated_integration_time", "days")
            if time_estimate == "hours":
                estimated_savings_hours += 8
            elif time_estimate == "days":
                estimated_savings_hours += 40
            else:
                estimated_savings_hours += 160
        
        report = {
            "summary": {
                "total_requirements": total_requirements,
                "buy_recommendations": buy_count,
                "build_recommendations": build_count,
                "consider_recommendations": consider_count,
                "estimated_savings_hours": estimated_savings_hours,
                "buy_percentage": (buy_count / total_requirements) * 100 if total_requirements > 0 else 0
            },
            "buy_recommendations": buy_recommendations,
            "build_recommendations": build_recommendations,
            "consider_recommendations": consider_recommendations,
            "tech_stack": tech_stack,
            "generated_at": datetime.utcnow().isoformat()
        }
        
        return report
        
    except Exception as e:
        logger.error(f"Error generating library selection report: {e}")
        raise


@activity.defn
async def create_library_dependency_plan(
    buy_recommendations: List[Dict[str, Any]],
    tech_stack: Dict[str, str]
) -> Dict[str, Any]:
    """Activity to create a dependency management plan for selected libraries"""
    try:
        dependency_plan = {
            "libraries": [],
            "installation_steps": [],
            "configuration_steps": [],
            "integration_steps": [],
            "testing_steps": [],
            "risk_mitigation": []
        }
        
        for item in buy_recommendations:
            package = item["package"]
            requirement = item["requirement"]
            
            # Add library to plan
            dependency_plan["libraries"].append({
                "name": package.get("name", ""),
                "version": package.get("version", "latest"),
                "source": package.get("source", ""),
                "requirement": requirement,
                "integration_complexity": item["result"].get("integration_complexity", "medium"),
                "estimated_time": item["result"].get("estimated_integration_time", "days")
            })
            
            # Add installation step
            if package.get("source") == "npm":
                dependency_plan["installation_steps"].append(
                    f"npm install {package.get('name')}"
                )
            elif package.get("source") == "pypi":
                dependency_plan["installation_steps"].append(
                    f"pip install {package.get('name')}"
                )
            
            # Add configuration step
            dependency_plan["configuration_steps"].append(
                f"Configure {package.get('name')} for {requirement}"
            )
            
            # Add integration step
            dependency_plan["integration_steps"].append(
                f"Integrate {package.get('name')} into {requirement} functionality"
            )
            
            # Add testing step
            dependency_plan["testing_steps"].append(
                f"Test {package.get('name')} integration for {requirement}"
            )
            
            # Add risk mitigation
            risks = item.get("risks", [])
            if risks:
                dependency_plan["risk_mitigation"].extend([
                    f"Mitigate risk for {package.get('name')}: {risk}"
                    for risk in risks
                ])
        
        return dependency_plan
        
    except Exception as e:
        logger.error(f"Error creating library dependency plan: {e}")
        raise


@workflow.defn
class LibraryEvaluationIntegrationWorkflow(AgentWorkflow):
    """Workflow for integrating library evaluation into the main orchestration"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_configs: Dict[str, Any],
        project_description: str,
        tech_stack: Dict[str, str],
        evaluation_criteria: Optional[Dict[str, Any]] = None
    ) -> Task:
        """Main library evaluation integration workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Update task status
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = datetime.utcnow()
            
            # Create agents
            agents = await workflow.execute_activity(
                create_library_evaluation_integration_agents,
                agent_configs,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = "library_evaluation_integration"
            logger.info("Created library evaluation integration agents")
            
            # Step 1: Analyze project requirements
            requirements = await workflow.execute_activity(
                analyze_project_requirements,
                agents["planner"],
                project_description,
                tech_stack,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            if not requirements:
                logger.info("No library evaluation requirements identified")
                task.result = {
                    "message": "No library evaluation requirements identified",
                    "requirements": [],
                    "evaluation_results": [],
                    "report": {"summary": {"total_requirements": 0}}
                }
                task.status = TaskStatus.COMPLETED
                task.completed_at = datetime.utcnow()
                return task
            
            # Step 2: Evaluate library candidates
            evaluation_results = await workflow.execute_activity(
                evaluate_library_candidates,
                agents["library_evaluation"],
                requirements,
                tech_stack,
                evaluation_criteria,
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=RetryPolicy(maximum_attempts=3)
            )
            
            # Step 3: Generate selection report
            selection_report = await workflow.execute_activity(
                generate_library_selection_report,
                evaluation_results,
                requirements,
                tech_stack,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Step 4: Create dependency plan for buy recommendations
            buy_recommendations = selection_report.get("buy_recommendations", [])
            dependency_plan = None
            if buy_recommendations:
                dependency_plan = await workflow.execute_activity(
                    create_library_dependency_plan,
                    buy_recommendations,
                    tech_stack,
                    start_to_close_timeout=timedelta(minutes=10),
                    retry_policy=RetryPolicy(maximum_attempts=2)
                )
            
            # Update task with results
            task.result = {
                "requirements": requirements,
                "evaluation_results": evaluation_results,
                "selection_report": selection_report,
                "dependency_plan": dependency_plan,
                "tech_stack": tech_stack
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            logger.info(f"Library evaluation integration completed for {len(requirements)} requirements")
            return task
            
        except Exception as e:
            logger.exception(f"Error in library evaluation integration workflow: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise


async def _parse_requirements_from_plan(plan_result: str) -> List[str]:
    """Parse requirements from planner result"""
    requirements = []
    
    # Simple parsing - look for numbered or bulleted items
    lines = plan_result.split('\n')
    for line in lines:
        line = line.strip()
        if line and (line.startswith('-') or line.startswith('*') or 
                    line[0].isdigit() or 'requirement' in line.lower()):
            # Clean up the line
            requirement = line.lstrip('-*0123456789. ').strip()
            if requirement and len(requirement) > 10:  # Minimum length
                requirements.append(requirement)
    
    return requirements[:10]  # Limit to 10 requirements


class LibraryEvaluationIntegrationFactory:
    """Factory for creating library evaluation integration workflows"""
    
    @staticmethod
    def create_workflow(workflow_type: str):
        """Create a workflow based on type"""
        if workflow_type == "integration":
            return LibraryEvaluationIntegrationWorkflow
        else:
            raise ValueError(f"Unknown workflow type: {workflow_type}") 