"""
Comprehensive tests for Phase 7.1: Critical Missing Components Implementation

Tests all Phase 7.1 components:
1. Classifier Agent System
2. Cost-Monitoring-Agent
3. Task-Complexity-Classifier
4. Post-Mortem Agent
5. Mutation Testing Agent
6. Phase 7.1 Workflow Integration
"""

import pytest
import asyncio
import json
from datetime import datetime
from unittest.mock import Mock, patch, AsyncMock

from src.models.task import Task, TaskComplexity, TaskType, CostMetrics
from src.agents.classifier_agent import ClassifierAgent, ClassificationResult, ModelType
from src.agents.cost_monitor import CostMonitorAgent, BudgetConfig, BudgetPeriod
from src.agents.task_complexity_classifier import TaskComplexityClassifier, ComplexityAnalysis, OrchestrationLevel
from src.agents.post_mortem_agent import PostMortemAgent, FailureType, FailureSeverity, PostMortemReport
from src.agents.mutation_testing_agent import MutationTestingAgent, MutationTestReport
from src.workflows.phase_7_1_workflow import Phase71Orchestrator, Phase71WorkflowInput, Phase71WorkflowOutput


class TestClassifierAgent:
    """Test Classifier Agent System for dynamic model selection."""
    
    @pytest.fixture
    def classifier_agent(self):
        return ClassifierAgent()
    
    @pytest.fixture
    def simple_task(self):
        return Task(
            id="test_task_1",
            description="Create a simple React component for user login form",
            expected_outputs=["login_form_component.tsx"],
            success_criteria=["Component renders without errors", "Form validation works"],
            task_type=TaskType.CODE_GENERATION
        )
    
    @pytest.fixture
    def complex_task(self):
        return Task(
            id="test_task_2",
            description="Design and implement a microservices architecture for e-commerce platform with authentication, payment processing, and inventory management",
            expected_outputs=["architecture_diagram.pdf", "service_definitions.yaml", "deployment_configs"],
            success_criteria=[
                "Architecture supports 10k concurrent users",
                "Payment processing is PCI compliant",
                "System has 99.9% uptime",
                "Services are properly documented",
                "Security audit passes"
            ],
            task_type=TaskType.PLANNING
        )
    
    @pytest.mark.asyncio
    async def test_classify_simple_task(self, classifier_agent, simple_task):
        """Test classification of a simple task."""
        result = await classifier_agent.classify_task(simple_task)
        
        assert result is not None
        assert result.recommended_model in [ModelType.GEMINI_FLASH, ModelType.GEMINI_PRO]
        assert result.complexity in [TaskComplexity.SIMPLE, TaskComplexity.MODERATE]
        assert result.estimated_cost_usd > 0
        assert result.confidence_score > 0.5
        assert not result.should_escalate_to_hitl
    
    @pytest.mark.asyncio
    async def test_classify_complex_task(self, classifier_agent, complex_task):
        """Test classification of a complex task."""
        result = await classifier_agent.classify_task(complex_task)
        
        assert result is not None
        assert result.recommended_model in [ModelType.CLAUDE_SONNET, ModelType.CLAUDE_OPUS]
        assert result.complexity in [TaskComplexity.COMPLEX, TaskComplexity.VERY_COMPLEX]
        assert result.estimated_cost_usd > 1.0
        assert result.should_escalate_to_hitl
    
    @pytest.mark.asyncio
    async def test_template_engine_classification(self, classifier_agent):
        """Test classification for template engine tasks."""
        template_task = Task(
            id="template_task",
            description="Create a standard React form component using template",
            expected_outputs=["form_component.tsx"],
            success_criteria=["Component follows template pattern"],
            task_type=TaskType.TEMPLATE_GENERATION
        )
        
        result = await classifier_agent.classify_task(template_task)
        
        assert result.recommended_model == ModelType.TEMPLATE_ENGINE
        assert result.complexity == TaskComplexity.TRIVIAL
        assert result.estimated_cost_usd == 0.0
        assert not result.requires_orchestration


