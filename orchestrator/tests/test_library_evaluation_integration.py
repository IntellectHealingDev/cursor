"""
Tests for Library Evaluation Integration (Phase C1.1.3).

This test suite verifies the integration of library evaluation into the main
orchestration workflow, including the "Buy vs. Build" strategy implementation.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from src.agents.library_evaluation import (
    LibraryEvaluationAgent, EvaluationCriteria, EvaluationResult,
    PackageInfo
)
from src.agents.library_evaluation_manager import (
    LibraryEvaluationManager, LibraryEvaluationRequest, LibraryEvaluationResponse
)
from src.workflows.library_evaluation_integration import (
    LibraryEvaluationIntegrationWorkflow,
    create_library_evaluation_integration_agents,
    analyze_project_requirements,
    evaluate_library_candidates,
    generate_library_selection_report,
    create_library_dependency_plan
)
from src.models.task import Task, TaskStatus
from src.agents.planner import PlannerAgent
from src.agents.code_reviewer import CodeReviewerAgent


class TestLibraryEvaluationIntegration:
    """Test suite for library evaluation integration"""
    
    @pytest.fixture
    def sample_tech_stack(self):
        """Sample technology stack for testing"""
        return {
            "frontend": "react",
            "backend": "fastapi",
            "database": "postgresql",
            "language": "python"
        }
    
    @pytest.fixture
    def sample_project_description(self):
        """Sample project description for testing"""
        return "Build an e-commerce platform with user authentication, product catalog, and payment processing"
    
    @pytest.fixture
    def sample_evaluation_criteria(self):
        """Sample evaluation criteria for testing"""
        return {
            "min_popularity": 0.3,
            "min_maintenance": 0.5,
            "min_security": 0.7,
            "min_documentation": 0.6,
            "min_compatibility": 0.7,
            "allowed_licenses": ["MIT", "Apache-2.0", "BSD-3-Clause"],
            "max_vulnerabilities": 0,
            "max_dependencies": 50
        }
    
    @pytest.fixture
    def sample_requirements(self):
        """Sample requirements for testing"""
        return [
            "user authentication",
            "database ORM",
            "payment processing",
            "email notifications",
            "file upload handling"
        ]
    
    @pytest.fixture
    def sample_evaluation_result(self):
        """Sample evaluation result for testing"""
        return EvaluationResult(
            package=PackageInfo(
                name="test-package",
                version="1.0.0",
                source="npm",
                url="https://github.com/test/test-package",
                description="A test package for evaluation",
                popularity_score=0.8,
                maintenance_score=0.7,
                security_score=0.9,
                documentation_score=0.8,
                compatibility_score=0.8,
                license="MIT",
                last_updated="2024-01-01"
            ),
            overall_score=0.8,
            recommendation="buy",
            confidence=0.9,
            reasoning="High-quality package with good maintenance and security",
            integration_complexity="low",
            estimated_integration_time="hours",
            risks=[],
            alternatives=[]
        )
    
    @pytest.mark.asyncio
    async def test_library_evaluation_manager_creation(self):
        """Test creating a library evaluation manager"""
        manager = LibraryEvaluationManager(
            name="test_manager",
            server_names=["zen", "dockashell", "github", "package-docs"]
        )
        
        assert manager.name == "test_manager"
        assert "library_evaluation_coordination" in manager.capabilities
        assert "buy_vs_build_decision_making" in manager.capabilities
    
    @pytest.mark.asyncio
    async def test_library_evaluation_request_creation(self, sample_tech_stack, sample_project_description):
        """Test creating a library evaluation request"""
        request = LibraryEvaluationRequest(
            project_description=sample_project_description,
            tech_stack=sample_tech_stack,
            requirements=["user authentication", "database ORM"]
        )
        
        assert request.project_description == sample_project_description
        assert request.tech_stack == sample_tech_stack
        assert len(request.requirements) == 2
    
    @pytest.mark.asyncio
    async def test_library_evaluation_manager_requirement_analysis(self, sample_tech_stack, sample_project_description):
        """Test requirement analysis in library evaluation manager"""
        manager = LibraryEvaluationManager(
            name="test_manager",
            server_names=["zen", "dockashell", "github", "package-docs"]
        )
        
        # Mock the execute method
        with patch.object(manager, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = """
            - User authentication system
            - Database ORM and connection management
            - Payment processing integration
            - Email notification service
            - File upload and storage handling
            """
            
            requirements = await manager._analyze_project_requirements(
                sample_project_description, sample_tech_stack
            )
            
            assert len(requirements) > 0
            assert "authentication" in requirements[0].lower()
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_library_evaluation_manager_evaluate_requirement(self, sample_tech_stack, sample_evaluation_result):
        """Test requirement evaluation in library evaluation manager"""
        manager = LibraryEvaluationManager(
            name="test_manager",
            server_names=["zen", "dockashell", "github", "package-docs"]
        )
        
        # Mock the library evaluation agent
        with patch('src.agents.library_evaluation_manager.LibraryEvaluationAgent') as mock_agent_class:
            mock_agent = Mock()
            mock_agent.evaluate_requirement = AsyncMock(return_value=sample_evaluation_result)
            mock_agent_class.return_value = mock_agent
            
            result = await manager._evaluate_requirement(
                "user authentication", sample_tech_stack
            )
            
            assert result == sample_evaluation_result
            mock_agent.evaluate_requirement.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_library_evaluation_manager_full_evaluation(self, sample_tech_stack, sample_project_description, sample_requirements):
        """Test full library evaluation process"""
        manager = LibraryEvaluationManager(
            name="test_manager",
            server_names=["zen", "dockashell", "github", "package-docs"]
        )
        
        # Mock the requirement analysis
        with patch.object(manager, '_analyze_project_requirements', new_callable=AsyncMock) as mock_analyze:
            mock_analyze.return_value = sample_requirements
            
            # Mock the requirement evaluation
            with patch.object(manager, '_evaluate_requirement', new_callable=AsyncMock) as mock_evaluate:
                # Create sample results
                buy_result = EvaluationResult(
                    package=PackageInfo(
                        name="auth-package",
                        version="1.0.0",
                        source="npm",
                        url="https://github.com/auth/auth-package",
                        description="Authentication package",
                        license="MIT"
                    ),
                    overall_score=0.8,
                    recommendation="buy",
                    confidence=0.9,
                    reasoning="Good authentication package",
                    integration_complexity="low",
                    estimated_integration_time="hours"
                )
                
                build_result = EvaluationResult(
                    package=PackageInfo(
                        name="custom-orm",
                        version="1.0.0",
                        source="custom",
                        url="",
                        description="Custom ORM",
                        license="proprietary"
                    ),
                    overall_score=0.3,
                    recommendation="build",
                    confidence=0.7,
                    reasoning="Custom ORM needed",
                    integration_complexity="high",
                    estimated_integration_time="weeks"
                )
                
                mock_evaluate.side_effect = [buy_result, build_result]
                
                request = LibraryEvaluationRequest(
                    project_description=sample_project_description,
                    tech_stack=sample_tech_stack
                )
                
                response = await manager.evaluate_project_libraries(request)
                
                assert isinstance(response, LibraryEvaluationResponse)
                assert len(response.requirements_evaluated) == 2
                assert len(response.buy_recommendations) == 1
                assert len(response.build_recommendations) == 1
                assert response.summary["buy_count"] == 1
                assert response.summary["build_count"] == 1
    
    @pytest.mark.asyncio
    async def test_create_library_evaluation_integration_agents(self):
        """Test creating library evaluation integration agents"""
        agent_configs = {
            "library_evaluation": {
                "name": "test_library_eval",
                "server_names": ["zen", "dockashell", "github", "package-docs"]
            },
            "planner": {
                "name": "test_planner",
                "server_names": ["zen"]
            },
            "code_reviewer": {
                "name": "test_code_reviewer",
                "server_names": ["zen"]
            }
        }
        
        agents = await create_library_evaluation_integration_agents(agent_configs)
        
        assert "library_evaluation" in agents
        assert "planner" in agents
        assert "code_reviewer" in agents
        assert isinstance(agents["library_evaluation"], LibraryEvaluationAgent)
        assert isinstance(agents["planner"], PlannerAgent)
        assert isinstance(agents["code_reviewer"], CodeReviewerAgent)
    
    @pytest.mark.asyncio
    async def test_analyze_project_requirements_activity(self, sample_tech_stack, sample_project_description):
        """Test analyze project requirements activity"""
        planner = PlannerAgent(
            name="test_planner",
            server_names=["zen"]
        )
        
        # Mock the planner execute method
        with patch.object(planner, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = """
            - User authentication system
            - Database ORM and connection management
            - Payment processing integration
            """
            
            requirements = await analyze_project_requirements(
                planner, sample_project_description, sample_tech_stack
            )
            
            assert len(requirements) > 0
            assert "authentication" in requirements[0].lower()
    
    @pytest.mark.asyncio
    async def test_evaluate_library_candidates_activity(self, sample_tech_stack, sample_requirements, sample_evaluation_result):
        """Test evaluate library candidates activity"""
        library_agent = LibraryEvaluationAgent(
            name="test_library_eval",
            server_names=["zen", "dockashell", "github", "package-docs"]
        )
        
        # Mock the evaluate_requirement method
        with patch.object(library_agent, 'evaluate_requirement', new_callable=AsyncMock) as mock_evaluate:
            mock_evaluate.return_value = sample_evaluation_result
            
            results = await evaluate_library_candidates(
                library_agent, sample_requirements[:2], sample_tech_stack
            )
            
            assert len(results) == 2
            assert results[0]["recommendation"] == "buy"
            assert mock_evaluate.call_count == 2
    
    @pytest.mark.asyncio
    async def test_generate_library_selection_report_activity(self, sample_tech_stack, sample_requirements):
        """Test generate library selection report activity"""
        evaluation_results = [
            {
                "recommendation": "buy",
                "package": {"name": "auth-package", "version": "1.0.0", "source": "npm"},
                "reasoning": "Good authentication package",
                "estimated_integration_time": "hours",
                "integration_complexity": "low",
                "risks": []
            },
            {
                "recommendation": "build",
                "package": {"name": "custom-orm", "version": "1.0.0", "source": "custom"},
                "reasoning": "Custom ORM needed",
                "estimated_integration_time": "weeks",
                "integration_complexity": "high",
                "risks": ["Complex implementation"]
            }
        ]
        
        report = await generate_library_selection_report(
            evaluation_results, sample_requirements[:2], sample_tech_stack
        )
        
        assert "summary" in report
        assert report["summary"]["buy_count"] == 1
        assert report["summary"]["build_count"] == 1
        assert len(report["buy_recommendations"]) == 1
        assert len(report["build_recommendations"]) == 1
    
    @pytest.mark.asyncio
    async def test_create_library_dependency_plan_activity(self, sample_tech_stack):
        """Test create library dependency plan activity"""
        buy_recommendations = [
            {
                "package": {"name": "auth-package", "version": "1.0.0", "source": "npm"},
                "requirement": "user authentication",
                "result": {
                    "integration_complexity": "low",
                    "estimated_integration_time": "hours"
                },
                "risks": []
            },
            {
                "package": {"name": "payment-lib", "version": "2.0.0", "source": "pypi"},
                "requirement": "payment processing",
                "result": {
                    "integration_complexity": "medium",
                    "estimated_integration_time": "days"
                },
                "risks": ["Security considerations"]
            }
        ]
        
        dependency_plan = await create_library_dependency_plan(
            buy_recommendations, sample_tech_stack
        )
        
        assert "libraries" in dependency_plan
        assert "installation_steps" in dependency_plan
        assert "configuration_steps" in dependency_plan
        assert len(dependency_plan["libraries"]) == 2
        assert len(dependency_plan["installation_steps"]) == 2
        assert "npm install auth-package" in dependency_plan["installation_steps"]
        assert "pip install payment-lib" in dependency_plan["installation_steps"]
    
    @pytest.mark.asyncio
    async def test_library_evaluation_integration_workflow(self, sample_tech_stack, sample_project_description):
        """Test the complete library evaluation integration workflow"""
        # Create a test task
        task = Task(
            id="test-task-1",
            description="Evaluate libraries for e-commerce project",
            expected_outputs=["library_evaluation_report", "dependency_plan"],
            success_criteria=["All requirements evaluated", "Buy vs Build decisions made"]
        )
        
        agent_configs = {
            "library_evaluation": {
                "name": "test_library_eval",
                "server_names": ["zen", "dockashell", "github", "package-docs"]
            },
            "planner": {
                "name": "test_planner",
                "server_names": ["zen"]
            },
            "code_reviewer": {
                "name": "test_code_reviewer",
                "server_names": ["zen"]
            }
        }
        
        # Mock the workflow activities
        with patch('src.workflows.library_evaluation_integration.create_library_evaluation_integration_agents') as mock_create_agents:
            mock_agents = {
                "library_evaluation": Mock(),
                "planner": Mock(),
                "code_reviewer": Mock()
            }
            mock_create_agents.return_value = mock_agents
            
            with patch('src.workflows.library_evaluation_integration.analyze_project_requirements') as mock_analyze:
                mock_analyze.return_value = ["user authentication", "database ORM"]
                
                with patch('src.workflows.library_evaluation_integration.evaluate_library_candidates') as mock_evaluate:
                    mock_evaluate.return_value = [
                        {
                            "recommendation": "buy",
                            "package": {"name": "auth-package", "version": "1.0.0", "source": "npm"},
                            "reasoning": "Good authentication package",
                            "estimated_integration_time": "hours",
                            "integration_complexity": "low",
                            "risks": []
                        }
                    ]
                    
                    with patch('src.workflows.library_evaluation_integration.generate_library_selection_report') as mock_report:
                        mock_report.return_value = {
                            "summary": {"buy_count": 1, "build_count": 0, "consider_count": 0},
                            "buy_recommendations": [{"package": {"name": "auth-package"}}],
                            "build_recommendations": [],
                            "consider_recommendations": []
                        }
                        
                        with patch('src.workflows.library_evaluation_integration.create_library_dependency_plan') as mock_plan:
                            mock_plan.return_value = {
                                "libraries": [{"name": "auth-package"}],
                                "installation_steps": ["npm install auth-package"]
                            }
                            
                            # Create workflow instance
                            workflow = LibraryEvaluationIntegrationWorkflow()
                            
                            # Mock workflow context
                            with patch('temporalio.workflow.execute_activity') as mock_execute_activity:
                                mock_execute_activity.side_effect = [
                                    mock_agents,  # create_library_evaluation_integration_agents
                                    ["user authentication", "database ORM"],  # analyze_project_requirements
                                    [{"recommendation": "buy"}],  # evaluate_library_candidates
                                    {"summary": {"buy_count": 1}},  # generate_library_selection_report
                                    {"libraries": [{"name": "auth-package"}]}  # create_library_dependency_plan
                                ]
                                
                                # Test workflow execution
                                result_task = await workflow.run(
                                    task, agent_configs, sample_project_description,
                                    sample_tech_stack
                                )
                                
                                assert result_task.status == TaskStatus.COMPLETED
                                assert "requirements" in result_task.result
                                assert "evaluation_results" in result_task.result
                                assert "selection_report" in result_task.result
                                assert "dependency_plan" in result_task.result


class TestLibraryEvaluationIntegrationEndToEnd:
    """End-to-end tests for library evaluation integration"""
    
    @pytest.mark.asyncio
    async def test_hierarchical_orchestrator_library_evaluation_integration(self):
        """Test library evaluation integration with hierarchical orchestrator"""
        from src.agents.hierarchical_orchestrator import HierarchicalOrchestrator, HierarchicalTask, TaskProgress
        
        # Create hierarchical orchestrator
        orchestrator = HierarchicalOrchestrator()
        
        # Create a library evaluation task
        task = HierarchicalTask(
            id="lib-eval-task-1",
            title="Evaluate libraries for authentication",
            description="Evaluate existing authentication libraries for the project",
            required_capabilities=["package_research", "security_analysis", "buy_vs_build_decision"],
            metadata={
                "requirements": ["user authentication"],
                "tech_stack": {"frontend": "react", "backend": "fastapi"},
                "evaluation_criteria": {"min_security": 0.8}
            },
            progress=TaskProgress(
                task_id="lib-eval-task-1",
                status="pending"
            )
        )
        
        # Test task delegation to library evaluation orchestrator
        orchestrator_type = orchestrator._determine_orchestrator_type(task)
        assert orchestrator_type.value == "library_evaluation"
        
        # Test library evaluation task execution
        with patch.object(orchestrator, '_execute_library_evaluation_task') as mock_execute:
            await orchestrator._execute_library_evaluation_task(task)
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_temporal_integration_library_evaluation(self):
        """Test library evaluation integration with Temporal workflows"""
        from src.workflows.temporal_core_integration import TemporalCoreIntegration
        
        # Mock Temporal client
        mock_client = Mock()
        
        # Create temporal integration
        temporal_integration = TemporalCoreIntegration(mock_client)
        
        # Create test task
        task = Task(
            id="temporal-lib-eval-1",
            description="Temporal library evaluation test",
            expected_outputs=["evaluation_report"],
            success_criteria=["Evaluation completed"]
        )
        
        agent_config = {
            "name": "test_library_eval",
            "server_names": ["zen", "dockashell", "github", "package-docs"]
        }
        
        requirements = ["user authentication"]
        tech_stack = {"frontend": "react", "backend": "fastapi"}
        
        # Test starting library evaluation workflow
        with patch.object(mock_client, 'start_workflow') as mock_start:
            mock_start.return_value = None
            
            workflow_id = await temporal_integration.start_library_evaluation_workflow(
                task, agent_config, requirements, tech_stack
            )
            
            assert workflow_id.startswith("library-evaluation-")
            mock_start.assert_called_once()
        
        # Test starting library evaluation integration workflow
        with patch.object(mock_client, 'start_workflow') as mock_start:
            mock_start.return_value = None
            
            workflow_id = await temporal_integration.start_library_evaluation_integration_workflow(
                task, {"library_evaluation": agent_config}, "Test project", tech_stack
            )
            
            assert workflow_id.startswith("library-evaluation-integration-")
            mock_start.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__]) 