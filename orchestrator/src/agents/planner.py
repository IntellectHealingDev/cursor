"""
Planning and plan review agents for the Orchestrator AI system.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from loguru import logger

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from .base import BaseDevAgent
from .requirements import RequirementSpec

class TaskNode(BaseModel):
    """Represents a node in the task dependency graph"""
    id: str
    title: str
    description: str
    dependencies: List[str]
    estimated_complexity: int  # 1-5 scale
    required_capabilities: List[str]
    success_criteria: List[str]
    
class ProjectPlan(BaseModel):
    """Structured format for project execution plan"""
    tasks: List[TaskNode]
    phases: List[str]
    critical_path: List[str]  # List of task IDs in critical path
    estimated_timeline: Dict[str, Any]  # Phase to timeline mapping
    risk_factors: List[str]
    assumptions: List[str]

class PlannerAgent(BaseDevAgent):
    """Agent specialized in project planning and task decomposition.
    
    This agent is responsible for breaking down high-level requirements into
    a structured, actionable project plan with clear task dependencies.
    """
    
    def __init__(
        self,
        name: str = "planner_agent",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "task_decomposition",
            "dependency_analysis",
            "complexity_estimation",
            "resource_planning",
            "risk_assessment",
            "timeline_estimation",
            "critical_path_analysis"
        ]
        
        instruction = """You are a specialized project planning agent.
        Your primary focus is on breaking down project requirements into well-defined,
        manageable tasks with clear dependencies and success criteria.
        
        Key responsibilities:
        1. Analyze requirements specifications
        2. Break down work into atomic tasks
        3. Identify task dependencies
        4. Estimate task complexity
        5. Define success criteria
        6. Identify critical paths
        7. Assess potential risks
        
        Always follow these guidelines:
        - Break tasks down to appropriate granularity
        - Ensure clear dependencies
        - Define measurable success criteria
        - Consider resource constraints
        - Identify potential bottlenecks
        - Account for testing and validation
        - Document assumptions and risks
        """
        
        # Add zen server for planning tools
        kwargs["server_names"] = kwargs.get("server_names", []) + ["zen"]
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )
    
    async def create_initial_plan(self, requirements: RequirementSpec) -> ProjectPlan:
        """Generate an initial project plan from requirements specification."""
        # Use Zen's planner tool to generate initial task breakdown
        planning_prompt = f"""Based on the following requirements specification:
        
        {requirements.dict()}
        
        Create a detailed project plan that:
        1. Breaks down the work into atomic tasks
        2. Identifies dependencies between tasks
        3. Estimates task complexity
        4. Defines success criteria for each task
        5. Organizes tasks into phases
        6. Identifies the critical path
        7. Estimates timelines
        8. Highlights potential risks
        
        Format the output as a structured plan that can be reviewed."""
        
        plan_text = await self.execute(
            planning_prompt,
            task_id="initial_planning"
        )
        
        # Parse the plan into structured format
        try:
            structured_plan = await self._parse_plan_text(plan_text)
            return structured_plan
        except Exception as e:
            logger.error(f"Error parsing project plan: {e}")
            raise
    
    async def refine_plan(self, original_plan: ProjectPlan, feedback: str) -> ProjectPlan:
        """Refine the project plan based on feedback."""
        refinement_prompt = f"""Refine the following project plan based on feedback:
        
        Original Plan:
        {original_plan.dict()}
        
        Feedback Received:
        {feedback}
        
        Provide an updated plan that addresses the feedback while maintaining:
        1. Task atomicity and clarity
        2. Proper dependencies
        3. Realistic estimations
        4. Clear success criteria
        5. Risk considerations
        
        Format the output as a structured plan."""
        
        refined_plan_text = await self.execute(
            refinement_prompt,
            task_id="plan_refinement"
        )
        
        return await self._parse_plan_text(refined_plan_text)
    
    async def _parse_plan_text(self, plan_text: str) -> ProjectPlan:
        """Parse the generated plan text into a structured format."""
        parse_prompt = f"""Parse the following project plan into a structured format:
        
        {plan_text}
        
        Extract and categorize:
        - Tasks (with IDs, titles, descriptions, dependencies, etc.)
        - Phases
        - Critical Path
        - Timeline Estimates
        - Risk Factors
        - Assumptions
        
        Format the output as a valid JSON object matching the ProjectPlan schema."""
        
        structured_text = await self.execute(
            parse_prompt,
            task_id="plan_parsing"
        )
        
        return ProjectPlan.parse_raw(structured_text)

class CriticAgent(BaseDevAgent):
    """Agent specialized in reviewing and critiquing project plans.
    
    This agent is responsible for analyzing project plans for potential issues,
    inconsistencies, or areas of improvement.
    """
    
    def __init__(
        self,
        name: str = "critic_agent",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "plan_analysis",
            "risk_identification",
            "dependency_validation",
            "estimation_review",
            "completeness_checking",
            "consistency_validation",
            "improvement_suggestion"
        ]
        
        instruction = """You are a specialized project plan critic agent.
        Your primary focus is on reviewing project plans to identify potential issues,
        inconsistencies, and areas for improvement.
        
        Key responsibilities:
        1. Review task decomposition
        2. Validate dependencies
        3. Assess complexity estimates
        4. Evaluate success criteria
        5. Identify potential risks
        6. Check for completeness
        7. Suggest improvements
        
        Always follow these guidelines:
        - Be thorough in analysis
        - Provide specific, actionable feedback
        - Consider both details and big picture
        - Focus on critical issues first
        - Validate against requirements
        - Consider resource constraints
        - Look for missing elements
        """
        
        # Add zen server for analysis tools
        kwargs["server_names"] = kwargs.get("server_names", []) + ["zen"]
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )
    
    async def review_plan(
        self,
        plan: ProjectPlan,
        requirements: RequirementSpec
    ) -> Dict[str, Any]:
        """Review a project plan against requirements and best practices."""
        # Use Zen's codereview tool to analyze the plan
        review_prompt = f"""Review the following project plan against the requirements:
        
        Requirements:
        {requirements.dict()}
        
        Project Plan:
        {plan.dict()}
        
        Analyze for:
        1. Completeness - Are all requirements addressed?
        2. Task Granularity - Are tasks appropriately sized?
        3. Dependencies - Are they complete and logical?
        4. Estimations - Are they realistic?
        5. Success Criteria - Are they measurable?
        6. Risks - Are all major risks identified?
        7. Resource Allocation - Is it feasible?
        
        Provide a detailed review with specific issues and suggestions."""
        
        review_text = await self.execute(
            review_prompt,
            task_id="plan_review"
        )
        
        return await self._parse_review_text(review_text)
    
    async def validate_changes(
        self,
        original_plan: ProjectPlan,
        updated_plan: ProjectPlan
    ) -> Dict[str, Any]:
        """Validate changes made to a project plan."""
        validation_prompt = f"""Compare the original and updated project plans:
        
        Original Plan:
        {original_plan.dict()}
        
        Updated Plan:
        {updated_plan.dict()}
        
        Analyze the changes for:
        1. Issue Resolution - Were identified issues addressed?
        2. Consistency - Are changes consistent?
        3. Side Effects - Do changes create new issues?
        4. Completeness - Is anything lost in the update?
        5. Overall Improvement - Is the plan better?
        
        Provide a validation report focusing on the effectiveness of changes."""
        
        validation_text = await self.execute(
            validation_prompt,
            task_id="change_validation"
        )
        
        return await self._parse_validation_text(validation_text)
    
    async def _parse_review_text(self, review_text: str) -> Dict[str, Any]:
        """Parse the review text into a structured format."""
        parse_prompt = f"""Parse the following review into a structured format:
        
        {review_text}
        
        Extract:
        - Critical Issues
        - Minor Issues
        - Suggestions
        - Overall Assessment
        
        Format as a JSON object with these categories."""
        
        structured_text = await self.execute(
            parse_prompt,
            task_id="review_parsing"
        )
        
        return eval(structured_text)  # Safe as we control the input
    
    async def _parse_validation_text(self, validation_text: str) -> Dict[str, Any]:
        """Parse the validation text into a structured format."""
        parse_prompt = f"""Parse the following validation report into a structured format:
        
        {validation_text}
        
        Extract:
        - Resolved Issues
        - Remaining Issues
        - New Issues
        - Overall Status
        
        Format as a JSON object with these categories."""
        
        structured_text = await self.execute(
            parse_prompt,
            task_id="validation_parsing"
        )
        
        return eval(structured_text)  # Safe as we control the input