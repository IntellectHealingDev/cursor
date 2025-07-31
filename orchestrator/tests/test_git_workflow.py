"""
Tests for Git workflow implementation.
"""
import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.models.task import Task, TaskStatus, TaskType, TaskComplexity
from src.models.git import (
    PullRequest, PRStatus, GitBranch, BranchType, MergeConflict, 
    MergeConflictType, CodeReviewFinding, CodeReviewSeverity,
    IntegrationState, GitWorkflowConfig
)
from src.agents.code_integration import CodeIntegrationAgent
from src.agents.automated_pr_review import AutomatedPRReviewAgent
from src.tools.git_hooks import GitHookManager, BranchProtectionManager


class TestGitModels:
    """Test Git-related models."""
    
    def test_git_branch_creation(self):
        """Test GitBranch model creation."""
        branch = GitBranch(
            name="feature/test-task",
            branch_type=BranchType.FEATURE,
            base_branch="integration",
            task_id="task-123",
            agent_id="agent-456"
        )
        
        assert branch.name == "feature/test-task"
        assert branch.branch_type == BranchType.FEATURE
        assert branch.base_branch == "integration"
        assert branch.task_id == "task-123"
        assert branch.agent_id == "agent-456"
    
    def test_pull_request_creation(self):
        """Test PullRequest model creation."""
        pr = PullRequest(
            number=1,
            title="Test PR",
            description="Test description",
            source_branch="feature/test",
            target_branch="integration",
            task_id="task-123",
            agent_id="agent-456"
        )
        
        assert pr.number == 1
        assert pr.title == "Test PR"
        assert pr.status == PRStatus.DRAFT
        assert pr.source_branch == "feature/test"
        assert pr.target_branch == "integration"
        assert pr.task_id == "task-123"
        assert pr.agent_id == "agent-456"
    
    def test_merge_conflict_creation(self):
        """Test MergeConflict model creation."""
        conflict = MergeConflict(
            conflict_type=MergeConflictType.SIMPLE,
            files_affected=["test.py"],
            conflict_details={"line": 10}
        )
        
        assert conflict.conflict_type == MergeConflictType.SIMPLE
        assert conflict.files_affected == ["test.py"]
        assert conflict.conflict_details == {"line": 10}
        assert conflict.resolved_at is None
    
    def test_git_workflow_config(self):
        """Test GitWorkflowConfig model."""
        config = GitWorkflowConfig(
            feature_branch_prefix="feature",
            integration_branch="integration",
            main_branch="main",
            require_pr_review=True,
            auto_merge_on_approval=False
        )
        
        assert config.feature_branch_prefix == "feature"
        assert config.integration_branch == "integration"
        assert config.main_branch == "main"
        assert config.require_pr_review is True
        assert config.auto_merge_on_approval is False


