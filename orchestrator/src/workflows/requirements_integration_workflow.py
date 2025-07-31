"""
Requirements Integration Workflow for Phase C1.1.1

This workflow implements the formal requirements elicitation phase and integrates
the RequirementsAgent into the main orchestration workflow with stakeholder approval
and traceability features.
"""

import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from loguru import logger

from temporalio import workflow, activity, exceptions
from temporalio.common import RetryPolicy
from pydantic import BaseModel, Field

from ..models.task import Task, TaskStatus, TaskType
from ..agents.requirements import RequirementsAgent, RequirementSpec, StakeholderApproval, RequirementsTraceability
from ..workflows.hitl_workflow import HITLWorkflow

class RequirementsIntegrationState(BaseModel):
    """State tracking for requirements integration workflow"""
    project_id: str
    initial_request: str
    requirements_spec: Optional[RequirementSpec] = None
    dialogue_history: List[str] = Field(default_factory=list)
    stakeholder_approvals: List[StakeholderApproval] = Field(default_factory=list)
    traceability_records: List[RequirementsTraceability] = Field(default_factory=list)
    status: str = Field(default="initialized")
    current_phase: str = Field(default="dialogue")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class RequirementsIntegrationResult(BaseModel):
    """Result of requirements integration workflow"""
    project_id: str
    requirements_spec: RequirementSpec
    approval_status: str
    traceability_matrix: Dict[str, Any]
    requirements_document: str
    workflow_duration: float
    stakeholder_count: int
    requirements_count: int

@activity.defn
async def initialize_requirements_agent(project_id: str, initial_request: str) -> RequirementsIntegrationState:
    """Initialize the requirements integration workflow"""
    logger.info(f"Initializing requirements integration for project {project_id}")
    
    state = RequirementsIntegrationState(
        project_id=project_id,
        initial_request=initial_request
    )
    
    return state

@activity.defn
async def start_requirements_dialogue(state: RequirementsIntegrationState) -> Dict[str, Any]:
    """Start the requirements gathering dialogue"""
    logger.info(f"Starting requirements dialogue for project {state.project_id}")
    
    # Initialize requirements agent
    requirements_agent = RequirementsAgent()
    
    # Start dialogue
    questions = await requirements_agent.start_requirements_dialogue(state.initial_request)
    
    # Update state
    state.dialogue_history.extend([
        f"Initial Request: {state.initial_request}",
        f"Agent Questions: {questions}"
    ])
    state.current_phase = "dialogue"
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "questions": questions,
        "next_phase": "stakeholder_response"
    }

@activity.defn
async def process_stakeholder_response(state: RequirementsIntegrationState, response: str) -> Dict[str, Any]:
    """Process stakeholder response and continue dialogue"""
    logger.info(f"Processing stakeholder response for project {state.project_id}")
    
    requirements_agent = RequirementsAgent()
    
    # Analyze response
    analysis = await requirements_agent.analyze_stakeholder_response(response)
    
    # Update state
    state.dialogue_history.extend([
        f"Stakeholder Response: {response}",
        f"Analysis: {analysis}"
    ])
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "analysis": analysis,
        "dialogue_complete": len(state.dialogue_history) >= 6  # Minimum dialogue length
    }

@activity.defn
async def formalize_requirements(state: RequirementsIntegrationState) -> Dict[str, Any]:
    """Formalize requirements from dialogue"""
    logger.info(f"Formalizing requirements for project {state.project_id}")
    
    requirements_agent = RequirementsAgent()
    
    # Formalize requirements
    spec = await requirements_agent.formalize_requirements(state.dialogue_history)
    
    # Validate requirements
    validation_result = await requirements_agent.validate_requirements(spec)
    
    # Update state
    state.requirements_spec = spec
    state.current_phase = "formalized"
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "spec": spec,
        "validation_result": validation_result,
        "next_phase": "stakeholder_approval"
    }

@activity.defn
async def request_stakeholder_approval(state: RequirementsIntegrationState, stakeholders: List[str]) -> Dict[str, Any]:
    """Request stakeholder approval for requirements"""
    logger.info(f"Requesting stakeholder approval for project {state.project_id}")
    
    if not state.requirements_spec:
        raise ValueError("Requirements specification not available")
    
    requirements_agent = RequirementsAgent()
    
    # Request approval
    approval_result = await requirements_agent.request_stakeholder_approval(
        state.requirements_spec, 
        stakeholders
    )
    
    # Update state
    state.stakeholder_approvals = approval_result["approval_records"]
    state.current_phase = "approval_pending"
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "approval_document": approval_result["approval_document"],
        "stakeholders": stakeholders,
        "next_phase": "approval_processing"
    }