class TestCostMonitorAgent:
    """Test Cost-Monitoring-Agent for LLM token usage tracking."""
    
    @pytest.fixture
    def cost_monitor(self):
        return CostMonitorAgent()
    
    @pytest.fixture
    def budget_config(self):
        return BudgetConfig(
            period=BudgetPeriod.DAILY,
            limit_usd=100.0,
            warning_threshold=0.8,
            critical_threshold=0.95
        )
    
    @pytest.fixture
    def sample_cost_metrics(self):
        return CostMetrics(
            llm_tokens_used=1000,
            estimated_cost_usd=2.5,
            execution_time_seconds=30.0,
            model_used="gemini-1.5-pro"
        )
    
    @pytest.mark.asyncio
    async def test_register_task(self, cost_monitor):
        """Test task registration for cost monitoring."""
        task = Task(id="test_task", description="Test task", expected_outputs=[], success_criteria=[])
        
        await cost_monitor.register_task(task)
        
        assert task.id in cost_monitor.active_tasks
        assert cost_monitor.active_tasks[task.id] == task
    
    @pytest.mark.asyncio
    async def test_update_task_cost(self, cost_monitor, sample_cost_metrics):
        """Test updating task cost metrics."""
        task = Task(id="test_task", description="Test task", expected_outputs=[], success_criteria=[])
        await cost_monitor.register_task(task)
        
        await cost_monitor.update_task_cost(task.id, sample_cost_metrics)
        
        assert cost_monitor.cost_metrics.total_tokens == 1000
        assert cost_monitor.cost_metrics.total_cost_usd == 2.5
        assert "gemini-1.5-pro" in cost_monitor.cost_metrics.model_breakdown
    
    @pytest.mark.asyncio
    async def test_budget_configuration(self, cost_monitor, budget_config):
        """Test budget configuration."""
        await cost_monitor.set_budget_config(budget_config)
        
        status = await cost_monitor.get_budget_status()
        assert "daily" in status
        assert status["daily"]["limit"] == 100.0
    
    @pytest.mark.asyncio
    async def test_cost_summary(self, cost_monitor, sample_cost_metrics):
        """Test cost summary generation."""
        task = Task(id="test_task", description="Test task", expected_outputs=[], success_criteria=[])
        await cost_monitor.register_task(task)
        await cost_monitor.update_task_cost(task.id, sample_cost_metrics)
        
        summary = await cost_monitor.get_cost_summary()
        
        assert summary["total_cost_usd"] == 2.5
        assert summary["total_tokens"] == 1000
        assert summary["active_tasks"] == 1


class TestTaskComplexityClassifier:
    """Test Task-Complexity-Classifier for orchestration overhead optimization."""
    
    @pytest.fixture
    def complexity_classifier(self):
        return TaskComplexityClassifier()
    
    @pytest.fixture
    def simple_task(self):
        return Task(
            id="simple_task",
            description="Add a button to the user interface",
            expected_outputs=["button_component.tsx"],
            success_criteria=["Button renders correctly"],
            task_type=TaskType.CODE_GENERATION
        )
    
    @pytest.fixture
    def complex_task(self):
        return Task(
            id="complex_task",
            description="Implement a distributed caching system with Redis cluster and load balancing",
            expected_outputs=["cache_system.py", "deployment.yaml", "monitoring_config"],
            success_criteria=[
                "System handles 1M requests per second",
                "Cache hit ratio > 90%",
                "Automatic failover works",
                "Monitoring alerts configured"
            ],
            task_type=TaskType.INTEGRATION
        )
    
    @pytest.mark.asyncio
    async def test_analyze_simple_task(self, complexity_classifier, simple_task):
        """Test complexity analysis of a simple task."""
        analysis = await complexity_classifier.analyze_complexity(simple_task)
        
        assert analysis is not None
        assert analysis.complexity_score < 0.5
        assert analysis.orchestration_level in [OrchestrationLevel.DIRECT_EXECUTION, OrchestrationLevel.SIMPLE_DELEGATION]
        assert analysis.risk_assessment == "low"
    
    @pytest.mark.asyncio
    async def test_analyze_complex_task(self, complexity_classifier, complex_task):
        """Test complexity analysis of a complex task."""
        analysis = await complexity_classifier.analyze_complexity(complex_task)
        
        assert analysis is not None
        assert analysis.complexity_score > 0.7
        assert analysis.orchestration_level == OrchestrationLevel.FULL_ORCHESTRATION
        assert analysis.risk_assessment in ["medium", "high"]
    
    @pytest.mark.asyncio
    async def test_bypass_orchestration(self, complexity_classifier, simple_task):
        """Test orchestration bypass decision."""
        should_bypass, analysis = await complexity_classifier.should_bypass_orchestration(simple_task)
        
        assert should_bypass is True
        assert analysis.orchestration_level != OrchestrationLevel.FULL_ORCHESTRATION


