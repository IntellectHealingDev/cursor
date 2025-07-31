"""
Requirements elicitation and formalization agent for the Orchestrator AI system.
"""
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from loguru import logger
from datetime import datetime
import json
import uuid

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from .base import BaseDevAgent
from ..models.task import Task, TaskStatus

class RequirementSpec(BaseModel):
    """Structured format for requirements specification"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    user_stories: List[str] = Field(default_factory=list)
    acceptance_criteria: List[str] = Field(default_factory=list)
    non_functional_requirements: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    stakeholders: List[str] = Field(default_factory=list)
    priority: str = Field(default="medium")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    version: str = Field(default="1.0")
    status: str = Field(default="draft")
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    traceability_id: Optional[str] = None

class RequirementsTraceability(BaseModel):
    """Traceability information for requirements"""
    requirement_id: str
    source: str  # e.g., "stakeholder_interview", "document_analysis"
    rationale: str
    dependencies: List[str] = Field(default_factory=list)
    impacted_components: List[str] = Field(default_factory=list)
    test_cases: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class StakeholderApproval(BaseModel):
    """Stakeholder approval record"""
    stakeholder_id: str
    stakeholder_name: str
    approval_status: str  # "approved", "rejected", "pending"
    comments: Optional[str] = None
    approved_at: Optional[datetime] = None
    requirements_version: str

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
            "scope_definition",
            "stakeholder_approval_management",
            "requirements_traceability",
            "formal_specification_generation"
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
        8. Manage stakeholder approvals
        9. Maintain requirements traceability
        
        Always follow these guidelines:
        - Ask clarifying questions when requirements are ambiguous
        - Break down complex requirements into manageable pieces
        - Ensure requirements are SMART (Specific, Measurable, Achievable, Relevant, Time-bound)
        - Document all assumptions and constraints
        - Validate understanding with stakeholders
        - Consider edge cases and error conditions
        - Maintain traceability between requirements
        - Ensure stakeholder approval before proceeding
        - Generate comprehensive documentation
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
        self._traceability_records: List[RequirementsTraceability] = []
        self._stakeholder_approvals: List[StakeholderApproval] = []
        self._dialogue_history: List[str] = []
    
    async def start_requirements_dialogue(self, initial_request: str) -> str:
        """Start a requirements gathering dialogue with the stakeholder."""
        self._dialogue_history.append(f"Initial Request: {initial_request}")
        
        dialogue_prompt = f"""Based on the initial request: "{initial_request}"
        
        Begin the requirements gathering process by asking clarifying questions about:
        1. Core functionality and features
        2. User roles and permissions
        3. Technical constraints
        4. Performance requirements
        5. Security requirements
        6. Integration needs
        7. Timeline and priorities
        8. Success metrics
        9. Risk factors
        
        Format your response as a clear, organized set of questions.
        Be specific and probe for details that will help create comprehensive requirements."""
        
        questions = await self.execute(
            dialogue_prompt,
            task_id="requirements_dialogue_start"
        )
        
        self._dialogue_history.append(f"Agent Questions: {questions}")
        return questions
    
    async def analyze_stakeholder_response(self, response: str) -> str:
        """Analyze a stakeholder's response and identify areas needing clarification."""
        self._dialogue_history.append(f"Stakeholder Response: {response}")
        
        analysis_prompt = f"""Analyze the following stakeholder response:
        
        {response}
        
        1. Identify any ambiguous or incomplete information
        2. Note any potential contradictions
        3. Highlight missing critical details
        4. List assumptions that need validation
        5. Identify areas requiring deeper exploration
        6. Assess completeness of requirements coverage
        
        Based on this analysis, formulate follow-up questions or requests for clarification.
        Focus on areas that need more detail to create comprehensive requirements."""
        
        analysis = await self.execute(
            analysis_prompt,
            task_id="response_analysis"
        )
        
        self._dialogue_history.append(f"Analysis: {analysis}")
        return analysis
    
    async def formalize_requirements(self, dialogue_history: List[str]) -> RequirementSpec:
        """Convert the requirements dialogue into a formal specification."""
        # Use Zen's analyze tool to process the dialogue
        spec_prompt = f"""Based on the following requirements dialogue:
        
        {'\n'.join(dialogue_history)}
        
        Generate a formal requirements specification that includes:
        1. Clear user stories with acceptance criteria
        2. Specific functional requirements
        3. Non-functional requirements (performance, security, scalability)
        4. Technical constraints and assumptions
        5. External dependencies
        6. Success metrics and KPIs
        7. Risk factors and mitigation strategies
        
        Format the output as a structured specification that can be validated and approved by stakeholders.
        Ensure all requirements are specific, measurable, and testable."""
        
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
        6. Traceability - Can requirements be traced to business objectives?
        7. Prioritization - Are requirements properly prioritized?
        8. Risk assessment - Are risks identified and addressed?
        
        Provide a detailed validation report with:
        - Overall validation status
        - Specific issues found
        - Recommendations for improvement
        - Risk assessment
        - Confidence score (0-1)"""
        
        validation_result = await self.execute(
            validation_prompt,
            task_id="requirements_validation"
        )
        
        # Extract confidence score from validation result
        confidence_score = 0.8  # Default, could be extracted from LLM response
        
        return {
            "is_valid": "no critical issues found" in validation_result.lower(),
            "validation_report": validation_result,
            "confidence_score": confidence_score,
            "spec": spec
        }
    
    async def request_stakeholder_approval(self, spec: RequirementSpec, stakeholders: List[str]) -> Dict[str, Any]:
        """Request stakeholder approval for the requirements specification."""
        approval_prompt = f"""Generate a stakeholder approval request for the following requirements specification:
        
        {spec.dict()}
        
        Create a comprehensive approval document that includes:
        1. Executive summary of the requirements
        2. Key features and functionality
        3. Technical approach
        4. Timeline and milestones
        5. Resource requirements
        6. Risk assessment
        7. Success criteria
        8. Approval checklist
        
        Format this as a professional document suitable for stakeholder review."""
        
        approval_document = await self.execute(
            approval_prompt,
            task_id="stakeholder_approval_request"
        )
        
        # Create approval records for each stakeholder
        for stakeholder in stakeholders:
            approval_record = StakeholderApproval(
                stakeholder_id=str(uuid.uuid4()),
                stakeholder_name=stakeholder,
                approval_status="pending",
                requirements_version=spec.version
            )
            self._stakeholder_approvals.append(approval_record)
        
        return {
            "approval_document": approval_document,
            "stakeholders": stakeholders,
            "approval_records": self._stakeholder_approvals,
            "spec": spec
        }
    
    async def process_stakeholder_approval(self, stakeholder_id: str, approval_status: str, comments: Optional[str] = None) -> Dict[str, Any]:
        """Process stakeholder approval response."""
        # Find the approval record
        approval_record = None
        for record in self._stakeholder_approvals:
            if record.stakeholder_id == stakeholder_id:
                approval_record = record
                break
        
        if not approval_record:
            raise ValueError(f"Stakeholder approval record not found for ID: {stakeholder_id}")
        
        # Update approval record
        approval_record.approval_status = approval_status
        approval_record.comments = comments
        if approval_status == "approved":
            approval_record.approved_at = datetime.utcnow()
        
        # Check if all stakeholders have approved
        all_approved = all(record.approval_status == "approved" for record in self._stakeholder_approvals)
        
        if all_approved and self._current_spec:
            self._current_spec.status = "approved"
            self._current_spec.approved_by = "all_stakeholders"
            self._current_spec.approved_at = datetime.utcnow()
        
        return {
            "approval_record": approval_record,
            "all_approved": all_approved,
            "spec_status": self._current_spec.status if self._current_spec else "unknown"
        }
    
    async def generate_requirements_document(self, spec: RequirementSpec) -> str:
        """Generate a comprehensive requirements document."""
        doc_prompt = f"""Generate a comprehensive requirements document for the following specification:
        
        {spec.dict()}
        
        Create a professional document that includes:
        1. Executive Summary
        2. Project Overview
        3. Stakeholder Analysis
        4. Functional Requirements
        5. Non-Functional Requirements
        6. User Stories and Acceptance Criteria
        7. Technical Constraints
        8. Assumptions and Dependencies
        9. Risk Assessment
        10. Success Criteria
        11. Timeline and Milestones
        12. Approval Status
        
        Format this as a well-structured document suitable for project management and development teams."""
        
        document = await self.execute(
            doc_prompt,
            task_id="requirements_document_generation"
        )
        
        return document
    
    async def add_traceability_record(self, requirement_id: str, source: str, rationale: str, 
                                    dependencies: List[str] = None, impacted_components: List[str] = None) -> RequirementsTraceability:
        """Add a traceability record for a requirement."""
        traceability_record = RequirementsTraceability(
            requirement_id=requirement_id,
            source=source,
            rationale=rationale,
            dependencies=dependencies or [],
            impacted_components=impacted_components or []
        )
        
        self._traceability_records.append(traceability_record)
        return traceability_record
    
    async def get_traceability_matrix(self) -> Dict[str, Any]:
        """Generate a traceability matrix for all requirements."""
        if not self._current_spec:
            return {"error": "No requirements specification available"}
        
        matrix_prompt = f"""Generate a traceability matrix for the following requirements:
        
        Specification: {self._current_spec.dict()}
        Traceability Records: {[record.dict() for record in self._traceability_records]}
        
        Create a matrix that shows:
        1. Requirement ID
        2. Requirement Description
        3. Source
        4. Dependencies
        5. Impacted Components
        6. Test Cases
        7. Status
        
        Format this as a structured traceability matrix."""
        
        matrix = await self.execute(
            matrix_prompt,
            task_id="traceability_matrix_generation"
        )
        
        return {
            "traceability_matrix": matrix,
            "requirements_count": len(self._current_spec.user_stories) if self._current_spec else 0,
            "traceability_records_count": len(self._traceability_records)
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
        - Stakeholders
        - Priority
        
        Format the output as a valid JSON object matching the RequirementSpec schema.
        Ensure all fields are properly populated and structured."""
        
        structured_text = await self.execute(
            parse_prompt,
            task_id="spec_parsing"
        )
        
        # Convert to RequirementSpec model
        return RequirementSpec.parse_raw(structured_text)
    
    def get_requirements_summary(self) -> Dict[str, Any]:
        """Get a summary of the current requirements state."""
        if not self._current_spec:
            return {"status": "no_specification"}
        
        return {
            "specification_id": self._current_spec.id,
            "title": self._current_spec.title,
            "status": self._current_spec.status,
            "version": self._current_spec.version,
            "user_stories_count": len(self._current_spec.user_stories),
            "acceptance_criteria_count": len(self._current_spec.acceptance_criteria),
            "stakeholders_count": len(self._current_spec.stakeholders),
            "approval_status": "approved" if self._current_spec.status == "approved" else "pending",
            "traceability_records_count": len(self._traceability_records),
            "created_at": self._current_spec.created_at,
            "updated_at": self._current_spec.updated_at
        }