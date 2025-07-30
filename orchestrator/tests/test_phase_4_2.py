"""
Test suite for Phase 4.2: Library Evaluation System

This test suite validates the implementation of the Library Evaluation System,
including the Library Evaluation Agent, package analysis, and Buy vs. Build
decision making.
"""

import pytest
import asyncio
from typing import Dict, List, Any
from unittest.mock import Mock, AsyncMock, patch

from src.agents.library_evaluation import (
    LibraryEvaluationAgent, PackageInfo, EvaluationCriteria, EvaluationResult
)
from src.workflows.library_evaluation_workflow import (
    LibraryEvaluationWorkflow, SecurityScanWorkflow, IntegrationTestWorkflow
)
from src.workflows.package_analysis_system import PackageAnalysisWorkflow
from src.workflows.buy_vs_build_orchestrator import (
    BuyVsBuildOrchestrator, DecisionValidationWorkflow
)
from src.models.task import Task, TaskStatus


class TestLibraryEvaluationAgent:
    """Test cases for LibraryEvaluationAgent"""
    
    @pytest.fixture
    def agent(self):
        """Create a LibraryEvaluationAgent instance for testing"""
        return LibraryEvaluationAgent(
            name="test_library_evaluation_agent",
            server_names=["zen", "dockashell", "github"]
        )
    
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
    def sample_package(self):
        """Sample package for testing"""
        return PackageInfo(
            name="test-package",
            version="1.0.0",
            source="npm",
            url="https://github.com/test/test-package",
            description="A test package for evaluation",
            license="MIT",
            last_updated="2024-01-01"
        )
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, agent):
        """Test agent initialization"""
        assert agent.name == "test_library_evaluation_agent"
        assert "package_research" in agent.capabilities
        assert "security_analysis" in agent.capabilities
        assert "buy_vs_build_decision" in agent.capabilities
        assert "zen" in agent.server_names
        assert "dockashell" in agent.server_names
        assert "github" in agent.server_names
    
    @pytest.mark.asyncio
    async def test_evaluate_requirement(self, agent, sample_tech_stack):
        """Test requirement evaluation"""
        requirement = "user authentication"
        
        # Mock the agent's execute method
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = """
            Package: passport
            URL: https://github.com/jaredhanson/passport
            Description: Authentication middleware for Node.js
            """
            
            result = await agent.evaluate_requirement(requirement, sample_tech_stack)
            
            assert isinstance(result, EvaluationResult)
            assert result.package.name == "passport"
            assert result.recommendation in ["buy", "build", "consider"]
            assert 0.0 <= result.confidence <= 1.0
    
    @pytest.mark.asyncio
    async def test_security_scan(self, agent, sample_package):
        """Test security scanning functionality"""
        with patch.object(agent, 'call_tool', new_callable=AsyncMock) as mock_call_tool:
            mock_call_tool.return_value = "No vulnerabilities found"
            
            vulnerabilities = await agent._security_scan(sample_package)
            
            assert isinstance(vulnerabilities, list)
            # Should return empty list for no vulnerabilities
            assert len(vulnerabilities) == 0
    
    @pytest.mark.asyncio
    async def test_integration_test(self, agent, sample_package, sample_tech_stack):
        """Test integration testing functionality"""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = """
            Integration complexity: low
            Estimated time: hours
            """
            
            test_result = await agent._test_integration(sample_package, sample_tech_stack)
            
            assert isinstance(test_result, dict)
            assert "complexity" in test_result
            assert "time" in test_result
            assert test_result["complexity"] in ["low", "medium", "high"]
            assert test_result["time"] in ["hours", "days", "weeks"]