class TestPostMortemAgent:
    """Test Post-Mortem Agent and strategic adaptation loop."""
    
    @pytest.fixture
    def post_mortem_agent(self):
        return PostMortemAgent()
    
    @pytest.fixture
    def cost_overrun_data(self):
        return {
            "cost_overrun": True,
            "cost_overrun_percentage": 75,
            "cost_overrun_amount": 150.0,
            "affected_tasks": ["task_1", "task_2"],
            "affected_agents": ["agent_1"]
        }
    
    @pytest.fixture
    def system_failure_data(self):
        return {
            "system_downtime": True,
            "system_downtime_minutes": 45,
            "error_messages": ["Connection timeout", "Database connection failed"],
            "affected_tasks": ["task_1", "task_2", "task_3"],
            "affected_agents": ["agent_1", "agent_2"]
        }
    
    @pytest.mark.asyncio
    async def test_trigger_cost_overrun_post_mortem(self, post_mortem_agent, cost_overrun_data):
        """Test post-mortem analysis for cost overrun."""
        report = await post_mortem_agent.trigger_post_mortem(cost_overrun_data)
        
        assert report is not None
        assert report.failure_type == FailureType.COST_OVERRUN
        assert report.severity == FailureSeverity.HIGH
        assert len(report.affected_tasks) == 2
        assert len(report.root_causes) > 0
        assert len(report.recommendations) > 0
    
    @pytest.mark.asyncio
    async def test_trigger_system_failure_post_mortem(self, post_mortem_agent, system_failure_data):
        """Test post-mortem analysis for system failure."""
        report = await post_mortem_agent.trigger_post_mortem(system_failure_data)
        
        assert report is not None
        assert report.failure_type == FailureType.SYSTEM_FAILURE
        assert report.severity == FailureSeverity.CRITICAL
        assert len(report.affected_tasks) == 3
        assert len(report.root_causes) > 0
    
    @pytest.mark.asyncio
    async def test_failure_patterns(self, post_mortem_agent, cost_overrun_data):
        """Test failure pattern analysis."""
        # Trigger a post-mortem first
        await post_mortem_agent.trigger_post_mortem(cost_overrun_data)
        
        patterns = await post_mortem_agent.get_failure_patterns()
        
        assert patterns is not None
        assert "total_failures" in patterns
        assert patterns["total_failures"] > 0
        assert "cost_overrun" in patterns["failure_types"]


