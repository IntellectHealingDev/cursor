"""
Verification Orchestrator implementation.

This orchestrator coordinates the entire verification process, including
test quality evaluation, code review, and QA workflow execution.
"""

from typing import Dict, List, Optional, Union
from dataclasses import dataclass
from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from ..agents.test_quality_critic import TestQualityCriticAgent, TestQualityReport
from ..agents.code_reviewer import CodeReviewerAgent, CodeReviewReport
from .qa_workflow import QAWorkflow, QAResult

@dataclass
class VerificationResult:
    """Comprehensive results from the verification process."""
    passed: bool
    qa_result: QAResult
    code_review_report: CodeReviewReport
    requires_human_review: bool
    issues: List[str]
    recommendations: List[str]

class VerificationOrchestrator(Orchestrator):
    """
    Orchestrates the complete verification process for code changes.
    
    This orchestrator:
    1. Coordinates test quality evaluation
    2. Manages code review process
    3. Executes QA workflows
    4. Aggregates results and determines if human review is needed
    """

    def __init__(self):
        super().__init__(
            name="verification_orchestrator",
            instruction="""You are a Verification Orchestrator responsible for coordinating
            the complete verification process for code changes. You ensure code quality,
            security, and proper testing through multiple specialized agents and workflows.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        self.test_quality_critic = TestQualityCriticAgent()
        self.code_reviewer = CodeReviewerAgent()
        self.qa_workflow = QAWorkflow()

    async def verify_changes(
        self,
        code_changes: Dict[str, str],  # file_path -> code content
        test_changes: Dict[str, str],  # file_path -> test content
        context: Dict[str, str]
    ) -> VerificationResult:
        """
        Verify a set of code and test changes.
        
        Args:
            code_changes: Dict mapping file paths to their new content
            test_changes: Dict mapping test file paths to their new content
            context: Additional context about the changes
            
        Returns:
            VerificationResult containing all verification results
        """
        all_issues = []
        all_recommendations = []
        requires_human_review = False

        # Step 1: Code Review
        code_review_results = {}
        for file_path, code in code_changes.items():
            review_report = await self.code_reviewer.review_code(
                code=code,
                file_path=file_path,
                context=context
            )
            code_review_results[file_path] = review_report

            # Collect issues and recommendations
            all_issues.extend([str(issue) for issue in review_report.issues])
            all_recommendations.extend(review_report.recommendations)
            requires_human_review = requires_human_review or review_report.requires_human_review

        # Step 2: QA Workflow
        qa_results = {}
        for code_path, code in code_changes.items():
            # Find corresponding test file
            test_file = self._find_test_file(code_path, test_changes)
            if test_file:
                qa_result = await self.qa_workflow.execute_qa_workflow(
                    code=code,
                    tests=test_changes[test_file],
                    task_context={
                        **context,
                        "file_path": code_path,
                        "test_path": test_file
                    }
                )
                qa_results[code_path] = qa_result

                # Collect issues and recommendations
                all_issues.extend(qa_result.static_analysis_issues)
                if qa_result.test_quality_report:
                    all_issues.extend(qa_result.test_quality_report.issues)
                    all_recommendations.extend(qa_result.test_quality_report.recommendations)
                    requires_human_review = (
                        requires_human_review or
                        qa_result.test_quality_report.requires_human_review
                    )

        # Aggregate code review results
        aggregated_review = self._aggregate_code_reviews(list(code_review_results.values()))

        # Aggregate QA results
        aggregated_qa = self._aggregate_qa_results(list(qa_results.values()))

        # Final verification result
        passed = (
            aggregated_review.quality_score >= 0.8 and
            aggregated_review.security_score >= 0.9 and
            aggregated_qa.passed
        )

        return VerificationResult(
            passed=passed,
            qa_result=aggregated_qa,
            code_review_report=aggregated_review,
            requires_human_review=requires_human_review,
            issues=list(set(all_issues)),  # Remove duplicates
            recommendations=list(set(all_recommendations))  # Remove duplicates
        )

    async def verify_pull_request(
        self,
        pr_number: int,
        repository: str
    ) -> VerificationResult:
        """
        Verify a GitHub pull request.
        
        Args:
            pr_number: The PR number to verify
            repository: The repository in owner/repo format
            
        Returns:
            VerificationResult for the entire PR
        """
        # Fetch PR details
        pr_details = await self.run_tool(
            "github",
            "get_pull_request",
            {
                "repository": repository,
                "pr_number": pr_number
            }
        )

        # Collect code and test changes
        code_changes = {}
        test_changes = {}
        
        for file_change in pr_details["changed_files"]:
            file_content = await self.run_tool(
                "github",
                "get_file_content",
                {
                    "repository": repository,
                    "path": file_change["path"],
                    "ref": pr_details["head_sha"]
                }
            )

            if self._is_test_file(file_change["path"]):
                test_changes[file_change["path"]] = file_content["content"]
            else:
                code_changes[file_change["path"]] = file_content["content"]

        # Verify the changes
        return await self.verify_changes(
            code_changes=code_changes,
            test_changes=test_changes,
            context={
                "pr_number": pr_number,
                "repository": repository,
                "author": pr_details["author"],
                "title": pr_details["title"],
                "description": pr_details["body"]
            }
        )

    def _find_test_file(self, code_path: str, test_files: Dict[str, str]) -> Optional[str]:
        """Find the corresponding test file for a given code file."""
        # Simple matching logic - in practice, use more sophisticated matching
        base_name = code_path.split("/")[-1].replace(".py", "")
        test_pattern = f"test_{base_name}.py"
        
        for test_path in test_files:
            if test_pattern in test_path:
                return test_path
        return None

    def _is_test_file(self, file_path: str) -> bool:
        """Determine if a file is a test file."""
        return (
            file_path.startswith("test_") or
            file_path.endswith("_test.py") or
            "/tests/" in file_path
        )

    def _aggregate_code_reviews(
        self,
        reviews: List[CodeReviewReport]
    ) -> CodeReviewReport:
        """Aggregate multiple code review reports into one."""
        all_issues = []
        all_recommendations = []
        quality_scores = []
        security_scores = []
        maintainability_scores = []
        requires_human_review = False

        for review in reviews:
            all_issues.extend(review.issues)
            all_recommendations.extend(review.recommendations)
            quality_scores.append(review.quality_score)
            security_scores.append(review.security_score)
            maintainability_scores.append(review.maintainability_score)
            requires_human_review = requires_human_review or review.requires_human_review

        return CodeReviewReport(
            issues=all_issues,
            quality_score=sum(quality_scores) / len(quality_scores) if quality_scores else 0,
            security_score=sum(security_scores) / len(security_scores) if security_scores else 0,
            maintainability_score=(
                sum(maintainability_scores) / len(maintainability_scores)
                if maintainability_scores else 0
            ),
            requires_human_review=requires_human_review,
            recommendations=list(set(all_recommendations))
        )

    def _aggregate_qa_results(self, results: List[QAResult]) -> QAResult:
        """Aggregate multiple QA results into one."""
        all_issues = []
        all_test_results = {}
        all_coherence_results = {}
        passed = True

        for result in results:
            passed = passed and result.passed
            if result.test_quality_report:
                all_issues.extend(result.test_quality_report.issues)
            all_issues.extend(result.static_analysis_issues)
            all_test_results.update(result.test_execution_results)
            all_coherence_results.update(result.coherence_test_results)

        return QAResult(
            passed=passed,
            test_quality_report=None,  # Individual reports are too specific to aggregate
            static_analysis_issues=list(set(all_issues)),
            test_execution_results=all_test_results,
            coherence_test_results=all_coherence_results
        )