"""
Tests for Requirements Integration Workflow (Phase C1.1.1)

This test suite verifies the implementation of the requirements agent integration
into the main orchestration workflow with formal elicitation, validation, stakeholder
approval, and traceability features.
"""

import pytest
import asyncio
from datetime import datetime
from typing import Dict, Any

from src.agents.requirements import (
    RequirementsAgent, 
    RequirementSpec, 
    StakeholderApproval, 
    RequirementsTraceability
)
from src.workflows.requirements_integration_workflow import (
    RequirementsIntegrationWorkflow,
    RequirementsIntegrationState,
    RequirementsIntegrationResult
)
from src.models.task import Task, TaskStatus, TaskType


class TestRequirementsAgent:
    """Test the enhanced RequirementsAgent with new features"""
    
    @pytest.fixture
    def requirements_agent(self):
        """Create a requirements agent for testing"""
        return RequirementsAgent()
    
    @pytest.fixture
    def sample_initial_request(self):
        """Sample initial request for testing"""
        return "Build a customer management system for a small business"
    
    @pytest.mark.asyncio
    async def test_start_requirements_dialogue(self, requirements_agent, sample_initial_request):
        """Test starting requirements dialogue"""
        questions = await requirements_agent.start_requirements_dialogue(sample_initial_request)
        
        assert questions is not None
        assert len(questions) > 0
        assert "functionality" in questions.lower() or "features" in questions.lower()
        assert len(requirements_agent._dialogue_history) >= 2
    
    @pytest.mark.asyncio
    async def test_analyze_stakeholder_response(self, requirements_agent, sample_initial_request):
        """Test analyzing stakeholder response"""
        # First start dialogue
        await requirements_agent.start_requirements_dialogue(sample_initial_request)
        
        # Simulate stakeholder response
        response = """
        We need a system that can:
        1. Store customer information (name, email, phone, address)
        2. Track customer interactions and history
        3. Generate reports on customer data
        4. Send automated emails to customers
        5. Integrate with our existing accounting system
        """
        
        analysis = await requirements_agent.analyze_stakeholder_response(response)
        
        assert analysis is not None
        assert len(analysis) > 0
        assert len(requirements_agent._dialogue_history) >= 4
    
    @pytest.mark.asyncio
    async def test_formalize_requirements(self, requirements_agent, sample_initial_request):
        """Test formalizing requirements from dialogue"""
        # Build dialogue history
        await requirements_agent.start_requirements_dialogue(sample_initial_request)
        
        response = """
        We need a system that can:
        1. Store customer information (name, email, phone, address)
        2. Track customer interactions and history
        3. Generate reports on customer data
        4. Send automated emails to customers
        5. Integrate with our existing accounting system
        """
        
        await requirements_agent.analyze_stakeholder_response(response)
        
        # Formalize requirements
        spec = await requirements_agent.formalize_requirements(requirements_agent._dialogue_history)
        
        assert spec is not None
        assert isinstance(spec, RequirementSpec)
        assert spec.title is not None
        assert len(spec.user_stories) > 0
        assert len(spec.acceptance_criteria) > 0
        assert spec.status == "draft"
    
    @pytest.mark.asyncio
    async def test_validate_requirements(self, requirements_agent):
        """Test requirements validation"""
        # Create a sample specification
        spec = RequirementSpec(
            title="Customer Management System",
            description="A system for managing customer information and interactions",
            user_stories=[
                "As a user, I want to store customer information so that I can maintain customer records",
                "As a user, I want to track customer interactions so that I can maintain customer history"
            ],
            acceptance_criteria=[
                "System can store customer name, email, phone, and address",
                "System can record customer interactions with timestamps"
            ],
            non_functional_requirements=[
                "System must support 100 concurrent users",
                "System must have 99.9% uptime"
            ]
        )
        
        validation_result = await requirements_agent.validate_requirements(spec)
        
        assert validation_result is not None
        assert "is_valid" in validation_result
        assert "validation_report" in validation_result
        assert "confidence_score" in validation_result
    
    @pytest.mark.asyncio
    async def test_request_stakeholder_approval(self, requirements_agent):
        """Test requesting stakeholder approval"""
        spec = RequirementSpec(
            title="Customer Management System",
            description="A system for managing customer information and interactions",
            user_stories=["As a user, I want to store customer information"],
            acceptance_criteria=["System can store customer data"],
            stakeholders=["Project Manager", "Technical Lead"]
        )
        
        stakeholders = ["Project Manager", "Technical Lead", "Product Owner"]
        
        approval_result = await requirements_agent.request_stakeholder_approval(spec, stakeholders)
        
        assert approval_result is not None
        assert "approval_document" in approval_result
        assert "stakeholders" in approval_result
        assert "approval_records" in approval_result
        assert len(approval_result["approval_records"]) == 3
    
    @pytest.mark.asyncio
    async def test_process_stakeholder_approval(self, requirements_agent):
        """Test processing stakeholder approval"""
        spec = RequirementSpec(
            title="Customer Management System",
            description="A system for managing customer information and interactions",
            user_stories=["As a user, I want to store customer information"],
            acceptance_criteria=["System can store customer data"]
        )
        
        stakeholders = ["Project Manager", "Technical Lead"]
        await requirements_agent.request_stakeholder_approval(spec, stakeholders)
        
        # Process first approval
        approval_record = requirements_agent._stakeholder_approvals[0]
        result = await requirements_agent.process_stakeholder_approval(
            approval_record.stakeholder_id,
            "approved",
            "Requirements look good"
        )
        
        assert result is not None
        assert "approval_record" in result
        assert "all_approved" in result
        assert result["approval_record"].approval_status == "approved"
    
    @pytest.mark.asyncio
    async def test_generate_requirements_document(self, requirements_agent):
        """Test generating requirements document"""
        spec = RequirementSpec(
            title="Customer Management System",
            description="A system for managing customer information and interactions",
            user_stories=["As a user, I want to store customer information"],
            acceptance_criteria=["System can store customer data"],
            non_functional_requirements=["System must be secure"],
            constraints=["Must integrate with existing systems"],
            assumptions=["Users have basic computer skills"]
        )
        
        document = await requirements_agent.generate_requirements_document(spec)
        
        assert document is not None
        assert len(document) > 0
        assert "Customer Management System" in document
    
    @pytest.mark.asyncio
    async def test_add_traceability_record(self, requirements_agent):
        """Test adding traceability records"""
        record = await requirements_agent.add_traceability_record(
            requirement_id="US-1",
            source="stakeholder_interview",
            rationale="Derived from stakeholder requirements",
            dependencies=["US-2"],
            impacted_components=["frontend", "backend"]
        )
        
        assert record is not None
        assert isinstance(record, RequirementsTraceability)
        assert record.requirement_id == "US-1"
        assert record.source == "stakeholder_interview"
        assert len(requirements_agent._traceability_records) == 1
    
    @pytest.mark.asyncio
    async def test_get_traceability_matrix(self, requirements_agent):
        """Test generating traceability matrix"""
        # Add a specification first
        spec = RequirementSpec(
            title="Customer Management System",
            description="A system for managing customer information and interactions",
            user_stories=["As a user, I want to store customer information"],
            acceptance_criteria=["System can store customer data"]
        )
        requirements_agent._current_spec = spec
        
        # Add traceability records
        await requirements_agent.add_traceability_record(
            requirement_id="US-1",
            source="stakeholder_interview",
            rationale="Derived from stakeholder requirements"
        )
        
        matrix = await requirements_agent.get_traceability_matrix()
        
        assert matrix is not None
        assert "traceability_matrix" in matrix
        assert "requirements_count" in matrix
        assert "traceability_records_count" in matrix
        assert matrix["requirements_count"] == 1
        assert matrix["traceability_records_count"] == 1
    
    def test_get_requirements_summary(self, requirements_agent):
        """Test getting requirements summary"""
        # Test with no specification
        summary = requirements_agent.get_requirements_summary()
        assert summary["status"] == "no_specification"
        
        # Test with specification
        spec = RequirementSpec(
            title="Customer Management System",
            description="A system for managing customer information and interactions",
            user_stories=["As a user, I want to store customer information"],
            acceptance_criteria=["System can store customer data"],
            stakeholders=["Project Manager"]
        )
        requirements_agent._current_spec = spec
        
        summary = requirements_agent.get_requirements_summary()
        assert summary["specification_id"] == spec.id
        assert summary["title"] == "Customer Management System"
        assert summary["user_stories_count"] == 1
        assert summary["stakeholders_count"] == 1