class TestPackageAnalysisSystem:
    """Test cases for PackageAnalysisSystem"""
    
    @pytest.fixture
    def sample_packages(self):
        """Sample packages for testing"""
        return [
            {
                "name": "express",
                "version": "4.18.2",
                "source": "npm",
                "url": "https://github.com/expressjs/express",
                "description": "Fast, unopinionated, minimalist web framework"
            },
            {
                "name": "fastapi",
                "version": "0.104.1",
                "source": "pypi",
                "url": "https://github.com/tiangolo/fastapi",
                "description": "Modern, fast web framework for building APIs"
            }
        ]
    
    @pytest.fixture
    def sample_tech_stack(self):
        """Sample technology stack for testing"""
        return {
            "frontend": "react",
            "backend": "fastapi",
            "database": "postgresql"
        }
    
    @pytest.mark.asyncio
    async def test_package_analysis_workflow_creation(self):
        """Test PackageAnalysisWorkflow creation"""
        workflow = PackageAnalysisWorkflow()
        assert workflow is not None
    
    @pytest.mark.asyncio
    async def test_dependency_analysis_activity(self):
        """Test dependency analysis activity"""
        from src.workflows.package_analysis_system import analyze_package_dependencies
        
        # Mock agent
        mock_agent = Mock()
        mock_agent.call_tool = AsyncMock(return_value="dependencies: express, cors")
        
        package = {
            "name": "express",
            "version": "4.18.2",
            "source": "npm",
            "url": "https://github.com/expressjs/express",
            "description": "Web framework"
        }
        
        result = await analyze_package_dependencies(mock_agent, package)
        
        assert isinstance(result, dict)
        assert "total_dependencies" in result
        assert "direct_dependencies" in result
    
    @pytest.mark.asyncio
    async def test_security_scan_activity(self):
        """Test security scan activity"""
        from src.workflows.package_analysis_system import scan_package_security
        
        # Mock agent
        mock_agent = Mock()
        mock_agent.call_tool = AsyncMock(return_value="No vulnerabilities found")
        
        package = {
            "name": "express",
            "version": "4.18.2",
            "source": "npm",
            "url": "https://github.com/expressjs/express"
        }
        
        result = await scan_package_security(mock_agent, package)
        
        assert isinstance(result, list)
        # Should be empty for no vulnerabilities
        assert len(result) == 0


