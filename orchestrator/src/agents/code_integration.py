"""
Code Integration Agent for managing Git workflow and code integration.
"""
import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.task import Task, TaskStatus
from ..models.git import (
    PullRequest, PRStatus, GitBranch, BranchType, MergeConflict, 
    MergeConflictType, CodeReviewFinding, CodeReviewSeverity,
    IntegrationState, GitWorkflowConfig
)
from .base import BaseDevAgent


class CodeIntegrationAgent(BaseDevAgent):
    """
    Agent responsible for managing code integration workflow.
    
    Handles:
    - Automated PR creation
    - Pre-integration checks (linting, testing, security)
    - Merge conflict detection and resolution
    - Post-integration validation
    - Rollback mechanisms
    """
    
    def __init__(self, config: Optional[GitWorkflowConfig] = None):
        self.config = config or GitWorkflowConfig()
        
        capabilities = [
            "git_workflow_management",
            "pull_request_creation",
            "conflict_resolution",
            "code_review_automation",
            "quality_gate_enforcement",
            "merge_management"
        ]
        
        instruction = """
        You are a Code Integration Agent responsible for managing the Git workflow and code integration process.
        
        Your responsibilities include:
        1. Creating and managing pull requests for completed development tasks
        2. Running pre-integration quality checks (linting, testing, security scans)
        3. Detecting and resolving merge conflicts
        4. Managing the integration branch and ensuring code quality
        5. Coordinating with other agents for code review and approval
        6. Handling rollbacks when integration fails
        
        Always prioritize code quality and system stability over speed.
        Escalate to human operators when automated resolution is not possible or safe.
        """
        
        super().__init__(
            name="code_integration_agent",
            capabilities=capabilities,
            instruction=instruction,
            server_names=["zen", "dockashell", "github", "hitl"]
        )
        
        self.integration_state = IntegrationState()
        self.active_integrations: Dict[str, asyncio.Task] = {}

    async def create_feature_branch(self, task: Task, agent_id: str) -> GitBranch:
        """Create a feature branch for a development task."""
        try:
            # Generate branch name based on task
            branch_name = self._generate_branch_name(task)
            
            # Create branch using GitHub API
            branch_creation_prompt = f"""
            Create a new feature branch for task {task.id}.
            
            Task: {task.description}
            Branch name: {branch_name}
            Base branch: {self.config.integration_branch}
            
            Use the GitHub server to:
            1. Create the new branch from the integration branch
            2. Set up branch protection if needed
            3. Return the branch information
            """
            
            result = await self.execute(branch_creation_prompt, task_id=task.id)
            
            # Parse result and create GitBranch object
            branch = GitBranch(
                name=branch_name,
                branch_type=BranchType.FEATURE,
                base_branch=self.config.integration_branch,
                task_id=task.id,
                agent_id=agent_id
            )
            
            logger.info(f"Created feature branch {branch_name} for task {task.id}")
            return branch
            
        except Exception as e:
            logger.error(f"Failed to create feature branch for task {task.id}: {e}")
            raise

    async def create_pull_request(self, task: Task, branch: GitBranch, 
                                changes_summary: str) -> PullRequest:
        """Create a pull request for completed development work."""
        try:
            # Generate PR title and description
            pr_title = f"Task {task.id}: {task.description[:50]}..."
            pr_description = self._generate_pr_description(task, changes_summary)
            
            # Create PR using GitHub API
            pr_creation_prompt = f"""
            Create a pull request for task {task.id}.
            
            Title: {pr_title}
            Description: {pr_description}
            Source branch: {branch.name}
            Target branch: {self.config.integration_branch}
            
            Use the GitHub server to:
            1. Create the pull request
            2. Set appropriate labels and assignees
            3. Enable required status checks
            4. Return the PR information
            """
            
            result = await self.execute(pr_creation_prompt, task_id=task.id)
            
            # Parse result and create PullRequest object
            pr = PullRequest(
                number=self._extract_pr_number(result),
                title=pr_title,
                description=pr_description,
                status=PRStatus.OPEN,
                source_branch=branch.name,
                target_branch=self.config.integration_branch,
                task_id=task.id,
                agent_id=branch.agent_id
            )
            
            self.integration_state.active_pull_requests.append(pr)
            logger.info(f"Created PR #{pr.number} for task {task.id}")
            return pr
            
        except Exception as e:
            logger.error(f"Failed to create PR for task {task.id}: {e}")
            raise

    async def run_pre_integration_checks(self, pr: PullRequest) -> Dict[str, Any]:
        """Run automated checks on the feature branch before integration."""
        try:
            checks_prompt = f"""
            Run pre-integration quality checks for PR #{pr.number}.
            
            Branch: {pr.source_branch}
            Task: {pr.task_id}
            
            Perform the following checks:
            1. Code linting and formatting
            2. Unit tests execution
            3. Security vulnerability scan
            4. Code review analysis
            
            Use Zen tools for code analysis and DockaShell for test execution.
            Return detailed results for each check.
            """
            
            result = await self.execute(checks_prompt, task_id=pr.task_id)
            
            # Parse results and update PR status
            check_results = self._parse_check_results(result)
            
            pr.linting_results = check_results.get("linting")
            pr.test_results = check_results.get("tests")
            pr.security_results = check_results.get("security")
            
            # Update PR status based on results
            pr.code_review_passed = check_results.get("code_review", {}).get("passed", False)
            pr.security_scan_passed = check_results.get("security", {}).get("passed", False)
            pr.tests_passed = check_results.get("tests", {}).get("passed", False)
            
            logger.info(f"Pre-integration checks completed for PR #{pr.number}")
            return check_results
            
        except Exception as e:
            logger.error(f"Failed to run pre-integration checks for PR #{pr.number}: {e}")
            raise

    async def attempt_merge(self, pr: PullRequest) -> bool:
        """Attempt to merge the pull request into the integration branch."""
        try:
            # Check if PR meets quality gates
            if not self._meets_quality_gates(pr):
                logger.warning(f"PR #{pr.number} does not meet quality gates")
                return False
            
            # Check for merge conflicts
            conflict_check_prompt = f"""
            Check for merge conflicts in PR #{pr.number}.
            
            Source branch: {pr.source_branch}
            Target branch: {pr.target_branch}
            
            Use the GitHub server to:
            1. Check if the PR can be merged cleanly
            2. Identify any merge conflicts
            3. Return conflict details if any
            """
            
            conflict_result = await self.execute(conflict_check_prompt, task_id=pr.task_id)
            
            if self._has_conflicts(conflict_result):
                await self._handle_merge_conflicts(pr, conflict_result)
                return False
            
            # Attempt merge
            merge_prompt = f"""
            Merge PR #{pr.number} into {pr.target_branch}.
            
            PR: {pr.title}
            Source: {pr.source_branch}
            Target: {pr.target_branch}
            
            Use the GitHub server to:
            1. Merge the pull request
            2. Delete the feature branch if merge is successful
            3. Update PR status
            """
            
            merge_result = await self.execute(merge_prompt, task_id=pr.task_id)
            
            if self._merge_successful(merge_result):
                pr.status = PRStatus.MERGED
                pr.merged_at = datetime.utcnow()
                self.integration_state.recent_merges.append(pr)
                self.integration_state.active_pull_requests.remove(pr)
                
                logger.info(f"Successfully merged PR #{pr.number}")
                return True
            else:
                logger.error(f"Failed to merge PR #{pr.number}")
                return False
                
        except Exception as e:
            logger.error(f"Error during merge attempt for PR #{pr.number}: {e}")
            return False

    async def _handle_merge_conflicts(self, pr: PullRequest, conflict_result: str) -> None:
        """Handle merge conflicts in a pull request."""
        try:
            conflicts = self._parse_conflicts(conflict_result)
            
            for conflict in conflicts:
                conflict_obj = MergeConflict(
                    conflict_type=self._determine_conflict_type(conflict),
                    files_affected=conflict.get("files", []),
                    conflict_details=conflict
                )
                
                self.integration_state.conflicts.append(conflict_obj)
                pr.conflicts_detected = True
                pr.status = PRStatus.CONFLICT
            
            # Attempt automatic resolution for simple conflicts
            if self.config.auto_resolve_simple_conflicts:
                await self._attempt_conflict_resolution(pr)
            else:
                # Escalate to HITL
                await self._escalate_conflict_to_hitl(pr)
                
        except Exception as e:
            logger.error(f"Error handling merge conflicts for PR #{pr.number}: {e}")
            raise

    async def _attempt_conflict_resolution(self, pr: PullRequest) -> bool:
        """Attempt to automatically resolve merge conflicts."""
        try:
            resolution_prompt = f"""
            Attempt to automatically resolve merge conflicts in PR #{pr.number}.
            
            PR: {pr.title}
            Conflicts: {[c.files_affected for c in self.integration_state.conflicts if c.resolved_at is None]}
            
            Use Zen's codereview and analyze tools to:
            1. Analyze the conflicting changes
            2. Propose resolutions for simple conflicts
            3. Apply resolutions with high confidence
            4. Return resolution results and confidence scores
            """
            
            result = await self.execute(resolution_prompt, task_id=pr.task_id)
            resolution_results = self._parse_resolution_results(result)
            
            success_count = 0
            for conflict in self.integration_state.conflicts:
                if conflict.resolved_at is None and conflict.conflict_type == MergeConflictType.SIMPLE:
                    resolution = resolution_results.get(conflict.files_affected[0])
                    if resolution and resolution.get("confidence", 0) >= self.config.confidence_threshold_for_auto_resolution:
                        conflict.resolved_at = datetime.utcnow()
                        conflict.resolution_method = "automatic"
                        conflict.confidence_score = resolution.get("confidence")
                        success_count += 1
            
            if success_count > 0:
                logger.info(f"Automatically resolved {success_count} conflicts in PR #{pr.number}")
                return True
            else:
                logger.warning(f"Could not automatically resolve conflicts in PR #{pr.number}")
                await self._escalate_conflict_to_hitl(pr)
                return False
                
        except Exception as e:
            logger.error(f"Error during conflict resolution for PR #{pr.number}: {e}")
            await self._escalate_conflict_to_hitl(pr)
            return False

    async def _escalate_conflict_to_hitl(self, pr: PullRequest) -> None:
        """Escalate merge conflicts to human-in-the-loop."""
        try:
            hitl_prompt = f"""
            Escalate merge conflicts to human operator for PR #{pr.number}.
            
            PR: {pr.title}
            Task: {pr.task_id}
            Conflicts: {[c.files_affected for c in self.integration_state.conflicts if c.resolved_at is None]}
            
            Use the HITL server to:
            1. Create a conflict resolution request
            2. Provide detailed conflict information
            3. Request human intervention
            4. Set appropriate timeout and priority
            """
            
            await self.execute(hitl_prompt, task_id=pr.task_id)
            logger.info(f"Escalated conflicts for PR #{pr.number} to HITL")
            
        except Exception as e:
            logger.error(f"Failed to escalate conflicts for PR #{pr.number}: {e}")
            raise

    async def run_post_integration_checks(self, pr: PullRequest) -> bool:
        """Run post-integration checks after successful merge."""
        try:
            post_check_prompt = f"""
            Run post-integration checks for merged PR #{pr.number}.
            
            PR: {pr.title}
            Target branch: {pr.target_branch}
            
            Perform the following checks:
            1. Integration tests on the merged code
            2. End-to-end tests for critical paths
            3. Performance regression tests
            4. Security validation on merged code
            
            Use DockaShell for test execution and Zen for analysis.
            Return detailed results and overall pass/fail status.
            """
            
            result = await self.execute(post_check_prompt, task_id=pr.task_id)
            check_results = self._parse_post_check_results(result)
            
            if check_results.get("overall_passed", False):
                logger.info(f"Post-integration checks passed for PR #{pr.number}")
                return True
            else:
                logger.error(f"Post-integration checks failed for PR #{pr.number}")
                await self._initiate_rollback(pr)
                return False
                
        except Exception as e:
            logger.error(f"Error during post-integration checks for PR #{pr.number}: {e}")
            await self._initiate_rollback(pr)
            return False

    async def _initiate_rollback(self, pr: PullRequest) -> None:
        """Initiate rollback to last known good state."""
        try:
            rollback_prompt = f"""
            Initiate rollback for failed integration of PR #{pr.number}.
            
            PR: {pr.title}
            Target branch: {pr.target_branch}
            
            Use the GitHub server to:
            1. Revert the merge commit
            2. Restore the integration branch to last known good state
            3. Update PR status to reflect rollback
            4. Notify relevant agents of the rollback
            """
            
            await self.execute(rollback_prompt, task_id=pr.task_id)
            logger.warning(f"Initiated rollback for PR #{pr.number}")
            
        except Exception as e:
            logger.error(f"Failed to initiate rollback for PR #{pr.number}: {e}")
            raise

    def _generate_branch_name(self, task: Task) -> str:
        """Generate a feature branch name based on task information."""
        task_type = task.task_type.value.lower()
        task_id = task.id.replace(" ", "-").lower()
        return f"{task_type}/{task_id}"

    def _generate_pr_description(self, task: Task, changes_summary: str) -> str:
        """Generate a comprehensive PR description."""
        return f"""
## Task Information
- **Task ID**: {task.id}
- **Description**: {task.description}
- **Expected Outputs**: {', '.join(task.expected_outputs)}
- **Success Criteria**: {', '.join(task.success_criteria)}

## Changes Summary
{changes_summary}

## Quality Checks
- [ ] Code review completed
- [ ] Tests passing
- [ ] Security scan passed
- [ ] Linting passed

## Additional Notes
This PR was automatically generated by the Orchestrator AI system.
        """.strip()

    def _extract_pr_number(self, result: str) -> int:
        """Extract PR number from GitHub API response."""
        # This would parse the actual GitHub API response
        # For now, return a placeholder
        return 1

    def _parse_check_results(self, result: str) -> Dict[str, Any]:
        """Parse the results of pre-integration checks."""
        # This would parse the actual check results
        # For now, return placeholder data
        return {
            "linting": {"passed": True, "issues": []},
            "tests": {"passed": True, "coverage": 85.0},
            "security": {"passed": True, "vulnerabilities": []},
            "code_review": {"passed": True, "findings": []}
        }

    def _meets_quality_gates(self, pr: PullRequest) -> bool:
        """Check if PR meets all quality gates."""
        return (
            pr.code_review_passed and
            pr.security_scan_passed and
            pr.tests_passed and
            not pr.conflicts_detected
        )

    def _has_conflicts(self, conflict_result: str) -> bool:
        """Check if merge conflicts were detected."""
        # This would parse the actual conflict check result
        return "conflict" in conflict_result.lower()

    def _parse_conflicts(self, conflict_result: str) -> List[Dict[str, Any]]:
        """Parse conflict information from GitHub API response."""
        # This would parse the actual conflict data
        return []

    def _determine_conflict_type(self, conflict: Dict[str, Any]) -> MergeConflictType:
        """Determine the type of merge conflict."""
        # This would analyze the conflict to determine type
        return MergeConflictType.SIMPLE

    def _parse_resolution_results(self, result: str) -> Dict[str, Any]:
        """Parse conflict resolution results."""
        # This would parse the actual resolution results
        return {}

    def _parse_post_check_results(self, result: str) -> Dict[str, Any]:
        """Parse post-integration check results."""
        # This would parse the actual post-check results
        return {"overall_passed": True}

    def _merge_successful(self, merge_result: str) -> bool:
        """Check if merge was successful."""
        # This would parse the actual merge result
        return "merged" in merge_result.lower() 