class TestRequirementsIntegrationWorkflow:
    """Test the RequirementsIntegrationWorkflow"""
    
    @pytest.fixture
    def sample_project_data(self):
        """Sample project data for testing"""
        return {
            "project_id": "test-project-001",
            "initial_request": "Build a customer management system for a small business",
            "stakeholders": ["Project Manager", "Technical Lead", "Product Owner"]
        }
    
    @pytest.mark.asyncio
    async def test_requirements_integration_workflow_creation(self, sample_project_data):
        """Test creating requirements integration workflow"""
        workflow = RequirementsIntegrationWorkflow()
        assert workflow is not None
    
    @pytest.mark.asyncio
    async def test_requirements_integration_state(self, sample_project_data):
        """Test requirements integration state management"""
        state = RequirementsIntegrationState(
            project_id=sample_project_data["project_id"],
            initial_request=sample_project_data["initial_request"]
        )
        
        assert state.project_id == sample_project_data["project_id"]
        assert state.initial_request == sample_project_data["initial_request"]
        assert state.status == "initialized"
        assert state.current_phase == "dialogue"
        assert len(state.dialogue_history) == 0
        assert len(state.stakeholder_approvals) == 0
        assert len(state.traceability_records) == 0
    
    @pytest.mark.asyncio
    async def test_requirements_integration_result(self):
        """Test requirements integration result structure"""
        spec = RequirementSpec(
            title="Test System",
            description="A test system",
            user_stories=["Test user story"],
            acceptance_criteria=["Test criteria"]
        )
        
        result = RequirementsIntegrationResult(
            project_id="test-project",
            requirements_spec=spec,
            approval_status="approved",
            traceability_matrix={"test": "matrix"},
            requirements_document="Test document",
            workflow_duration=120.5,
            stakeholder_count=3,
            requirements_count=1
        )
        
        assert result.project_id == "test-project"
        assert result.approval_status == "approved"
        assert result.workflow_duration == 120.5
        assert result.stakeholder_count == 3
        assert result.requirements_count == 1