class TestMutationTestingAgent:
    """Test Mutation Testing Agent for test effectiveness evaluation."""
    
    @pytest.fixture
    def mutation_agent(self):
        return MutationTestingAgent()
    
    @pytest.fixture
    def sample_python_code(self):
        return '''
def add_numbers(a, b):
    return a + b

def multiply_numbers(a, b):
    return a * b

def is_positive(number):
    return number > 0

def calculate_average(numbers):
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)
'''
    
    @pytest.fixture
    def sample_test_code(self):
        return '''
import pytest
from test_file import add_numbers, multiply_numbers, is_positive, calculate_average

def test_add_numbers():
    assert add_numbers(2, 3) == 5
    assert add_numbers(-1, 1) == 0

def test_multiply_numbers():
    assert multiply_numbers(2, 3) == 6
    assert multiply_numbers(0, 5) == 0

def test_is_positive():
    assert is_positive(5) == True
    assert is_positive(-3) == False

def test_calculate_average():
    assert calculate_average([1, 2, 3]) == 2
    assert calculate_average([]) == 0
'''
    
    @pytest.mark.asyncio
    async def test_mutation_operators_initialization(self, mutation_agent):
        """Test mutation operators initialization."""
        assert len(mutation_agent.mutation_operators) > 0
        
        # Check for key mutation types
        mutation_types = [op.mutation_type for op in mutation_agent.mutation_operators]
        assert MutationType.ARITHMETIC_OPERATOR in mutation_types
        assert MutationType.RELATIONAL_OPERATOR in mutation_types
        assert MutationType.LOGICAL_OPERATOR in mutation_types
    
    @pytest.mark.asyncio
    async def test_find_mutation_points(self, mutation_agent, sample_python_code):
        """Test finding mutation points in code."""
        import ast
        
        ast_tree = ast.parse(sample_python_code)
        points = mutation_agent._find_mutation_points(ast_tree)
        
        assert len(points) > 0
        
        # Should find arithmetic operators
        arithmetic_points = [p for p in points if p["type"] == MutationType.ARITHMETIC_OPERATOR]
        assert len(arithmetic_points) > 0
        
        # Should find relational operators
        relational_points = [p for p in points if p["type"] == MutationType.RELATIONAL_OPERATOR]
        assert len(relational_points) > 0
    
    @pytest.mark.asyncio
    async def test_generate_arithmetic_mutations(self, mutation_agent):
        """Test arithmetic operator mutation generation."""
        point = {
            "type": MutationType.ARITHMETIC_OPERATOR,
            "line": 1,
            "column": 0,
            "operators": ["+", "-", "*"]
        }
        
        original_line = "result = a + b"
        mutations = mutation_agent._generate_arithmetic_mutations(point, original_line, "test_id")
        
        assert len(mutations) > 0
        assert any("result = a - b" in mut["mutated_code"] for mut in mutations)
        assert any("result = a * b" in mut["mutated_code"] for mut in mutations)
    
    @pytest.mark.asyncio
    async def test_mutation_statistics(self, mutation_agent):
        """Test mutation testing statistics."""
        stats = await mutation_agent.get_mutation_statistics()
        
        assert stats is not None
        assert "total_tests" in stats
        assert "average_mutation_score" in stats
        assert "quality_distribution" in stats


class TestPhase71Workflow:
    """Test Phase 7.1 Workflow Integration."""
    
    @pytest.fixture
    def orchestrator(self):
        return Phase71Orchestrator()
    
    @pytest.fixture
    def sample_task(self):
        return Task(
            id="workflow_test_task",
            description="Implement a REST API endpoint for user authentication with JWT tokens",
            expected_outputs=["auth_endpoint.py", "jwt_utils.py", "test_auth.py"],
            success_criteria=[
                "Endpoint accepts username/password",
                "Returns JWT token on success",
                "Handles invalid credentials",
                "Tests pass with 90% coverage"
            ],
            task_type=TaskType.CODE_GENERATION
        )
    
    @pytest.fixture
    def budget_config(self):
        return BudgetConfig(
            period=BudgetPeriod.DAILY,
            limit_usd=50.0,
            warning_threshold=0.8,
            critical_threshold=0.95
        )
    
    @pytest.mark.asyncio
    async def test_workflow_execution(self, orchestrator, sample_task, budget_config):
        """Test complete workflow execution."""
        result = await orchestrator.process_task(
            sample_task,
            enable_classification=True,
            enable_cost_monitoring=True,
            enable_complexity_analysis=True,
            enable_mutation_testing=False,
            budget_config=budget_config
        )
        
        assert result is not None
        assert result.task_id == sample_task.id
        assert result.success is True
        assert result.execution_time > 0
        
        # Check that all components were executed
        assert result.classification_result is not None
        assert result.complexity_analysis is not None
        assert result.cost_metrics is not None
        assert len(result.recommendations) > 0
    
    @pytest.mark.asyncio
    async def test_workflow_with_mutation_testing(self, orchestrator, sample_task):
        """Test workflow with mutation testing enabled."""
        # Modify task to be testing-related
        sample_task.task_type = TaskType.TESTING
        sample_task.description = "Write comprehensive tests for authentication system"
        
        result = await orchestrator.process_task(
            sample_task,
            enable_mutation_testing=True
        )
        
        assert result is not None
        assert result.success is True
        assert result.mutation_report is not None
    
    @pytest.mark.asyncio
    async def test_system_status(self, orchestrator):
        """Test system status retrieval."""
        status = await orchestrator.get_system_status()
        
        assert status is not None
        assert "cost_monitoring" in status
        assert "budget_status" in status
        assert "failure_patterns" in status
        assert "adaptation_status" in status
        assert "mutation_statistics" in status
    
    @pytest.mark.asyncio
    async def test_budget_configuration(self, orchestrator, budget_config):
        """Test budget configuration through orchestrator."""
        await orchestrator.configure_budget(budget_config)
        
        status = await orchestrator.get_system_status()
        budget_status = status["budget_status"]
        
        assert "daily" in budget_status
        assert budget_status["daily"]["limit"] == 50.0
    
    @pytest.mark.asyncio
    async def test_post_mortem_trigger(self, orchestrator):
        """Test post-mortem triggering through orchestrator."""
        failure_data = {
            "cost_overrun": True,
            "cost_overrun_percentage": 120,
            "affected_tasks": ["task_1"],
            "affected_agents": ["agent_1"]
        }
        
        await orchestrator.trigger_post_mortem(failure_data)
        
        # Verify post-mortem was triggered by checking status
        status = await orchestrator.get_system_status()
        patterns = status["failure_patterns"]
        
        assert patterns["total_failures"] > 0


