"""
Git Workflow Orchestration for managing the complete Git workflow process.
"""
import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..models.git import (
    PullRequest, PRStatus, GitBranch, BranchType, IntegrationState,
    GitWorkflowConfig, MergeConflict
)
from ..agents.code_integration import CodeIntegrationAgent
from ..agents.automated_pr_review import AutomatedPRReviewAgent


@activity.defn
async def create_feature_branch_activity(task: Task, agent_id: str, config: GitWorkflowConfig) -> GitBranch:
    """Activity to create a feature branch for a development task."""
    try:
        integration_agent = CodeIntegrationAgent(config)
        branch = await integration_agent.create_feature_branch(task, agent_id)
        logger.info(f"Created feature branch {branch.name} for task {task.id}")
        return branch
    except Exception as e:
        logger.error(f"Failed to create feature branch for task {task.id}: {e}")
        raise


@activity.defn
async def create_pull_request_activity(task: Task, branch: GitBranch, 
                                     changes_summary: str, config: GitWorkflowConfig) -> PullRequest:
    """Activity to create a pull request for completed development work."""
    try:
        integration_agent = CodeIntegrationAgent(config)
        pr = await integration_agent.create_pull_request(task, branch, changes_summary)
        logger.info(f"Created PR #{pr.number} for task {task.id}")
        return pr
    except Exception as e:
        logger.error(f"Failed to create PR for task {task.id}: {e}")
        raise


@activity.defn
async def review_pull_request_activity(pr: PullRequest, config: GitWorkflowConfig) -> Dict[str, Any]:
    """Activity to perform automated review of a pull request."""
    try:
        review_agent = AutomatedPRReviewAgent(config)
        review_results = await review_agent.review_pull_request(pr)
        logger.info(f"Completed review for PR #{pr.number}")
        return review_results
    except Exception as e:
        logger.error(f"Failed to review PR #{pr.number}: {e}")
        raise


@activity.defn
async def run_pre_integration_checks_activity(pr: PullRequest, config: GitWorkflowConfig) -> Dict[str, Any]:
    """Activity to run pre-integration quality checks."""
    try:
        integration_agent = CodeIntegrationAgent(config)
        check_results = await integration_agent.run_pre_integration_checks(pr)
        logger.info(f"Completed pre-integration checks for PR #{pr.number}")
        return check_results
    except Exception as e:
        logger.error(f"Failed to run pre-integration checks for PR #{pr.number}: {e}")
        raise


@activity.defn
async def attempt_merge_activity(pr: PullRequest, config: GitWorkflowConfig) -> bool:
    """Activity to attempt merging a pull request."""
    try:
        integration_agent = CodeIntegrationAgent(config)
        success = await integration_agent.attempt_merge(pr)
        logger.info(f"Merge attempt for PR #{pr.number}: {'successful' if success else 'failed'}")
        return success
    except Exception as e:
        logger.error(f"Error during merge attempt for PR #{pr.number}: {e}")
        raise


@activity.defn
async def run_post_integration_checks_activity(pr: PullRequest, config: GitWorkflowConfig) -> bool:
    """Activity to run post-integration checks after successful merge."""
    try:
        integration_agent = CodeIntegrationAgent(config)
        success = await integration_agent.run_post_integration_checks(pr)
        logger.info(f"Post-integration checks for PR #{pr.number}: {'passed' if success else 'failed'}")
        return success
    except Exception as e:
        logger.error(f"Error during post-integration checks for PR #{pr.number}: {e}")
        raise


@activity.defn
async def handle_merge_conflicts_activity(pr: PullRequest, conflicts: List[MergeConflict], 
                                        config: GitWorkflowConfig) -> bool:
    """Activity to handle merge conflicts."""
    try:
        integration_agent = CodeIntegrationAgent(config)
        
        # Attempt automatic resolution
        if config.auto_resolve_simple_conflicts:
            resolution_success = await integration_agent._attempt_conflict_resolution(pr)
            if resolution_success:
                logger.info(f"Automatically resolved conflicts for PR #{pr.number}")
                return True
        
        # Escalate to HITL if automatic resolution failed
        await integration_agent._escalate_conflict_to_hitl(pr)
        logger.info(f"Escalated conflicts for PR #{pr.number} to HITL")
        return False
        
    except Exception as e:
        logger.error(f"Error handling merge conflicts for PR #{pr.number}: {e}")
        raise


