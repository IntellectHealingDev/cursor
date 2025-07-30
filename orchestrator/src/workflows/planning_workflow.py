"""
Planning workflow orchestration for the Orchestrator AI system.
"""
from typing import Dict, Any, Optional
from loguru import logger

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from ..agents.base import DevOrchestrator
from ..agents.requirements import RequirementsAgent, RequirementSpec
from ..agents.planner import PlannerAgent, CriticAgent, ProjectPlan

class PlanningWorkflow(DevOrchestrator):
    """Orchestrates the requirements gathering and planning process.
    
    This workflow manages the interaction between the Requirements, Planner,
    and Critic agents to produce a validated project plan.
    """
    
    def __init__(
        self,
        name: str = "planning_orchestrator",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        max_refinement_iterations: int = 3,
        **kwargs
    ):
        # Create specialized agents
        self.requirements_agent = RequirementsAgent(llm_factory=llm_factory)
        self.planner_agent = PlannerAgent(llm_factory=llm_factory)
        self.critic_agent = CriticAgent(llm_factory=llm_factory)
        
        child_agents = [
            self.requirements_agent,
            self.planner_agent,
            self.critic_agent
        ]
        
        instruction = """You are the planning workflow orchestrator.
        Your role is to coordinate the requirements gathering and planning process
        by managing the interaction between specialized agents.
        
        Process Flow:
        1. Requirements Agent gathers and formalizes requirements
        2. Planner Agent creates initial project plan
        3. Critic Agent reviews the plan
        4. Refinement loop until plan is satisfactory
        
        Ensure:
        - Clear communication between agents
        - Proper handling of feedback
        - Timely escalation of issues
        - Quality gates are met
        """
        
        super().__init__(
            name=name,
            child_agents=child_agents,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )
        
        self.max_refinement_iterations = max_refinement_iterations
        self._current_spec: Optional[RequirementSpec] = None
        self._current_plan: Optional[ProjectPlan] = None
    
    async def gather_requirements(self, initial_request: str) -> RequirementSpec:
        """Execute the requirements gathering phase."""
        logger.info("Starting requirements gathering phase")
        
        # Start requirements dialogue
        questions = await self.requirements_agent.start_requirements_dialogue(
            initial_request
        )
        
        # Note: In a real implementation, this would involve actual
        # back-and-forth with stakeholders via HITL. For now, we'll
        # simulate with the initial request.
        dialogue_history = [
            initial_request,
            questions,
            "Stakeholder response would go here"
        ]
        
        # Analyze and formalize requirements
        spec = await self.requirements_agent.formalize_requirements(
            dialogue_history
        )
        
        # Validate requirements
        validation_result = await self.requirements_agent.validate_requirements(
            spec
        )
        
        if not validation_result["is_valid"]:
            logger.warning(
                f"Requirements validation found issues:\n{validation_result['validation_report']}"
            )
            # In real implementation, would trigger HITL for resolution
        
        self._current_spec = spec
        return spec
    
    async def create_project_plan(self) -> ProjectPlan:
        """Execute the project planning phase."""
        if not self._current_spec:
            raise ValueError("Requirements specification not available")
            
        logger.info("Starting project planning phase")
        
        # Generate initial plan
        plan = await self.planner_agent.create_initial_plan(
            self._current_spec
        )
        
        # Enter refinement loop
        iteration = 0
        while iteration < self.max_refinement_iterations:
            # Have critic review the plan
            review_result = await self.critic_agent.review_plan(
                plan,
                self._current_spec
            )
            
            # Check if plan is satisfactory
            if not review_result.get("critical_issues"):
                logger.info("Plan meets quality standards")
                break
                
            logger.info(f"Refining plan (iteration {iteration + 1})")
            
            # Refine plan based on feedback
            plan = await self.planner_agent.refine_plan(
                plan,
                str(review_result)
            )
            
            # Validate changes
            validation_result = await self.critic_agent.validate_changes(
                self._current_plan if self._current_plan else plan,
                plan
            )
            
            if not validation_result.get("overall_status") == "improved":
                logger.warning("Plan refinement did not yield improvements")
                break
                
            self._current_plan = plan
            iteration += 1
            
        if iteration >= self.max_refinement_iterations:
            logger.warning(
                "Reached maximum refinement iterations without full resolution"
            )
            # In real implementation, would trigger HITL for final review
            
        return plan
    
    async def execute_planning_workflow(
        self,
        initial_request: str
    ) -> Dict[str, Any]:
        """Execute the complete planning workflow."""
        try:
            # Phase 1: Requirements Gathering
            spec = await self.gather_requirements(initial_request)
            
            # Phase 2: Project Planning
            plan = await self.create_project_plan()
            
            return {
                "status": "success",
                "requirements_spec": spec,
                "project_plan": plan
            }
            
        except Exception as e:
            logger.exception("Error in planning workflow")
            return {
                "status": "error",
                "error": str(e),
                "requirements_spec": self._current_spec,
                "project_plan": self._current_plan
            }