class TestRequirementsIntegrationFeatures:
    """Test the specific features required by Phase C1.1.1"""
    
    @pytest.mark.asyncio
    async def test_formal_requirements_elicitation(self):
        """Test formal requirements elicitation phase"""
        agent = RequirementsAgent()
        
        # Test dialogue initiation
        questions = await agent.start_requirements_dialogue("Build a web application")
        assert questions is not None
        assert len(agent._dialogue_history) > 0
        
        # Test response analysis
        analysis = await agent.analyze_stakeholder_response("We need user authentication and data storage")
        assert analysis is not None
        assert len(agent._dialogue_history) > 1
    
    @pytest.mark.asyncio
    async def test_requirements_validation_and_approval(self):
        """Test requirements validation and stakeholder approval"""
        agent = RequirementsAgent()
        
        # Create specification
        spec = RequirementSpec(
            title="Test System",
            description="A test system",
            user_stories=["Test story"],
            acceptance_criteria=["Test criteria"]
        )
        
        # Test validation
        validation = await agent.validate_requirements(spec)
        assert "is_valid" in validation
        assert "confidence_score" in validation
        
        # Test approval request
        approval = await agent.request_stakeholder_approval(spec, ["Stakeholder 1"])
        assert "approval_document" in approval
        assert len(approval["approval_records"]) == 1
    
    @pytest.mark.asyncio
    async def test_requirements_traceability(self):
        """Test requirements traceability system"""
        agent = RequirementsAgent()
        
        # Add traceability record
        record = await agent.add_traceability_record(
            requirement_id="REQ-1",
            source="stakeholder_interview",
            rationale="Business requirement",
            dependencies=["REQ-2"],
            impacted_components=["frontend", "backend"]
        )
        
        assert record.requirement_id == "REQ-1"
        assert record.source == "stakeholder_interview"
        assert "REQ-2" in record.dependencies
        assert "frontend" in record.impacted_components
        
        # Test traceability matrix
        spec = RequirementSpec(
            title="Test System",
            description="A test system",
            user_stories=["Test story"]
        )
        agent._current_spec = spec
        
        matrix = await agent.get_traceability_matrix()
        assert "traceability_matrix" in matrix
        assert matrix["traceability_records_count"] == 1
    
    @pytest.mark.asyncio
    async def test_requirements_document_generation(self):
        """Test requirements specification document generation"""
        agent = RequirementsAgent()
        
        spec = RequirementSpec(
            title="Customer Management System",
            description="A comprehensive customer management system",
            user_stories=[
                "As a user, I want to store customer information",
                "As a user, I want to track customer interactions"
            ],
            acceptance_criteria=[
                "System can store customer data",
                "System can record interactions"
            ],
            non_functional_requirements=[
                "System must be secure",
                "System must be scalable"
            ],
            constraints=["Must integrate with existing systems"],
            assumptions=["Users have basic computer skills"]
        )
        
        document = await agent.generate_requirements_document(spec)
        
        assert document is not None
        assert len(document) > 0
        assert "Customer Management System" in document
        assert "Executive Summary" in document or "Project Overview" in document


if __name__ == "__main__":
    pytest.main([__file__]) 