@workflow.defn
class GitWorkflowOrchestrator:
    """
    Workflow orchestrator for managing the complete Git workflow process.
    
    This workflow manages:
    1. Feature branch creation
    2. Pull request creation and management
    3. Automated review and quality checks
    4. Merge conflict resolution
    5. Integration and post-integration validation
    """
    
    def __init__(self):
        self.config = GitWorkflowConfig()
        self.integration_state = IntegrationState()
        
    @workflow.run
    async def run(self, task: Task, agent_id: str, changes_summary: str) -> Dict[str, Any]:
        """Main workflow execution."""
        try:
            logger.info(f"Starting Git workflow for task {task.id}")
            
            # Step 1: Create feature branch
            branch = await workflow.execute_activity(
                create_feature_branch_activity,
                task,
                agent_id,
                self.config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=3)
            )
            
            # Step 2: Create pull request
            pr = await workflow.execute_activity(
                create_pull_request_activity,
                task,
                branch,
                changes_summary,
                self.config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=3)
            )
            
            # Step 3: Perform automated review
            review_results = await workflow.execute_activity(
                review_pull_request_activity,
                pr,
                self.config,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Step 4: Run pre-integration checks
            check_results = await workflow.execute_activity(
                run_pre_integration_checks_activity,
                pr,
                self.config,
                start_to_close_timeout=timedelta(minutes=15),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Step 5: Check if PR meets quality gates
            if not self._meets_quality_gates(pr, review_results, check_results):
                logger.warning(f"PR #{pr.number} does not meet quality gates")
                return {
                    "status": "quality_gates_failed",
                    "pr": pr,
                    "review_results": review_results,
                    "check_results": check_results
                }
            
            # Step 6: Attempt merge
            merge_success = await workflow.execute_activity(
                attempt_merge_activity,
                pr,
                self.config,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            if not merge_success:
                # Handle merge conflicts
                conflicts = self._extract_conflicts(pr)
                if conflicts:
                    conflict_resolved = await workflow.execute_activity(
                        handle_merge_conflicts_activity,
                        pr,
                        conflicts,
                        self.config,
                        start_to_close_timeout=timedelta(minutes=30),
                        retry_policy=RetryPolicy(maximum_attempts=1)
                    )
                    
                    if not conflict_resolved:
                        logger.warning(f"Merge conflicts not resolved for PR #{pr.number}")
                        return {
                            "status": "conflicts_unresolved",
                            "pr": pr,
                            "conflicts": conflicts
                        }
                    
                    # Retry merge after conflict resolution
                    merge_success = await workflow.execute_activity(
                        attempt_merge_activity,
                        pr,
                        self.config,
                        start_to_close_timeout=timedelta(minutes=10),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                
                if not merge_success:
                    logger.error(f"Failed to merge PR #{pr.number}")
                    return {
                        "status": "merge_failed",
                        "pr": pr
                    }
            
            # Step 7: Run post-integration checks
            post_check_success = await workflow.execute_activity(
                run_post_integration_checks_activity,
                pr,
                self.config,
                start_to_close_timeout=timedelta(minutes=20),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            if not post_check_success:
                logger.error(f"Post-integration checks failed for PR #{pr.number}")
                return {
                    "status": "post_integration_failed",
                    "pr": pr
                }
            
            # Success!
            logger.info(f"Git workflow completed successfully for task {task.id}")
            return {
                "status": "success",
                "pr": pr,
                "review_results": review_results,
                "check_results": check_results,
                "branch": branch
            }
            
        except Exception as e:
            logger.error(f"Git workflow failed for task {task.id}: {e}")
            return {
                "status": "workflow_failed",
                "error": str(e),
                "task_id": task.id
            }

    def _meets_quality_gates(self, pr: PullRequest, review_results: Dict[str, Any], 
                           check_results: Dict[str, Any]) -> bool:
        """Check if PR meets all quality gates."""
        # Check review results
        review_passed = review_results.get("overall_assessment", {}).get("overall_passed", False)
        
        # Check pre-integration checks
        checks_passed = (
            pr.code_review_passed and
            pr.security_scan_passed and
            pr.tests_passed and
            not pr.conflicts_detected
        )
        
        return review_passed and checks_passed

    def _extract_conflicts(self, pr: PullRequest) -> List[MergeConflict]:
        """Extract merge conflicts from PR."""
        # This would extract conflicts from the PR state
        # For now, return empty list
        return []


@workflow.defn
class GitWorkflowManager:
    """
    High-level workflow manager for coordinating multiple Git workflows.
    
    This workflow manages:
    1. Multiple concurrent PR processing
    2. Integration branch management
    3. Conflict resolution coordination
    4. Workflow monitoring and reporting
    """
    
    def __init__(self):
        self.config = GitWorkflowConfig()
        self.integration_state = IntegrationState()
        
    @workflow.run
    async def run(self, tasks: List[Task], agent_ids: List[str], 
                 changes_summaries: List[str]) -> Dict[str, Any]:
        """Main workflow execution for multiple tasks."""
        try:
            logger.info(f"Starting Git workflow manager for {len(tasks)} tasks")
            
            # Validate inputs
            if len(tasks) != len(agent_ids) or len(tasks) != len(changes_summaries):
                raise ValueError("Tasks, agent_ids, and changes_summaries must have the same length")
            
            # Check concurrent integration limit
            if len(tasks) > self.config.max_concurrent_integrations:
                logger.warning(f"Too many concurrent integrations: {len(tasks)} > {self.config.max_concurrent_integrations}")
                return {
                    "status": "too_many_concurrent_integrations",
                    "max_allowed": self.config.max_concurrent_integrations,
                    "requested": len(tasks)
                }
            
            # Create child workflows for each task
            child_workflows = []
            for task, agent_id, changes_summary in zip(tasks, agent_ids, changes_summaries):
                child_workflow = workflow.start_child_workflow(
                    GitWorkflowOrchestrator.run,
                    task,
                    agent_id,
                    changes_summary,
                    id=f"git-workflow-{task.id}",
                    start_to_close_timeout=timedelta(minutes=self.config.integration_timeout_minutes)
                )
                child_workflows.append(child_workflow)
            
            # Wait for all child workflows to complete
            results = await asyncio.gather(*child_workflows, return_exceptions=True)
            
            # Process results
            successful_integrations = []
            failed_integrations = []
            
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    failed_integrations.append({
                        "task_id": tasks[i].id,
                        "error": str(result)
                    })
                elif result.get("status") == "success":
                    successful_integrations.append(result)
                else:
                    failed_integrations.append({
                        "task_id": tasks[i].id,
                        "status": result.get("status"),
                        "details": result
                    })
            
            # Update integration state
            self.integration_state.last_integration_check = datetime.utcnow()
            
            if failed_integrations:
                self.integration_state.integration_status = "warning"
            else:
                self.integration_state.integration_status = "healthy"
            
            logger.info(f"Git workflow manager completed: {len(successful_integrations)} successful, {len(failed_integrations)} failed")
            
            return {
                "status": "completed",
                "successful_integrations": len(successful_integrations),
                "failed_integrations": len(failed_integrations),
                "successful_results": successful_integrations,
                "failed_results": failed_integrations,
                "integration_state": self.integration_state
            }
            
        except Exception as e:
            logger.error(f"Git workflow manager failed: {e}")
            return {
                "status": "workflow_failed",
                "error": str(e)
            }


@workflow.defn
class GitWorkflowMonitor:
    """
    Workflow for monitoring and maintaining Git workflow health.
    
    This workflow:
    1. Monitors active PRs and integration status
    2. Detects and resolves stuck workflows
    3. Maintains integration branch health
    4. Provides workflow metrics and reporting
    """
    
    def __init__(self):
        self.config = GitWorkflowConfig()
        
    @workflow.run
    async def run(self, monitoring_interval_minutes: int = 30) -> Dict[str, Any]:
        """Main monitoring workflow execution."""
        try:
            logger.info("Starting Git workflow monitor")
            
            while True:
                # Monitor active PRs
                active_prs = await self._get_active_pull_requests()
                
                # Check for stuck PRs
                stuck_prs = await self._identify_stuck_prs(active_prs)
                
                # Resolve stuck PRs
                if stuck_prs:
                    await self._resolve_stuck_prs(stuck_prs)
                
                # Check integration branch health
                branch_health = await self._check_integration_branch_health()
                
                # Generate monitoring report
                report = {
                    "timestamp": datetime.utcnow(),
                    "active_prs_count": len(active_prs),
                    "stuck_prs_count": len(stuck_prs),
                    "branch_health": branch_health,
                    "integration_status": "healthy" if not stuck_prs else "warning"
                }
                
                logger.info(f"Monitoring report: {report}")
                
                # Wait for next monitoring cycle
                await asyncio.sleep(monitoring_interval_minutes * 60)
                
        except Exception as e:
            logger.error(f"Git workflow monitor failed: {e}")
            return {
                "status": "monitor_failed",
                "error": str(e)
            }

    async def _get_active_pull_requests(self) -> List[PullRequest]:
        """Get list of active pull requests."""
        # This would query the GitHub API or database
        # For now, return empty list
        return []

    async def _identify_stuck_prs(self, active_prs: List[PullRequest]) -> List[PullRequest]:
        """Identify PRs that are stuck or taking too long."""
        stuck_prs = []
        current_time = datetime.utcnow()
        
        for pr in active_prs:
            # Check if PR has been open too long
            time_open = current_time - pr.created_at
            if time_open.total_seconds() > self.config.integration_timeout_minutes * 60:
                stuck_prs.append(pr)
        
        return stuck_prs

    async def _resolve_stuck_prs(self, stuck_prs: List[PullRequest]) -> None:
        """Resolve stuck PRs by escalating to HITL or taking corrective action."""
        for pr in stuck_prs:
            logger.warning(f"PR #{pr.number} is stuck, escalating to HITL")
            # This would trigger HITL escalation
            # For now, just log the issue

    async def _check_integration_branch_health(self) -> Dict[str, Any]:
        """Check the health of the integration branch."""
        # This would analyze the integration branch
        # For now, return placeholder health status
        return {
            "status": "healthy",
            "last_commit": datetime.utcnow(),
            "conflict_count": 0,
            "test_status": "passing"
        }


# Import timedelta for workflow timeouts
from datetime import timedelta 