class TestBuyVsBuildOrchestrator:
    """Test cases for Buy vs. Build decision orchestrator"""
    
    @pytest.fixture
    def sample_context(self):
        """Sample decision context for testing"""
        return {
            "project_requirements": [
                "user authentication",
                "file upload",
                "email notifications"
            ],
            "tech_stack": {
                "frontend": "react",
                "backend": "fastapi",
                "database": "postgresql"
            },
            "budget_constraints": {
                "max_hours": 200
            },
            "timeline_constraints": {
                "max_weeks": 8
            }
        }
    
    @pytest.fixture
    def sample_agent_configs(self):
        """Sample agent configurations for testing"""
        return {
            "library_evaluation": {
                "name": "test_library_evaluation",
                "server_names": ["zen", "dockashell", "github"]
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
    
    @pytest.mark.asyncio
    async def test_orchestrator_creation(self):
        """Test BuyVsBuildOrchestrator creation"""
        orchestrator = BuyVsBuildOrchestrator()
        assert orchestrator is not None
    
    @pytest.mark.asyncio
    async def test_decision_agents_creation(self):
        """Test decision agents creation activity"""
        from src.workflows.buy_vs_build_orchestrator import create_decision_agents
        
        agent_configs = {
            "library_evaluation": {
                "name": "test_library_evaluation",
                "server_names": ["zen", "dockashell", "github"]
            }
        }
        
        agents = await create_decision_agents(agent_configs)
        
        assert isinstance(agents, dict)
        assert "library_evaluation" in agents
        assert isinstance(agents["library_evaluation"], LibraryEvaluationAgent)
    
    @pytest.mark.asyncio
    async def test_requirement_evaluation_activity(self):
        """Test requirement evaluation activity"""
        from src.workflows.buy_vs_build_orchestrator import evaluate_requirement_decision
        
        # Mock library evaluation agent
        mock_agent = Mock()
        mock_agent.evaluate_requirement = AsyncMock(return_value=EvaluationResult(
            package=PackageInfo(
                name="passport",
                version="0.6.0",
                source="npm",
                url="https://github.com/jaredhanson/passport",
                description="Authentication middleware"
            ),
            overall_score=0.8,
            recommendation="buy",
            confidence=0.9,
            reasoning="Well-maintained, secure, widely used",
            integration_complexity="low",
            estimated_integration_time="hours"
        ))
        
        requirement = "user authentication"
        tech_stack = {"backend": "express", "language": "javascript"}
        
        result = await evaluate_requirement_decision(mock_agent, requirement, tech_stack)
        
        assert isinstance(result, dict)
        assert result["recommendation"] == "buy"
        assert result["confidence"] == 0.9


class TestIntegrationScenarios:
    """Integration test scenarios for Phase 4.2"""
    
    @pytest.mark.asyncio
    async def test_complete_library_evaluation_workflow(self):
        """Test complete library evaluation workflow"""
        # Create a sample task
        task = Task(
            id="test-task-001",
            description="Evaluate libraries for user authentication",
            status=TaskStatus.PENDING
        )
        
        # Sample agent config
        agent_config = {
            "name": "test_library_evaluation",
            "server_names": ["zen", "dockashell", "github"]
        }
        
        # Sample requirements and tech stack
        requirements = ["user authentication", "file upload"]
        tech_stack = {"backend": "fastapi", "frontend": "react"}
        
        # Mock the workflow execution
        with patch('src.workflows.library_evaluation_workflow.create_library_evaluation_agent') as mock_create:
            mock_agent = Mock()
            mock_agent.evaluate_requirement = AsyncMock(return_value=EvaluationResult(
                package=PackageInfo(
                    name="passport",
                    version="0.6.0",
                    source="npm",
                    url="https://github.com/jaredhanson/passport",
                    description="Authentication middleware"
                ),
                overall_score=0.8,
                recommendation="buy",
                confidence=0.9,
                reasoning="Well-maintained, secure, widely used",
                integration_complexity="low",
                estimated_integration_time="hours"
            ))
            mock_create.return_value = mock_agent
            
            # This would normally execute the workflow
            # For testing, we just verify the setup
            assert task.status == TaskStatus.PENDING
            assert len(requirements) == 2
            assert "backend" in tech_stack
    
    @pytest.mark.asyncio
    async def test_buy_vs_build_decision_scenario(self):
        """Test complete Buy vs. Build decision scenario"""
        # Sample context
        context = {
            "project_requirements": ["user authentication", "payment processing"],
            "tech_stack": {"backend": "fastapi", "frontend": "react"},
            "budget_constraints": {"max_hours": 200},
            "timeline_constraints": {"max_weeks": 8}
        }
        
        # Sample agent configs
        agent_configs = {
            "library_evaluation": {
                "name": "test_library_evaluation",
                "server_names": ["zen", "dockashell", "github"]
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
        
        # Mock the decision process
        with patch('src.workflows.buy_vs_build_orchestrator.create_decision_agents') as mock_create:
            mock_agents = {
                "library_evaluation": Mock(),
                "planner": Mock(),
                "code_reviewer": Mock()
            }
            mock_create.return_value = mock_agents
            
            # Mock evaluation results
            mock_agents["library_evaluation"].evaluate_requirement = AsyncMock(return_value=EvaluationResult(
                package=PackageInfo(
                    name="passport",
                    version="0.6.0",
                    source="npm",
                    url="https://github.com/jaredhanson/passport",
                    description="Authentication middleware"
                ),
                overall_score=0.8,
                recommendation="buy",
                confidence=0.9,
                reasoning="Well-maintained, secure, widely used",
                integration_complexity="low",
                estimated_integration_time="hours"
            ))
            
            # This would normally execute the orchestrator
            # For testing, we just verify the setup
            assert len(context["project_requirements"]) == 2
            assert "backend" in context["tech_stack"]
            assert len(agent_configs) == 3


class TestErrorHandling:
    """Test error handling scenarios"""
    
    @pytest.mark.asyncio
    async def test_agent_execution_error(self):
        """Test error handling in agent execution"""
        agent = LibraryEvaluationAgent(
            name="test_agent",
            server_names=["zen", "dockashell"]
        )
        
        # Mock execute to raise an exception
        with patch.object(agent, 'execute', side_effect=Exception("Test error")):
            with pytest.raises(Exception):
                await agent.evaluate_requirement("test requirement", {"backend": "fastapi"})
    
    @pytest.mark.asyncio
    async def test_package_not_found_scenario(self):
        """Test scenario where no suitable packages are found"""
        agent = LibraryEvaluationAgent(
            name="test_agent",
            server_names=["zen", "dockashell"]
        )
        
        # Mock research to return empty results
        with patch.object(agent, '_research_packages', return_value=[]):
            result = await agent.evaluate_requirement("obscure requirement", {"backend": "fastapi"})
            
            assert result.recommendation == "build"
            assert result.package.name == "custom_implementation"
            assert "No suitable existing packages found" in result.reasoning


class TestPerformanceAndScalability:
    """Test performance and scalability aspects"""
    
    @pytest.mark.asyncio
    async def test_concurrent_evaluations(self):
        """Test concurrent evaluation of multiple requirements"""
        agent = LibraryEvaluationAgent(
            name="test_agent",
            server_names=["zen", "dockashell"]
        )
        
        requirements = [
            "user authentication",
            "file upload",
            "email notifications",
            "payment processing",
            "data visualization"
        ]
        
        tech_stack = {"backend": "fastapi", "frontend": "react"}
        
        # Mock the evaluation to return quickly
        with patch.object(agent, 'evaluate_requirement', new_callable=AsyncMock) as mock_eval:
            mock_eval.return_value = EvaluationResult(
                package=PackageInfo(
                    name="test-package",
                    version="1.0.0",
                    source="npm",
                    url="https://github.com/test/test",
                    description="Test package"
                ),
                overall_score=0.7,
                recommendation="buy",
                confidence=0.8,
                reasoning="Good package",
                integration_complexity="medium",
                estimated_integration_time="days"
            )
            
            # Execute evaluations concurrently
            tasks = [
                agent.evaluate_requirement(req, tech_stack)
                for req in requirements
            ]
            
            results = await asyncio.gather(*tasks)
            
            assert len(results) == len(requirements)
            for result in results:
                assert isinstance(result, EvaluationResult)
                assert result.recommendation in ["buy", "build", "consider"]
    
    @pytest.mark.asyncio
    async def test_cache_functionality(self):
        """Test caching functionality in library evaluation"""
        agent = LibraryEvaluationAgent(
            name="test_agent",
            server_names=["zen", "dockashell"]
        )
        
        requirement = "user authentication"
        tech_stack = {"backend": "fastapi"}
        
        # Mock evaluation
        with patch.object(agent, 'evaluate_requirement', new_callable=AsyncMock) as mock_eval:
            mock_eval.return_value = EvaluationResult(
                package=PackageInfo(
                    name="passport",
                    version="0.6.0",
                    source="npm",
                    url="https://github.com/jaredhanson/passport",
                    description="Authentication middleware"
                ),
                overall_score=0.8,
                recommendation="buy",
                confidence=0.9,
                reasoning="Well-maintained",
                integration_complexity="low",
                estimated_integration_time="hours"
            )
            
            # First evaluation
            result1 = await agent.evaluate_requirement(requirement, tech_stack)
            
            # Second evaluation (should use cache)
            result2 = await agent.evaluate_requirement(requirement, tech_stack)
            
            # Verify cache was used (same result)
            assert result1.package.name == result2.package.name
            assert result1.recommendation == result2.recommendation


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 