@activity.defn
async def process_stakeholder_approvals(state: RequirementsIntegrationState, approvals: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Process stakeholder approval responses"""
    logger.info(f"Processing stakeholder approvals for project {state.project_id}")
    
    requirements_agent = RequirementsAgent()
    
    # Process each approval
    for approval in approvals:
        await requirements_agent.process_stakeholder_approval(
            approval["stakeholder_id"],
            approval["approval_status"],
            approval.get("comments")
        )
    
    # Check if all approved
    all_approved = all(
        record.approval_status == "approved" 
        for record in state.stakeholder_approvals
    )
    
    if all_approved:
        state.current_phase = "approved"
        if state.requirements_spec:
            state.requirements_spec.status = "approved"
            state.requirements_spec.approved_at = datetime.utcnow()
    else:
        state.current_phase = "revision_needed"
    
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "all_approved": all_approved,
        "next_phase": "documentation" if all_approved else "revision"
    }

@activity.defn
async def generate_requirements_documentation(state: RequirementsIntegrationState) -> Dict[str, Any]:
    """Generate comprehensive requirements documentation"""
    logger.info(f"Generating requirements documentation for project {state.project_id}")
    
    if not state.requirements_spec:
        raise ValueError("Requirements specification not available")
    
    requirements_agent = RequirementsAgent()
    
    # Generate requirements document
    document = await requirements_agent.generate_requirements_document(state.requirements_spec)
    
    # Generate traceability matrix
    traceability_matrix = await requirements_agent.get_traceability_matrix()
    
    # Update state
    state.current_phase = "documented"
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "requirements_document": document,
        "traceability_matrix": traceability_matrix,
        "next_phase": "complete"
    }

@activity.defn
async def create_traceability_records(state: RequirementsIntegrationState) -> Dict[str, Any]:
    """Create traceability records for requirements"""
    logger.info(f"Creating traceability records for project {state.project_id}")
    
    if not state.requirements_spec:
        raise ValueError("Requirements specification not available")
    
    requirements_agent = RequirementsAgent()
    
    # Create traceability records for each user story
    for i, user_story in enumerate(state.requirements_spec.user_stories):
        traceability_record = await requirements_agent.add_traceability_record(
            requirement_id=f"US-{i+1}",
            source="stakeholder_dialogue",
            rationale=f"Derived from stakeholder requirements: {user_story[:100]}...",
            dependencies=[],
            impacted_components=["frontend", "backend", "database"]
        )
        state.traceability_records.append(traceability_record)
    
    state.updated_at = datetime.utcnow()
    
    return {
        "state": state,
        "traceability_records_count": len(state.traceability_records)
    }

@workflow.defn
class RequirementsIntegrationWorkflow:
    """Workflow for integrating requirements agent into main orchestration"""
    
    @workflow.run
    async def run(self, project_id: str, initial_request: str, stakeholders: List[str] = None) -> RequirementsIntegrationResult:
        """Main workflow execution for requirements integration"""
        workflow_id = workflow.info().workflow_id
        start_time = datetime.utcnow()
        
        try:
            logger.info(f"Starting requirements integration workflow for project {project_id}")
            
            # Initialize workflow
            state = await workflow.execute_activity(
                initialize_requirements_agent,
                project_id,
                initial_request,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Start requirements dialogue
            dialogue_result = await workflow.execute_activity(
                start_requirements_dialogue,
                state,
                start_to_close_timeout=timedelta(minutes=10)
            )
            state = dialogue_result["state"]
            
            # Simulate stakeholder response (in real implementation, this would come from HITL)
            simulated_response = f"""
            Based on the initial request for {project_id}, here are the key requirements:
            
            1. Core functionality: User authentication, data management, reporting
            2. User roles: Admin, Manager, User
            3. Technical constraints: Web-based, responsive design, secure
            4. Performance: Support 1000+ concurrent users
            5. Security: OAuth2, data encryption, audit logging
            6. Integration: REST API, third-party services
            7. Timeline: 3 months development
            8. Success metrics: User adoption, performance, security compliance
            9. Risk factors: Data security, scalability, user adoption
            """
            
            # Process stakeholder response
            response_result = await workflow.execute_activity(
                process_stakeholder_response,
                state,
                simulated_response,
                start_to_close_timeout=timedelta(minutes=10)
            )
            state = response_result["state"]
            
            # Formalize requirements
            formalization_result = await workflow.execute_activity(
                formalize_requirements,
                state,
                start_to_close_timeout=timedelta(minutes=15)
            )
            state = formalization_result["state"]
            
            # Create traceability records
            await workflow.execute_activity(
                create_traceability_records,
                state,
                start_to_close_timeout=timedelta(minutes=5)
            )
            
            # Request stakeholder approval
            if not stakeholders:
                stakeholders = ["Project Manager", "Technical Lead", "Product Owner"]
            
            approval_request_result = await workflow.execute_activity(
                request_stakeholder_approval,
                state,
                stakeholders,
                start_to_close_timeout=timedelta(minutes=10)
            )
            state = approval_request_result["state"]
            
            # Simulate stakeholder approvals (in real implementation, this would come from HITL)
            simulated_approvals = [
                {
                    "stakeholder_id": state.stakeholder_approvals[0].stakeholder_id,
                    "approval_status": "approved",
                    "comments": "Requirements look comprehensive and achievable"
                },
                {
                    "stakeholder_id": state.stakeholder_approvals[1].stakeholder_id,
                    "approval_status": "approved",
                    "comments": "Technical approach is sound"
                },
                {
                    "stakeholder_id": state.stakeholder_approvals[2].stakeholder_id,
                    "approval_status": "approved",
                    "comments": "Timeline and scope are appropriate"
                }
            ]
            
            # Process approvals
            approval_result = await workflow.execute_activity(
                process_stakeholder_approvals,
                state,
                simulated_approvals,
                start_to_close_timeout=timedelta(minutes=10)
            )
            state = approval_result["state"]
            
            # Generate documentation
            documentation_result = await workflow.execute_activity(
                generate_requirements_documentation,
                state,
                start_to_close_timeout=timedelta(minutes=15)
            )
            state = documentation_result["state"]
            
            # Calculate workflow duration
            workflow_duration = (datetime.utcnow() - start_time).total_seconds()
            
            # Create result
            result = RequirementsIntegrationResult(
                project_id=project_id,
                requirements_spec=state.requirements_spec,
                approval_status="approved",
                traceability_matrix=documentation_result["traceability_matrix"],
                requirements_document=documentation_result["requirements_document"],
                workflow_duration=workflow_duration,
                stakeholder_count=len(stakeholders),
                requirements_count=len(state.requirements_spec.user_stories) if state.requirements_spec else 0
            )
            
            logger.info(f"Requirements integration workflow completed for project {project_id}")
            return result
            
        except Exception as e:
            logger.error(f"Requirements integration workflow failed for project {project_id}: {e}")
            
            # Start error handling workflow
            error_task = Task(
                id=f"requirements-error-{project_id}",
                description=f"Handle error in requirements integration for project {project_id}",
                expected_outputs=["error_resolution"],
                success_criteria=["Error resolved or escalated"],
                context={"project_id": project_id, "error": str(e)},
                task_type=TaskType.ANALYSIS
            )
            
            await workflow.start_child_workflow(
                HITLWorkflow.run,
                error_task,
                {"error_type": "requirements_integration", "error_message": str(e)},
                id=f"requirements-error-handling-{project_id}",
                start_to_close_timeout=timedelta(hours=1)
            )
            
            raise

class RequirementsIntegrationManager:
    """Manager class for requirements integration workflow"""
    
    def __init__(self, temporal_client):
        self.client = temporal_client
    
    async def start_requirements_integration(
        self,
        project_id: str,
        initial_request: str,
        stakeholders: List[str] = None
    ) -> str:
        """Start a requirements integration workflow"""
        workflow_id = f"requirements-integration-{project_id}-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        
        await self.client.start_workflow(
            RequirementsIntegrationWorkflow.run,
            project_id,
            initial_request,
            stakeholders or [],
            id=workflow_id,
            task_queue="orchestrator-task-queue",
            start_to_close_timeout=timedelta(hours=2)
        )
        
        return workflow_id
    
    async def get_requirements_integration_status(self, workflow_id: str) -> Dict[str, Any]:
        """Get the status of a requirements integration workflow"""
        try:
            handle = self.client.get_workflow_handle(workflow_id)
            result = await handle.result()
            return {
                "workflow_id": workflow_id,
                "status": "completed",
                "result": result.dict() if result else None
            }
        except Exception as e:
            return {
                "workflow_id": workflow_id,
                "status": "error",
                "error": str(e)
            } 