"""
Requirements elicitation and formalization agent for the Orchestrator AI system.
"""
from typing import Optional, Dict, Any
from pydantic import BaseModel
from loguru import logger

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from .base import BaseDevAgent

class RequirementSpec(BaseModel):
    """Structured format for requirements specification"""
    title: str
    description: str
    user_stories: list[str]
    acceptance_criteria: list[str]
    non_functional_requirements: list[str]
    constraints: list[str]
    assumptions: list[str]
    dependencies: list[str]

class RequirementsAgent(BaseDevAgent):
    """Agent specialized in requirements elicitation and formalization.
    
    This agent is responsible for engaging in structured dialogue with stakeholders
    to gather, clarify, and formalize project requirements into a comprehensive
    specification document.
    """
    
    def __init__(
        self,
        name: str = "requirements_agent",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "requirements_elicitation",
            "user_story_creation",
            "acceptance_criteria_definition",
            "requirements_analysis",
            "stakeholder_communication",
            "documentation_generation",
            "requirements_validation",
            "scope_definition"
        ]
        
        instruction = """You are a specialized requirements elicitation agent.
        Your primary focus is on gathering, analyzing, and formalizing project requirements
        through structured dialogue with stakeholders.
        
        Key responsibilities:
        1. Engage in requirements gathering dialogue
        2. Create clear user stories
        3. Define acceptance criteria
        4. Identify non-functional requirements
        5. Document assumptions and constraints
        6. Validate requirements with stakeholders
        7. Generate formal specifications
        
        Always follow these guidelines:
        - Ask clarifying questions when requirements are ambiguous
        - Break down complex requirements into manageable pieces
        - Ensure requirements are SMART (Specific, Measurable, Achievable, Relevant, Time-bound)
        - Document all assumptions and constraints
        - Validate understanding with stakeholders
        - Consider edge cases and error conditions
        - Maintain traceability between requirements
        """
        
        # Add zen server for requirements analysis
        kwargs["server_names"] = kwargs.get("server_names", []) + ["zen"]
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )
        
        self._current_spec: Optional[RequirementSpec] = None
    
    async def start_requirements_dialogue(self, initial_request: str) -> str:
        """Start a requirements gathering dialogue with the stakeholder."""
        dialogue_prompt = f"""Based on the initial request: "{initial_request}"
        
        Begin the requirements gathering process by asking clarifying questions about:
        1. Core functionality and features
        2. User roles and permissions
        3. Technical constraints
        4. Performance requirements
        5. Security requirements
        6. Integration needs
        7. Timeline and priorities
        
        Format your response as a clear, organized set of questions."""
        
        return await self.execute(
            dialogue_prompt,
            task_id="requirements_dialogue_start"
        )
    
    async def analyze_stakeholder_response(self, response: str) -> str:
        """Analyze a stakeholder's response and identify areas needing clarification."""
        analysis_prompt = f"""Analyze the following stakeholder response:
        
        {response}
        
        1. Identify any ambiguous or incomplete information
        2. Note any potential contradictions
        3. Highlight missing critical details
        4. List assumptions that need validation
        
        Based on this analysis, formulate follow-up questions or requests for clarification."""
        
        return await self.execute(
            analysis_prompt,
            task_id="response_analysis"
        )
    
    async def formalize_requirements(self, dialogue_history: list[str]) -> RequirementSpec:
        """Convert the requirements dialogue into a formal specification."""
        # Use Zen's analyze tool to process the dialogue
        spec_prompt = f"""Based on the following requirements dialogue:
        
        {'\n'.join(dialogue_history)}
        
        Generate a formal requirements specification that includes:
        1. Clear user stories
        2. Specific acceptance criteria
        3. Non-functional requirements
        4. Technical constraints
        5. Project assumptions
        6. External dependencies
        
        Format the output as a structured specification that can be validated."""
        
        spec_text = await self.execute(
            spec_prompt,
            task_id="requirements_formalization"
        )
        
        # Parse the specification into structured format
        try:
            # Use Zen's docgen to help structure the output
            structured_spec = await self._parse_spec_text(spec_text)
            self._current_spec = structured_spec
            return structured_spec
        except Exception as e:
            logger.error(f"Error parsing requirements specification: {e}")
            raise
    
    async def validate_requirements(self, spec: RequirementSpec) -> Dict[str, Any]:
        """Validate the requirements specification for completeness and consistency."""
        validation_prompt = f"""Validate the following requirements specification:
        
        {spec.dict()}
        
        Check for:
        1. Completeness - Are all necessary aspects covered?
        2. Consistency - Are there any contradictions?
        3. Clarity - Is everything clearly defined?
        4. Feasibility - Are all requirements achievable?
        5. Testability - Can the requirements be verified?
        
        Provide a validation report with any issues found."""
        
        validation_result = await self.execute(
            validation_prompt,
            task_id="requirements_validation"
        )
        
        return {
            "is_valid": "no critical issues found" in validation_result.lower(),
            "validation_report": validation_result,
            "spec": spec
        }
    
    async def _parse_spec_text(self, spec_text: str) -> RequirementSpec:
        """Parse the generated specification text into a structured format."""
        parse_prompt = f"""Parse the following specification text into a structured format:
        
        {spec_text}
        
        Extract and categorize:
        - Title
        - Description
        - User Stories
        - Acceptance Criteria
        - Non-functional Requirements
        - Constraints
        - Assumptions
        - Dependencies
        
        Format the output as a valid JSON object matching the RequirementSpec schema."""
        
        structured_text = await self.execute(
            parse_prompt,
            task_id="spec_parsing"
        )
        
        # Convert to RequirementSpec model
        return RequirementSpec.parse_raw(structured_text)