class TestCodeIntegrationAgent:
    """Test CodeIntegrationAgent functionality."""
    
    @pytest.fixture
    def agent(self):
        """Create a CodeIntegrationAgent instance."""
        config = GitWorkflowConfig()
        return CodeIntegrationAgent(config)
    
    @pytest.fixture
    def sample_task(self):
        """Create a sample task for testing."""
        return Task(
            id="test-task-123",
            description="Test task description",
            expected_outputs=["test_output"],
            success_criteria=["test passes"],
            task_type=TaskType.CODE_GENERATION,
            complexity=TaskComplexity.MODERATE
        )
    
    @pytest.fixture
    def sample_branch(self):
        """Create a sample GitBranch for testing."""
        return GitBranch(
            name="feature/test-task-123",
            branch_type=BranchType.FEATURE,
            base_branch="integration",
            task_id="test-task-123",
            agent_id="test-agent"
        )
    
    @pytest.fixture
    def sample_pr(self):
        """Create a sample PullRequest for testing."""
        return PullRequest(
            number=1,
            title="Test PR",
            description="Test description",
            source_branch="feature/test-task-123",
            target_branch="integration",
            task_id="test-task-123",
            agent_id="test-agent"
        )
    
    def test_agent_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "code_integration_agent"
        assert "git_workflow_management" in agent.capabilities
        assert "zen" in agent.server_names
        assert "github" in agent.server_names
        assert "hitl" in agent.server_names
    
    @pytest.mark.asyncio
    async def test_create_feature_branch(self, agent, sample_task):
        """Test feature branch creation."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Branch created successfully"
            
            branch = await agent.create_feature_branch(sample_task, "test-agent")
            
            assert branch.name == "code_generation/test-task-123"
            assert branch.branch_type == BranchType.FEATURE
            assert branch.task_id == sample_task.id
            assert branch.agent_id == "test-agent"
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_pull_request(self, agent, sample_task, sample_branch):
        """Test pull request creation."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "PR created successfully"
            
            pr = await agent.create_pull_request(sample_task, sample_branch, "Test changes")
            
            assert pr.title == f"Task {sample_task.id}: {sample_task.description[:50]}..."
            assert pr.source_branch == sample_branch.name
            assert pr.target_branch == agent.config.integration_branch
            assert pr.task_id == sample_task.id
            assert pr.agent_id == sample_branch.agent_id
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_run_pre_integration_checks(self, agent, sample_pr):
        """Test pre-integration checks."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Checks completed"
            
            results = await agent.run_pre_integration_checks(sample_pr)
            
            assert isinstance(results, dict)
            assert "linting" in results
            assert "tests" in results
            assert "security" in results
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_attempt_merge_success(self, agent, sample_pr):
        """Test successful merge attempt."""
        # Mock quality gates to pass
        sample_pr.code_review_passed = True
        sample_pr.security_scan_passed = True
        sample_pr.tests_passed = True
        sample_pr.conflicts_detected = False
        
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Merge successful"
            
            success = await agent.attempt_merge(sample_pr)
            
            assert success is True
            assert sample_pr.status == PRStatus.MERGED
            assert sample_pr.merged_at is not None
    
    @pytest.mark.asyncio
    async def test_attempt_merge_failure(self, agent, sample_pr):
        """Test failed merge attempt."""
        # Mock quality gates to pass
        sample_pr.code_review_passed = True
        sample_pr.security_scan_passed = True
        sample_pr.tests_passed = True
        sample_pr.conflicts_detected = False
        
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Merge failed"
            
            success = await agent.attempt_merge(sample_pr)
            
            assert success is False
            assert sample_pr.status != PRStatus.MERGED
    
    def test_generate_branch_name(self, agent, sample_task):
        """Test branch name generation."""
        branch_name = agent._generate_branch_name(sample_task)
        expected_name = f"{sample_task.task_type.value.lower()}/{sample_task.id.replace(' ', '-').lower()}"
        assert branch_name == expected_name
    
    def test_generate_pr_description(self, agent, sample_task):
        """Test PR description generation."""
        description = agent._generate_pr_description(sample_task, "Test changes")
        
        assert "Task Information" in description
        assert sample_task.id in description
        assert sample_task.description in description
        assert "Test changes" in description
        assert "Quality Checks" in description


class TestAutomatedPRReviewAgent:
    """Test AutomatedPRReviewAgent functionality."""
    
    @pytest.fixture
    def agent(self):
        """Create an AutomatedPRReviewAgent instance."""
        config = GitWorkflowConfig()
        return AutomatedPRReviewAgent(config)
    
    @pytest.fixture
    def sample_pr(self):
        """Create a sample PullRequest for testing."""
        return PullRequest(
            number=1,
            title="Test PR",
            description="Test description",
            source_branch="feature/test",
            target_branch="integration",
            task_id="test-task-123",
            agent_id="test-agent"
        )
    
    def test_agent_initialization(self, agent):
        """Test agent initialization."""
        assert agent.name == "automated_pr_review_agent"
        assert "automated_code_review" in agent.capabilities
        assert "zen" in agent.server_names
        assert "github" in agent.server_names
    
    @pytest.mark.asyncio
    async def test_review_pull_request(self, agent, sample_pr):
        """Test pull request review."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Review completed"
            
            results = await agent.review_pull_request(sample_pr)
            
            assert isinstance(results, dict)
            assert "review_results" in results
            assert "overall_assessment" in results
            assert "decision" in results
            assert "confidence_score" in results
            mock_execute.assert_called()
    
    @pytest.mark.asyncio
    async def test_perform_code_review(self, agent, sample_pr):
        """Test code review performance."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Code review completed"
            
            results = await agent._perform_code_review(sample_pr)
            
            assert isinstance(results, dict)
            assert "findings" in results
            assert "metrics" in results
            assert "passed" in results
            assert "confidence_score" in results
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_perform_security_scan(self, agent, sample_pr):
        """Test security scan performance."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Security scan completed"
            
            results = await agent._perform_security_scan(sample_pr)
            
            assert isinstance(results, dict)
            assert "vulnerabilities" in results
            assert "metrics" in results
            assert "passed" in results
            assert "confidence_score" in results
            mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_perform_test_validation(self, agent, sample_pr):
        """Test test validation performance."""
        with patch.object(agent, 'execute', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = "Test validation completed"
            
            results = await agent._perform_test_validation(sample_pr)
            
            assert isinstance(results, dict)
            assert "test_results" in results
            assert "metrics" in results
            assert "passed" in results
            assert "confidence_score" in results
            mock_execute.assert_called_once()
    
    def test_analyze_review_results(self, agent):
        """Test review results analysis."""
        review_results = {
            "code_review": {"passed": True, "confidence_score": 0.8},
            "security_scan": {"passed": True, "confidence_score": 0.9},
            "test_validation": {"passed": True, "confidence_score": 0.85},
            "conflict_detection": {"conflicts_detected": False, "confidence_score": 0.9},
            "policy_compliance": {"passed": True, "confidence_score": 0.8}
        }
        
        assessment = agent._analyze_review_results(review_results)
        
        assert assessment["overall_passed"] is True
        assert "confidence_score" in assessment
        assert "severity_level" in assessment
        assert "recommendation" in assessment
    
    def test_determine_severity_level(self, agent):
        """Test severity level determination."""
        # Test critical severity
        review_results = {
            "code_review": {"metrics": {"critical_issues": 1}},
            "security_scan": {"metrics": {"critical_vulnerabilities": 0}}
        }
        severity = agent._determine_severity_level(review_results)
        assert severity == "critical"
        
        # Test high severity
        review_results = {
            "code_review": {"metrics": {"critical_issues": 0, "high_issues": 3}},
            "security_scan": {"metrics": {"critical_vulnerabilities": 0, "high_vulnerabilities": 0}}
        }
        severity = agent._determine_severity_level(review_results)
        assert severity == "high"
        
        # Test low severity
        review_results = {
            "code_review": {"metrics": {"critical_issues": 0, "high_issues": 0, "medium_issues": 0}},
            "security_scan": {"metrics": {"critical_vulnerabilities": 0, "high_vulnerabilities": 0}},
            "test_validation": {"passed": True}
        }
        severity = agent._determine_severity_level(review_results)
        assert severity == "low"


class TestGitHookManager:
    """Test GitHookManager functionality."""
    
    @pytest.fixture
    def manager(self):
        """Create a GitHookManager instance."""
        config = GitWorkflowConfig()
        return GitHookManager(config)
    
    @pytest.fixture
    def temp_repo_path(self, tmp_path):
        """Create a temporary repository path."""
        repo_path = tmp_path / "test_repo"
        repo_path.mkdir()
        (repo_path / ".git").mkdir()
        (repo_path / ".git" / "hooks").mkdir()
        return str(repo_path)
    
    def test_manager_initialization(self, manager):
        """Test manager initialization."""
        assert manager.config is not None
        assert manager.protected_branches == ["main", "integration"]
    
    def test_install_hooks(self, manager, temp_repo_path):
        """Test hook installation."""
        success = manager.install_hooks(temp_repo_path)
        assert success is True
        
        # Check that hooks were created
        hooks_dir = f"{temp_repo_path}/.git/hooks"
        assert (f"{hooks_dir}/pre-commit").exists()
        assert (f"{hooks_dir}/pre-push").exists()
        assert (f"{hooks_dir}/commit-msg").exists()
    
    def test_validate_commit_message_valid(self, manager):
        """Test valid commit message validation."""
        valid_message = "feat(auth): add user authentication"
        result = manager.validate_commit_message(valid_message)
        assert result["passed"] is True
    
    def test_validate_commit_message_invalid(self, manager):
        """Test invalid commit message validation."""
        invalid_message = "Added authentication"
        result = manager.validate_commit_message(invalid_message)
        assert result["passed"] is False
        assert "error" in result
    
    def test_validate_commit_message_too_long(self, manager):
        """Test commit message length validation."""
        long_message = "feat(auth): " + "a" * 100
        result = manager.validate_commit_message(long_message)
        assert result["passed"] is False
        assert "warning" in result
    
    def test_check_large_files(self, manager, temp_repo_path):
        """Test large file detection."""
        # Create a small file
        small_file = f"{temp_repo_path}/small.txt"
        with open(small_file, "w") as f:
            f.write("small content")
        
        result = manager.check_large_files(temp_repo_path, max_size_mb=1)
        assert result["passed"] is True
        assert len(result["large_files"]) == 0


class TestBranchProtectionManager:
    """Test BranchProtectionManager functionality."""
    
    @pytest.fixture
    def manager(self):
        """Create a BranchProtectionManager instance."""
        config = GitWorkflowConfig()
        return BranchProtectionManager(config)
    
    def test_manager_initialization(self, manager):
        """Test manager initialization."""
        assert manager.config is not None
    
    def test_enforce_branch_protection_protected(self, manager, tmp_path):
        """Test branch protection enforcement for protected branches."""
        repo_path = str(tmp_path)
        
        # Test main branch
        result = manager.enforce_branch_protection(repo_path, "main")
        assert result is False
        
        # Test integration branch
        result = manager.enforce_branch_protection(repo_path, "integration")
        assert result is False
    
    def test_enforce_branch_protection_unprotected(self, manager, tmp_path):
        """Test branch protection enforcement for unprotected branches."""
        repo_path = str(tmp_path)
        
        result = manager.enforce_branch_protection(repo_path, "feature/test")
        assert result is True
    
    def test_validate_branch_name_valid(self, manager):
        """Test valid branch name validation."""
        valid_names = [
            "feature/test-task",
            "bugfix/issue-123",
            "hotfix/critical-fix",
            "release/v1.0.0"
        ]
        
        for name in valid_names:
            result = manager.validate_branch_name(name)
            assert result["passed"] is True
    
    def test_validate_branch_name_invalid(self, manager):
        """Test invalid branch name validation."""
        invalid_names = [
            "",  # Empty
            "a" * 300,  # Too long
            "feature/test..branch",  # Invalid chars
            "main",  # Reserved
            "HEAD"  # Reserved
        ]
        
        for name in invalid_names:
            result = manager.validate_branch_name(name)
            assert result["passed"] is False
    
    def test_validate_branch_name_warning(self, manager):
        """Test branch name validation with warnings."""
        result = manager.validate_branch_name("test-branch")
        assert result["passed"] is False
        assert "warning" in result


class TestGitWorkflowIntegration:
    """Integration tests for Git workflow components."""
    
    @pytest.fixture
    def config(self):
        """Create a GitWorkflowConfig for testing."""
        return GitWorkflowConfig(
            feature_branch_prefix="feature",
            integration_branch="integration",
            main_branch="main",
            require_pr_review=True,
            auto_merge_on_approval=False
        )
    
    @pytest.fixture
    def sample_task(self):
        """Create a sample task for testing."""
        return Task(
            id="integration-test-task",
            description="Integration test task",
            expected_outputs=["test output"],
            success_criteria=["test passes"],
            task_type=TaskType.CODE_GENERATION,
            complexity=TaskComplexity.MODERATE
        )
    
    @pytest.mark.asyncio
    async def test_end_to_end_workflow(self, config, sample_task):
        """Test end-to-end Git workflow."""
        # Create agents
        integration_agent = CodeIntegrationAgent(config)
        review_agent = AutomatedPRReviewAgent(config)
        
        # Mock the execute methods
        with patch.object(integration_agent, 'execute', new_callable=AsyncMock) as mock_integration_execute, \
             patch.object(review_agent, 'execute', new_callable=AsyncMock) as mock_review_execute:
            
            mock_integration_execute.return_value = "Success"
            mock_review_execute.return_value = "Review completed"
            
            # Test feature branch creation
            branch = await integration_agent.create_feature_branch(sample_task, "test-agent")
            assert branch.name == "code_generation/integration-test-task"
            assert branch.task_id == sample_task.id
            
            # Test PR creation
            pr = await integration_agent.create_pull_request(sample_task, branch, "Test changes")
            assert pr.source_branch == branch.name
            assert pr.target_branch == config.integration_branch
            
            # Test PR review
            review_results = await review_agent.review_pull_request(pr)
            assert "review_results" in review_results
            assert "overall_assessment" in review_results
            
            # Verify that agents were called
            assert mock_integration_execute.call_count >= 2
            assert mock_review_execute.call_count >= 1
    
    def test_workflow_config_consistency(self, config):
        """Test workflow configuration consistency."""
        # Test that protected branches are properly configured
        assert config.main_branch in ["main", "master"]
        assert config.integration_branch == "integration"
        
        # Test that quality gates are properly set
        assert isinstance(config.require_tests_passing, bool)
        assert isinstance(config.require_code_review, bool)
        assert isinstance(config.require_security_scan, bool)
        
        # Test that timeout values are reasonable
        assert config.hitl_timeout_minutes > 0
        assert config.integration_timeout_minutes > 0
        assert config.max_concurrent_integrations > 0


if __name__ == "__main__":
    pytest.main([__file__]) 