class TestPhase71Integration:
    """Integration tests for Phase 7.1 components."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_workflow(self):
        """Test end-to-end workflow with all components."""
        orchestrator = Phase71Orchestrator()
        
        # Create a complex task that will trigger multiple components
        task = Task(
            id="integration_test_task",
            description="Design and implement a secure microservices architecture for a financial application with real-time transaction processing, fraud detection, and regulatory compliance",
            expected_outputs=[
                "architecture_design.pdf",
                "service_definitions.yaml",
                "security_config.yaml",
                "deployment_scripts",
                "test_suite.py",
                "monitoring_dashboard.json"
            ],
            success_criteria=[
                "System handles 100k transactions per second",
                "Fraud detection accuracy > 95%",
                "Compliance with PCI DSS and SOX",
                "99.99% uptime SLA",
                "End-to-end latency < 100ms",
                "Test coverage > 95%"
            ],
            task_type=TaskType.PLANNING
        )
        
        # Configure budget
        budget_config = BudgetConfig(
            period=BudgetPeriod.DAILY,
            limit_usd=200.0,
            warning_threshold=0.7,
            critical_threshold=0.9
        )
        
        # Execute workflow
        result = await orchestrator.process_task(
            task,
            enable_classification=True,
            enable_cost_monitoring=True,
            enable_complexity_analysis=True,
            enable_mutation_testing=True,
            budget_config=budget_config
        )
        
        # Verify results
        assert result.success is True
        assert result.classification_result is not None
        assert result.complexity_analysis is not None
        assert result.cost_metrics is not None
        
        # Verify classification results
        classification = result.classification_result
        assert classification.recommended_model in [ModelType.CLAUDE_SONNET, ModelType.CLAUDE_OPUS]
        assert classification.complexity in [TaskComplexity.COMPLEX, TaskComplexity.VERY_COMPLEX]
        assert classification.should_escalate_to_hitl is True
        
        # Verify complexity analysis
        complexity = result.complexity_analysis
        assert complexity.orchestration_level == OrchestrationLevel.FULL_ORCHESTRATION
        assert complexity.complexity_score > 0.7
        
        # Verify cost monitoring
        cost = result.cost_metrics
        assert cost.estimated_cost_usd > 5.0
        
        # Verify recommendations
        assert len(result.recommendations) > 0
        assert any("escalate" in rec.lower() for rec in result.recommendations)
        assert any("cost" in rec.lower() for rec in result.recommendations)
    
    @pytest.mark.asyncio
    async def test_error_handling_and_recovery(self):
        """Test error handling and recovery mechanisms."""
        orchestrator = Phase71Orchestrator()
        
        # Create a task that will cause issues
        task = Task(
            id="error_test_task",
            description="",  # Empty description should cause issues
            expected_outputs=[],
            success_criteria=[],
            task_type=TaskType.CODE_GENERATION
        )
        
        # Execute workflow
        result = await orchestrator.process_task(task)
        
        # Should handle errors gracefully
        assert result is not None
        # May or may not succeed, but should not crash
        assert hasattr(result, 'success')
        assert hasattr(result, 'error_message')


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 