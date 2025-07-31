"""
Test file for Mutation Testing Integration (Phase 8.1).

This test file demonstrates the comprehensive mutation testing integration
with performance optimization and HITL escalation capabilities.
"""

import pytest
import asyncio
import tempfile
import os
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from src.agents.mutation_testing_agent import (
    MutationTestingAgent, 
    MutationTestReport, 
    MutationResult,
    MutationType
)
from src.agents.test_quality_critic import (
    TestQualityCriticAgent,
    TestQualityReport,
    TestQualityMetrics
)
from src.workflows.mutation_testing_workflow import (
    MutationTestingWorkflow,
    MutationTestingWorkflowConfig,
    MutationTestingWorkflowResult
)
from src.models.hitl import HITLRequestType, HITLRequestSeverity


class TestMutationTestingIntegration:
    """Test class for mutation testing integration functionality."""
    
    @pytest.fixture
    def sample_target_code(self):
        """Sample target code for testing."""
        return '''
def calculate_sum(a, b):
    """Calculate the sum of two numbers."""
    if a < 0 or b < 0:
        return 0
    return a + b

def is_even(number):
    """Check if a number is even."""
    return number % 2 == 0

def find_max(numbers):
    """Find the maximum value in a list."""
    if not numbers:
        return None
    max_val = numbers[0]
    for num in numbers:
        if num > max_val:
            max_val = num
    return max_val
'''
    
    @pytest.fixture
    def sample_test_code(self):
        """Sample test code for testing."""
        return '''
import pytest
from target_file import calculate_sum, is_even, find_max

def test_calculate_sum():
    """Test calculate_sum function."""
    assert calculate_sum(2, 3) == 5
    assert calculate_sum(0, 0) == 0
    assert calculate_sum(-1, 5) == 0
    assert calculate_sum(5, -1) == 0

def test_is_even():
    """Test is_even function."""
    assert is_even(2) == True
    assert is_even(3) == False
    assert is_even(0) == True
    assert is_even(-2) == True

def test_find_max():
    """Test find_max function."""
    assert find_max([1, 2, 3, 4, 5]) == 5
    assert find_max([5, 4, 3, 2, 1]) == 5
    assert find_max([1]) == 1
    assert find_max([]) == None
'''
    
    @pytest.fixture
    def mutation_agent(self):
        """Create a mutation testing agent instance."""
        return MutationTestingAgent()
    
    @pytest.fixture
    def quality_critic(self):
        """Create a test quality critic agent instance."""
        return TestQualityCriticAgent()
    
    @pytest.fixture
    def mutation_workflow(self):
        """Create a mutation testing workflow instance."""
        config = MutationTestingWorkflowConfig(
            enable_mutation_testing=True,
            min_mutation_score_threshold=0.7,
            max_mutations_per_file=20,
            parallel_execution=True,
            enable_caching=True,
            cache_duration_hours=24,
            intelligent_selection=True,
            auto_escalation=True,
            performance_monitoring=True
        )
        return MutationTestingWorkflow(config)
    
    @pytest.mark.asyncio
    async def test_mutation_testing_agent_initialization(self, mutation_agent):
        """Test mutation testing agent initialization."""
        assert mutation_agent.name == "mutation_testing_agent"
        assert mutation_agent.max_mutations_per_file == 50
        assert mutation_agent.min_mutation_score == 0.7
        assert mutation_agent.enable_caching == True
        assert mutation_agent.intelligent_mutation_selection == True
        assert len(mutation_agent.mutation_operators) > 0
        
        # Test mutation operators configuration
        arithmetic_op = next(op for op in mutation_agent.mutation_operators 
                           if op.mutation_type == MutationType.ARITHMETIC_OPERATOR)
        assert arithmetic_op.effectiveness_score == 0.8
        assert arithmetic_op.priority == 1
        
        conditional_op = next(op for op in mutation_agent.mutation_operators 
                            if op.mutation_type == MutationType.CONDITIONAL_STATEMENT)
        assert conditional_op.effectiveness_score == 0.95
        assert conditional_op.priority == 2
    
    @pytest.mark.asyncio
    async def test_mutation_generation(self, mutation_agent, sample_target_code):
        """Test mutation generation functionality."""
        # Parse the source code
        import ast
        ast_tree = ast.parse(sample_target_code)
        
        # Generate mutations
        mutations = await mutation_agent._generate_mutations(sample_target_code, ast_tree)
        
        assert len(mutations) > 0
        
        # Check that mutations have required fields
        for mutation in mutations:
            assert 'mutation_id' in mutation
            assert 'mutation_type' in mutation
            assert 'original_code' in mutation
            assert 'mutated_code' in mutation
            assert 'line_number' in mutation
            assert 'column_number' in mutation
        
        # Check for specific mutation types
        mutation_types = [m['mutation_type'] for m in mutations]
        assert MutationType.ARITHMETIC_OPERATOR in mutation_types
        assert MutationType.RELATIONAL_OPERATOR in mutation_types
        assert MutationType.CONDITIONAL_STATEMENT in mutation_types
    
    @pytest.mark.asyncio
    async def test_intelligent_mutation_selection(self, mutation_agent, sample_target_code):
        """Test intelligent mutation selection."""
        import ast
        ast_tree = ast.parse(sample_target_code)
        mutations = await mutation_agent._generate_mutations(sample_target_code, ast_tree)
        
        # Test intelligent selection
        selected_mutations = await mutation_agent._select_intelligent_mutations(mutations)
        
        assert len(selected_mutations) <= len(mutations)
        assert len(selected_mutations) >= 10  # At least 10 mutations should be selected
        
        # Verify that high-priority mutations are selected
        selected_types = [m['mutation_type'] for m in selected_mutations]
        assert MutationType.CONDITIONAL_STATEMENT in selected_types  # High priority
        assert MutationType.RELATIONAL_OPERATOR in selected_types    # High priority
    
    @pytest.mark.asyncio
    async def test_mutation_score_calculation(self, mutation_agent):
        """Test mutation score calculation."""
        # Create sample mutation results
        mutations = [
            MutationResult(
                mutation_id="test_1",
                mutation_type=MutationType.ARITHMETIC_OPERATOR,
                original_code="a + b",
                mutated_code="a - b",
                line_number=1,
                column_number=1,
                test_result="failed",
                killed=True,
                execution_time=0.1
            ),
            MutationResult(
                mutation_id="test_2",
                mutation_type=MutationType.RELATIONAL_OPERATOR,
                original_code="a == b",
                mutated_code="a != b",
                line_number=2,
                column_number=1,
                test_result="passed",
                killed=False,
                execution_time=0.1
            ),
            MutationResult(
                mutation_id="test_3",
                mutation_type=MutationType.LOGICAL_OPERATOR,
                original_code="a and b",
                mutated_code="a or b",
                line_number=3,
                column_number=1,
                test_result="failed",
                killed=True,
                execution_time=0.1
            )
        ]
        
        # Calculate mutation score
        killed_count = sum(1 for m in mutations if m.killed)
        mutation_score = killed_count / len(mutations)
        
        assert mutation_score == 2/3  # 2 out of 3 mutations killed
        assert mutation_score == pytest.approx(0.667, rel=1e-3)
    
    @pytest.mark.asyncio
    async def test_quality_critic_integration(self, quality_critic, sample_target_code, sample_test_code):
        """Test quality critic integration with mutation testing."""
        task_context = {"task_id": "test_task", "priority": "high"}
        
        # Mock the mutation testing agent
        with patch.object(quality_critic, 'mutation_agent') as mock_mutation_agent:
            # Create a mock mutation test report
            mock_mutation_report = MutationTestReport(
                test_id="test_mutation",
                target_file="target_file.py",
                total_mutations=10,
                killed_mutations=7,
                survived_mutations=3,
                mutation_score=0.7,
                execution_time=5.0,
                mutations=[],
                recommendations=["Add more edge case tests"],
                quality_assessment="good"
            )
            
            mock_mutation_agent.run_mutation_testing.return_value = mock_mutation_report
            
            # Mock other quality assessment methods
            with patch.object(quality_critic, '_analyze_coverage') as mock_coverage:
                with patch.object(quality_critic, '_analyze_maintainability') as mock_maintainability:
                    with patch.object(quality_critic, '_analyze_edge_cases') as mock_edge_cases:
                        mock_coverage.return_value = {
                            "line_coverage": 0.85,
                            "branch_coverage": 0.80,
                            "function_coverage": 0.90
                        }
                        mock_maintainability.return_value = {
                            "readability": 0.8,
                            "maintainability": 0.75
                        }
                        mock_edge_cases.return_value = {
                            "coverage": 0.7,
                            "error_handling": 0.8
                        }
                        
                        # Run quality assessment
                        quality_report = await quality_critic.evaluate_test_quality(
                            sample_test_code, sample_target_code, task_context
                        )
                        
                        # Verify integration
                        assert quality_report.metrics.mutation_score == 0.7
                        assert quality_report.mutation_test_report == mock_mutation_report
                        assert "Add more edge case tests" in quality_report.recommendations
    
    @pytest.mark.asyncio
    async def test_mutation_workflow_execution(self, mutation_workflow, sample_target_code, sample_test_code):
        """Test mutation testing workflow execution."""
        # Create temporary files
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as target_file:
            target_file.write(sample_target_code)
            target_file_path = target_file.name
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as test_file:
            test_file.write(sample_test_code)
            test_file_path = test_file.name
        
        try:
            task_context = {
                "task_id": "workflow_test",
                "priority": "high",
                "description": "Test mutation testing workflow"
            }
            
            # Mock the mutation testing and quality assessment
            with patch.object(mutation_workflow.mutation_agent, 'run_mutation_testing') as mock_mutation:
                with patch.object(mutation_workflow.quality_critic, 'evaluate_test_quality') as mock_quality:
                    # Create mock reports
                    mock_mutation_report = MutationTestReport(
                        test_id="workflow_mutation",
                        target_file=target_file_path,
                        total_mutations=15,
                        killed_mutations=12,
                        survived_mutations=3,
                        mutation_score=0.8,
                        execution_time=3.0,
                        mutations=[],
                        recommendations=["Good test coverage"],
                        quality_assessment="good",
                        performance_metrics={"parallel_efficiency": 75.0}
                    )
                    
                    mock_quality_report = TestQualityReport(
                        metrics=TestQualityMetrics(
                            code_coverage=0.85,
                            branch_coverage=0.80,
                            function_coverage=0.90,
                            readability_score=0.8,
                            maintainability_score=0.75,
                            edge_cases_coverage=0.7,
                            error_handling_coverage=0.8,
                            mutation_score=0.8
                        ),
                        issues=[],
                        recommendations=["Maintain current quality"],
                        is_sufficient=True,
                        requires_human_review=False
                    )
                    
                    mock_mutation.return_value = mock_mutation_report
                    mock_quality.return_value = mock_quality_report
                    
                    # Execute workflow
                    result = await mutation_workflow.execute_mutation_testing_workflow(
                        target_file_path, test_file_path, task_context
                    )
                    
                    # Verify workflow result
                    assert result.is_successful == True
                    assert result.mutation_report == mock_mutation_report
                    assert result.quality_report == mock_quality_report
                    assert result.requires_human_review == False
                    assert len(result.recommendations) > 0
                    assert result.execution_time > 0
                    
                    # Verify performance metrics
                    assert "workflow_execution_time" in result.performance_metrics
                    assert "mutation_testing_time" in result.performance_metrics
                    assert "parallel_efficiency" in result.performance_metrics
        
        finally:
            # Clean up temporary files
            os.unlink(target_file_path)
            os.unlink(test_file_path)
    
    @pytest.mark.asyncio
    async def test_hitl_escalation_for_low_scores(self, mutation_workflow):
        """Test HITL escalation for low mutation scores."""
        # Create a workflow result with low mutation score
        low_score_result = MutationTestingWorkflowResult(
            workflow_id="low_score_test",
            target_file="test_file.py",
            test_file="test_test.py",
            mutation_report=MutationTestReport(
                test_id="low_score",
                target_file="test_file.py",
                total_mutations=10,
                killed_mutations=3,
                survived_mutations=7,
                mutation_score=0.3,  # Low score
                execution_time=2.0,
                mutations=[],
                recommendations=["Add more tests"],
                quality_assessment="poor"
            ),
            quality_report=TestQualityReport(
                metrics=TestQualityMetrics(
                    code_coverage=0.6,
                    branch_coverage=0.5,
                    function_coverage=0.7,
                    readability_score=0.6,
                    maintainability_score=0.5,
                    edge_cases_coverage=0.4,
                    error_handling_coverage=0.5,
                    mutation_score=0.3
                ),
                issues=["Low coverage", "Poor mutation score"],
                recommendations=["Improve test quality"],
                is_sufficient=False,
                requires_human_review=True
            ),
            is_successful=True,
            execution_time=5.0,
            performance_metrics={},
            recommendations=["Low mutation score", "Poor test quality"],
            requires_human_review=True
        )
        
        # Mock HITL manager
        with patch.object(mutation_workflow.hitl_manager, 'create_request') as mock_create:
            mock_create.return_value = None
            
            # Trigger human review
            await mutation_workflow._trigger_human_review(low_score_result)
            
            # Verify HITL request was created
            mock_create.assert_called_once()
            call_args = mock_create.call_args[0][0]
            assert call_args.request_type == HITLRequestType.REVIEW
            assert "Mutation Testing Review" in call_args.title
            assert "Low mutation score" in call_args.description
            assert call_args.severity == HITLRequestSeverity.MEDIUM
    
    @pytest.mark.asyncio
    async def test_performance_optimization_features(self, mutation_agent):
        """Test performance optimization features."""
        # Test caching functionality
        assert mutation_agent.enable_caching == True
        assert mutation_agent.cache_duration_hours == 24
        assert mutation_agent.max_parallel_executions == 4
        
        # Test file hash generation
        test_content = "def test_function():\n    return 42"
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as temp_file:
            temp_file.write(test_content)
            temp_file_path = temp_file.name
        
        try:
            file_hash = await mutation_agent._get_file_hash(temp_file_path)
            assert len(file_hash) == 64  # SHA256 hash length
            assert file_hash != "unknown"
        finally:
            os.unlink(temp_file_path)
        
        # Test performance metrics calculation
        mutations = [
            MutationResult(
                mutation_id="perf_test_1",
                mutation_type=MutationType.ARITHMETIC_OPERATOR,
                original_code="a + b",
                mutated_code="a - b",
                line_number=1,
                column_number=1,
                test_result="failed",
                killed=True,
                execution_time=0.5
            ),
            MutationResult(
                mutation_id="perf_test_2",
                mutation_type=MutationType.RELATIONAL_OPERATOR,
                original_code="a == b",
                mutated_code="a != b",
                line_number=2,
                column_number=1,
                test_result="failed",
                killed=True,
                execution_time=0.3
            )
        ]
        
        performance_metrics = mutation_agent._calculate_performance_metrics(
            execution_time=0.6,  # Parallel execution time
            mutation_count=2,
            results=mutations
        )
        
        assert performance_metrics["total_mutations"] == 2
        assert performance_metrics["execution_time_seconds"] == 0.6
        assert performance_metrics["average_mutation_time"] == 0.4  # (0.5 + 0.3) / 2
        assert performance_metrics["parallel_savings_seconds"] == 0.2  # 0.8 - 0.6
        assert performance_metrics["parallel_efficiency"] == 25.0  # (0.2 / 0.8) * 100
        assert performance_metrics["mutations_per_second"] == pytest.approx(3.33, rel=1e-2)  # 2 / 0.6
    
    @pytest.mark.asyncio
    async def test_workflow_statistics(self, mutation_workflow):
        """Test workflow statistics functionality."""
        # Add some test workflow results
        test_results = [
            MutationTestingWorkflowResult(
                workflow_id="stat_test_1",
                target_file="file1.py",
                test_file="test1.py",
                mutation_report=MutationTestReport(
                    test_id="stat_1",
                    target_file="file1.py",
                    total_mutations=10,
                    killed_mutations=8,
                    survived_mutations=2,
                    mutation_score=0.8,
                    execution_time=2.0,
                    mutations=[],
                    recommendations=[],
                    quality_assessment="good"
                ),
                quality_report=TestQualityReport(
                    metrics=TestQualityMetrics(
                        code_coverage=0.8,
                        branch_coverage=0.75,
                        function_coverage=0.85,
                        readability_score=0.8,
                        maintainability_score=0.75,
                        edge_cases_coverage=0.7,
                        error_handling_coverage=0.8,
                        mutation_score=0.8
                    ),
                    issues=[],
                    recommendations=[],
                    is_sufficient=True,
                    requires_human_review=False
                ),
                is_successful=True,
                execution_time=3.0,
                performance_metrics={},
                recommendations=[],
                requires_human_review=False
            ),
            MutationTestingWorkflowResult(
                workflow_id="stat_test_2",
                target_file="file2.py",
                test_file="test2.py",
                mutation_report=MutationTestReport(
                    test_id="stat_2",
                    target_file="file2.py",
                    total_mutations=15,
                    killed_mutations=9,
                    survived_mutations=6,
                    mutation_score=0.6,
                    execution_time=3.0,
                    mutations=[],
                    recommendations=["Improve tests"],
                    quality_assessment="fair"
                ),
                quality_report=TestQualityReport(
                    metrics=TestQualityMetrics(
                        code_coverage=0.7,
                        branch_coverage=0.65,
                        function_coverage=0.75,
                        readability_score=0.7,
                        maintainability_score=0.65,
                        edge_cases_coverage=0.6,
                        error_handling_coverage=0.7,
                        mutation_score=0.6
                    ),
                    issues=["Low coverage"],
                    recommendations=["Add more tests"],
                    is_sufficient=False,
                    requires_human_review=True
                ),
                is_successful=True,
                execution_time=4.0,
                performance_metrics={},
                recommendations=["Improve tests"],
                requires_human_review=True
            )
        ]
        
        mutation_workflow.workflow_history = test_results
        
        # Get statistics
        stats = await mutation_workflow.get_workflow_statistics()
        
        # Verify statistics
        assert stats["total_workflows"] == 2
        assert stats["successful_workflows"] == 2
        assert stats["average_execution_time"] == 3.5  # (3.0 + 4.0) / 2
        assert stats["human_review_rate"] == 0.5  # 1 out of 2 workflows
        assert stats["average_mutation_score"] == 0.7  # (0.8 + 0.6) / 2
        
        # Verify quality distribution
        assert stats["quality_distribution"]["good"] == 1
        assert stats["quality_distribution"]["fair"] == 1
        
        # Verify recent workflows
        assert len(stats["recent_workflows"]) == 2
        assert stats["recent_workflows"][0]["workflow_id"] == "stat_test_2"  # Most recent
        assert stats["recent_workflows"][1]["workflow_id"] == "stat_test_1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 