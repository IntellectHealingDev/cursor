"""
Code Reviewer Agent implementation.

This agent is responsible for performing automated code reviews using
static analysis, best practices checking, and security scanning.
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from pydantic import BaseModel

class CodeReviewIssue(BaseModel):
    """Represents a single issue found during code review."""
    severity: str  # 'critical', 'high', 'medium', 'low'
    category: str  # 'security', 'quality', 'style', 'performance'
    description: str
    file_path: str
    line_number: Optional[int]
    suggested_fix: Optional[str]

class CodeReviewReport(BaseModel):
    """Comprehensive code review report."""
    issues: List[CodeReviewIssue]
    quality_score: float
    security_score: float
    maintainability_score: float
    requires_human_review: bool
    recommendations: List[str]

class CodeReviewerAgent(Agent):
    """Agent responsible for performing automated code reviews."""

    def __init__(self, name: str = "code_reviewer"):
        super().__init__(
            name=name,
            instruction="""You are a Code Reviewer Agent responsible for performing thorough
            code reviews. You analyze code quality, security, maintainability, and adherence
            to best practices. You provide detailed feedback and actionable recommendations.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        self.quality_threshold = 0.8  # 80% minimum quality score
        self.security_threshold = 0.9  # 90% minimum security score

    async def review_code(
        self,
        code: str,
        file_path: str,
        context: Dict[str, str]
    ) -> CodeReviewReport:
        """
        Perform a comprehensive code review.
        
        Args:
            code: The code to review
            file_path: Path to the file being reviewed
            context: Additional context about the code
            
        Returns:
            CodeReviewReport containing review results
        """
        # Run static analysis using Zen's codereview tool
        code_review_result = await self.run_tool(
            "zen",
            "codereview",
            {
                "code": code,
                "context": context,
                "include_security": True,
                "include_style": True
            }
        )

        # Run security scan
        security_result = await self.run_tool(
            "zen",
            "secaudit",
            {
                "code": code,
                "context": context
            }
        )

        # Analyze maintainability
        maintainability_result = await self.run_tool(
            "zen",
            "analyze",
            {
                "code": code,
                "metrics": ["maintainability"],
                "context": context
            }
        )

        # Compile issues
        issues = []

        # Add quality issues
        for issue in code_review_result["quality_issues"]:
            issues.append(
                CodeReviewIssue(
                    severity="high" if issue["is_critical"] else "medium",
                    category="quality",
                    description=issue["description"],
                    file_path=file_path,
                    line_number=issue.get("line_number"),
                    suggested_fix=issue.get("suggestion")
                )
            )

        # Add security issues
        for vuln in security_result["vulnerabilities"]:
            issues.append(
                CodeReviewIssue(
                    severity="critical" if vuln["is_critical"] else "high",
                    category="security",
                    description=vuln["description"],
                    file_path=file_path,
                    line_number=vuln.get("line_number"),
                    suggested_fix=vuln.get("remediation")
                )
            )

        # Add style issues
        for style_issue in code_review_result["style_issues"]:
            issues.append(
                CodeReviewIssue(
                    severity="low",
                    category="style",
                    description=style_issue["description"],
                    file_path=file_path,
                    line_number=style_issue.get("line_number"),
                    suggested_fix=style_issue.get("fix")
                )
            )

        # Calculate scores
        quality_score = code_review_result["quality_score"]
        security_score = security_result["security_score"]
        maintainability_score = maintainability_result["maintainability_score"]

        # Generate recommendations
        recommendations = []
        if quality_score < self.quality_threshold:
            recommendations.extend(code_review_result["quality_recommendations"])
        if security_score < self.security_threshold:
            recommendations.extend(security_result["security_recommendations"])
        if maintainability_score < 0.7:
            recommendations.extend(maintainability_result["recommendations"])

        # Determine if human review is needed
        requires_human_review = (
            security_score < self.security_threshold or
            len([i for i in issues if i.severity in ("critical", "high")]) > 0 or
            quality_score < 0.6  # Severely low quality
        )

        return CodeReviewReport(
            issues=issues,
            quality_score=quality_score,
            security_score=security_score,
            maintainability_score=maintainability_score,
            requires_human_review=requires_human_review,
            recommendations=recommendations
        )

    async def review_pull_request(
        self,
        pr_number: int,
        repository: str
    ) -> CodeReviewReport:
        """
        Review a GitHub pull request.
        
        Args:
            pr_number: The PR number to review
            repository: The repository in owner/repo format
            
        Returns:
            CodeReviewReport for the entire PR
        """
        # Fetch PR details using GitHub MCP server
        pr_details = await self.run_tool(
            "github",
            "get_pull_request",
            {
                "repository": repository,
                "pr_number": pr_number
            }
        )

        all_issues = []
        quality_scores = []
        security_scores = []
        maintainability_scores = []
        all_recommendations = []

        # Review each changed file
        for file_change in pr_details["changed_files"]:
            # Get file content
            file_content = await self.run_tool(
                "github",
                "get_file_content",
                {
                    "repository": repository,
                    "path": file_change["path"],
                    "ref": pr_details["head_sha"]
                }
            )

            # Review the file
            review_result = await self.review_code(
                code=file_content["content"],
                file_path=file_change["path"],
                context={
                    "pr_number": pr_number,
                    "repository": repository,
                    "change_type": file_change["status"]
                }
            )

            all_issues.extend(review_result.issues)
            quality_scores.append(review_result.quality_score)
            security_scores.append(review_result.security_score)
            maintainability_scores.append(review_result.maintainability_score)
            all_recommendations.extend(review_result.recommendations)

        # Calculate average scores
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
        avg_security = sum(security_scores) / len(security_scores) if security_scores else 0
        avg_maintainability = (
            sum(maintainability_scores) / len(maintainability_scores)
            if maintainability_scores else 0
        )

        # Determine if human review is needed
        requires_human_review = (
            avg_security < self.security_threshold or
            len([i for i in all_issues if i.severity in ("critical", "high")]) > 0 or
            avg_quality < 0.6
        )

        return CodeReviewReport(
            issues=all_issues,
            quality_score=avg_quality,
            security_score=avg_security,
            maintainability_score=avg_maintainability,
            requires_human_review=requires_human_review,
            recommendations=list(set(all_recommendations))  # Remove duplicates
        )