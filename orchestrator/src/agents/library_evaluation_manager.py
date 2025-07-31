"""
Library Evaluation Manager for the Orchestrator AI system.

This agent manages the library evaluation process within the main orchestration workflow,
providing a high-level interface for "Buy vs. Build" decision making.
"""

from typing import Dict, List, Optional, Any, Tuple
from pydantic import BaseModel, Field
from loguru import logger
import asyncio

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from .base import BaseDevAgent
from .library_evaluation import (
    LibraryEvaluationAgent, EvaluationCriteria, EvaluationResult,
    PackageInfo
)
from .planner import PlannerAgent
from .code_reviewer import CodeReviewerAgent


class LibraryEvaluationRequest(BaseModel):
    """Request for library evaluation"""
    project_description: str
    tech_stack: Dict[str, str]
    requirements: Optional[List[str]] = None
    evaluation_criteria: Optional[Dict[str, Any]] = None
    priority_requirements: Optional[List[str]] = None
    budget_constraints: Optional[Dict[str, Any]] = None


class LibraryEvaluationResponse(BaseModel):
    """Response from library evaluation"""
    requirements_evaluated: List[str]
    buy_recommendations: List[Dict[str, Any]]
    build_recommendations: List[Dict[str, Any]]
    consider_recommendations: List[Dict[str, Any]]
    dependency_plan: Optional[Dict[str, Any]] = None
    summary: Dict[str, Any]
    next_steps: List[str]
    risks: List[str]


class LibraryEvaluationManager(BaseDevAgent):
    """Manager agent for library evaluation within the orchestration system.
    
    This agent coordinates the library evaluation process, including requirement
    analysis, package evaluation, and decision making for the "Buy vs. Build" strategy.
    """
    
    def __init__(
        self,
        name: str = "library_evaluation_manager",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "requirement_analysis",
            "library_evaluation_coordination",
            "buy_vs_build_decision_making",
            "dependency_planning",
            "risk_assessment",
            "integration_planning",
            "cost_analysis",
            "stakeholder_communication"
        ]
        
        instruction = """You are a library evaluation manager agent.
        Your primary responsibility is to coordinate the library evaluation process
        within the main orchestration workflow.
        
        Key responsibilities:
        1. Analyze project requirements to identify library evaluation opportunities
        2. Coordinate library evaluation agents for package research and analysis
        3. Make informed "Buy vs. Build" decisions based on evaluation results
        4. Create dependency management plans for selected libraries
        5. Assess risks and provide mitigation strategies
        6. Generate comprehensive reports for stakeholders
        7. Plan integration steps for selected libraries
        8. Monitor and track library evaluation progress
        
        Always follow these guidelines:
        - Prioritize security and maintenance over popularity
        - Consider licensing implications for commercial use
        - Evaluate documentation quality and API stability
        - Assess long-term maintenance and support requirements
        - Consider community health and developer activity
        - Provide clear reasoning for all decisions
        - Consider alternatives and fallback options
        - Balance cost savings with quality and reliability
        """
        
        # Add required servers for library evaluation management
        server_names = ["zen", "dockashell", "github", "package-docs", "duckduckgo"]
        kwargs["server_names"] = kwargs.get("server_names", []) + server_names
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )
        
        self.evaluation_criteria = EvaluationCriteria()
        self._evaluation_cache: Dict[str, EvaluationResult] = {}
    
    async def evaluate_project_libraries(
        self,
        request: LibraryEvaluationRequest
    ) -> LibraryEvaluationResponse:
        """Evaluate libraries for an entire project.
        
        Args:
            request: Library evaluation request with project details
            
        Returns:
            LibraryEvaluationResponse with comprehensive evaluation results
        """
        try:
            logger.info(f"Starting library evaluation for project: {request.project_description[:50]}...")
            
            # Step 1: Analyze requirements if not provided
            requirements = request.requirements
            if not requirements:
                requirements = await self._analyze_project_requirements(
                    request.project_description, request.tech_stack
                )
            
            if not requirements:
                logger.warning("No library evaluation requirements identified")
                return LibraryEvaluationResponse(
                    requirements_evaluated=[],
                    buy_recommendations=[],
                    build_recommendations=[],
                    consider_recommendations=[],
                    summary={
                        "total_requirements": 0,
                        "buy_count": 0,
                        "build_count": 0,
                        "consider_count": 0,
                        "estimated_savings_hours": 0
                    },
                    next_steps=["No library evaluation required"],
                    risks=[]
                )
            
            # Step 2: Evaluate each requirement
            evaluation_results = []
            for requirement in requirements:
                result = await self._evaluate_requirement(
                    requirement, request.tech_stack, request.evaluation_criteria
                )
                evaluation_results.append(result)
            
            # Step 3: Categorize results
            buy_recommendations = []
            build_recommendations = []
            consider_recommendations = []
            
            for i, result in enumerate(evaluation_results):
                requirement = requirements[i]
                recommendation = result.recommendation
                
                item = {
                    "requirement": requirement,
                    "result": result.dict(),
                    "package": result.package.dict() if result.package else None,
                    "reasoning": result.reasoning,
                    "risks": result.risks
                }
                
                if recommendation == "buy":
                    buy_recommendations.append(item)
                elif recommendation == "consider":
                    consider_recommendations.append(item)
                else:
                    build_recommendations.append(item)
            
            # Step 4: Create dependency plan
            dependency_plan = None
            if buy_recommendations:
                dependency_plan = await self._create_dependency_plan(
                    buy_recommendations, request.tech_stack
                )
            
            # Step 5: Generate summary and next steps
            summary = await self._generate_summary(
                requirements, buy_recommendations, build_recommendations, consider_recommendations
            )
            
            next_steps = await self._generate_next_steps(
                buy_recommendations, build_recommendations, consider_recommendations
            )
            
            risks = await self._assess_risks(
                buy_recommendations, consider_recommendations
            )
            
            logger.info(f"Library evaluation completed: {len(buy_recommendations)} buy, {len(build_recommendations)} build")
            
            return LibraryEvaluationResponse(
                requirements_evaluated=requirements,
                buy_recommendations=buy_recommendations,
                build_recommendations=build_recommendations,
                consider_recommendations=consider_recommendations,
                dependency_plan=dependency_plan,
                summary=summary,
                next_steps=next_steps,
                risks=risks
            )
            
        except Exception as e:
            logger.exception(f"Error in library evaluation: {e}")
            raise
    
    async def _analyze_project_requirements(
        self,
        project_description: str,
        tech_stack: Dict[str, str]
    ) -> List[str]:
        """Analyze project to identify library evaluation requirements."""
        analysis_prompt = f"""
        Analyze the following project description and identify requirements that might benefit from library evaluation:
        
        Project: {project_description}
        Tech Stack: {tech_stack}
        
        For each requirement, determine if it's a good candidate for the "Buy vs. Build" strategy.
        Focus on requirements that are:
        1. Common functionality (authentication, database ORM, UI components, etc.)
        2. Complex enough to warrant evaluation
        3. Not core business logic
        4. Standard features that are commonly implemented with libraries
        
        Return a list of requirement descriptions that should be evaluated.
        Format as a simple list, one requirement per line.
        """
        
        try:
            result = await self.execute(analysis_prompt, task_id="requirement_analysis")
            
            # Parse requirements from result
            requirements = []
            lines = result.split('\n')
            for line in lines:
                line = line.strip()
                if line and len(line) > 10 and not line.startswith('#'):
                    requirements.append(line)
            
            return requirements[:10]  # Limit to 10 requirements
            
        except Exception as e:
            logger.error(f"Error analyzing project requirements: {e}")
            return []
    
    async def _evaluate_requirement(
        self,
        requirement: str,
        tech_stack: Dict[str, str],
        evaluation_criteria: Optional[Dict[str, Any]] = None
    ) -> EvaluationResult:
        """Evaluate a single requirement for library options."""
        # Check cache first
        cache_key = f"{requirement}_{hash(str(tech_stack))}"
        if cache_key in self._evaluation_cache:
            logger.info(f"Using cached evaluation for {requirement}")
            return self._evaluation_cache[cache_key]
        
        try:
            # Create library evaluation agent
            library_agent = LibraryEvaluationAgent(
                name=f"eval_{requirement[:20]}",
                server_names=["zen", "dockashell", "github", "package-docs", "duckduckgo"]
            )
            
            # Evaluate requirement
            eval_criteria = None
            if evaluation_criteria:
                eval_criteria = EvaluationCriteria(**evaluation_criteria)
            
            result = await library_agent.evaluate_requirement(
                requirement, tech_stack, eval_criteria
            )
            
            # Cache result
            self._evaluation_cache[cache_key] = result
            
            return result
            
        except Exception as e:
            logger.error(f"Error evaluating requirement {requirement}: {e}")
            # Return a conservative evaluation
            return EvaluationResult(
                package=PackageInfo(
                    name="custom_implementation",
                    version="1.0.0",
                    source="custom",
                    url="",
                    description="Custom implementation",
                    license="proprietary"
                ),
                overall_score=0.3,
                recommendation="build",
                confidence=0.5,
                reasoning=f"Evaluation failed: {str(e)}",
                integration_complexity="unknown",
                estimated_integration_time="unknown",
                risks=["Evaluation error", "Unknown compatibility"]
            )
    
    async def _create_dependency_plan(
        self,
        buy_recommendations: List[Dict[str, Any]],
        tech_stack: Dict[str, str]
    ) -> Dict[str, Any]:
        """Create a dependency management plan for selected libraries."""
        dependency_plan = {
            "libraries": [],
            "installation_steps": [],
            "configuration_steps": [],
            "integration_steps": [],
            "testing_steps": [],
            "risk_mitigation": []
        }
        
        for item in buy_recommendations:
            package = item.get("package", {})
            requirement = item["requirement"]
            
            if not package:
                continue
            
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
    
    async def _generate_summary(
        self,
        requirements: List[str],
        buy_recommendations: List[Dict[str, Any]],
        build_recommendations: List[Dict[str, Any]],
        consider_recommendations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate a summary of evaluation results."""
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
        
        return {
            "total_requirements": total_requirements,
            "buy_count": buy_count,
            "build_count": build_count,
            "consider_count": consider_count,
            "estimated_savings_hours": estimated_savings_hours,
            "buy_percentage": (buy_count / total_requirements) * 100 if total_requirements > 0 else 0
        }
    
    async def _generate_next_steps(
        self,
        buy_recommendations: List[Dict[str, Any]],
        build_recommendations: List[Dict[str, Any]],
        consider_recommendations: List[Dict[str, Any]]
    ) -> List[str]:
        """Generate next steps based on evaluation results."""
        next_steps = []
        
        if buy_recommendations:
            next_steps.append("Proceed with library integration for buy recommendations")
            next_steps.append("Create dependency management plan")
            next_steps.append("Schedule integration work")
        
        if consider_recommendations:
            next_steps.append("Review consider recommendations with stakeholders")
            next_steps.append("Perform additional evaluation for consider items")
        
        if build_recommendations:
            next_steps.append("Plan custom implementation for build recommendations")
            next_steps.append("Allocate development resources for custom code")
        
        if not next_steps:
            next_steps.append("No immediate action required")
        
        return next_steps
    
    async def _assess_risks(
        self,
        buy_recommendations: List[Dict[str, Any]],
        consider_recommendations: List[Dict[str, Any]]
    ) -> List[str]:
        """Assess risks from evaluation results."""
        risks = []
        
        # Check for high-risk buy recommendations
        for item in buy_recommendations:
            item_risks = item.get("risks", [])
            if item_risks:
                risks.extend(item_risks)
        
        # Check for consider recommendations (potential risks)
        if consider_recommendations:
            risks.append(f"{len(consider_recommendations)} items require additional review")
        
        # Check for dependency risks
        if len(buy_recommendations) > 5:
            risks.append("High number of external dependencies may increase maintenance burden")
        
        return risks
    
    async def get_evaluation_status(
        self,
        project_id: str
    ) -> Dict[str, Any]:
        """Get the status of library evaluation for a project."""
        return {
            "project_id": project_id,
            "cache_size": len(self._evaluation_cache),
            "last_evaluation": None,  # Would track in a real implementation
            "status": "ready"
        } 