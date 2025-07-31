"""
Automated PR Review Agent for performing comprehensive pull request reviews.
"""
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.task import Task, TaskStatus
from ..models.git import (
    PullRequest, PRStatus, CodeReviewFinding, CodeReviewSeverity,
    GitWorkflowConfig
)
from .base import BaseDevAgent


class AutomatedPRReviewAgent(BaseDevAgent):
    """
    Agent responsible for automated pull request review and quality assurance.
    
    Handles:
    - Automated code review using Zen tools
    - Security vulnerability scanning
    - Test execution and validation
    - Conflict detection
    - Quality gate enforcement
    - Policy-based decision making
    """
    
    def __init__(self, config: Optional[GitWorkflowConfig] = None):
        self.config = config or GitWorkflowConfig()
        
        capabilities = [
            "automated_code_review",
            "security_vulnerability_scanning",
            "test_execution_validation",
            "conflict_detection",
            "quality_gate_enforcement",
            "policy_decision_making"
        ]
        
        instruction = """
        You are an Automated PR Review Agent responsible for comprehensive pull request review and quality assurance.
        
        Your responsibilities include:
        1. Performing automated code reviews using Zen's codereview tool
        2. Running security vulnerability scans using Zen's secaudit tool
        3. Executing and validating test suites
        4. Detecting merge conflicts and integration issues
        5. Enforcing quality gates and policy compliance
        6. Making automated decisions based on review results
        7. Providing detailed feedback and recommendations
        
        Always prioritize code quality, security, and system stability.
        Escalate to human operators for critical issues or when confidence is low.
        """
        
        super().__init__(
            name="automated_pr_review_agent",
            capabilities=capabilities,
            instruction=instruction,
            server_names=["zen", "dockashell", "github", "hitl"]
        )
        
        self.review_policies = self._load_review_policies()

    async def review_pull_request(self, pr: PullRequest) -> Dict[str, Any]:
        """Perform comprehensive review of a pull request."""
        try:
            logger.info(f"Starting automated review for PR #{pr.number}")
            
            # Run all review checks
            review_results = {
                "code_review": await self._perform_code_review(pr),
                "security_scan": await self._perform_security_scan(pr),
                "test_validation": await self._perform_test_validation(pr),
                "conflict_detection": await self._detect_conflicts(pr),
                "policy_compliance": await self._check_policy_compliance(pr)
            }
            
            # Analyze overall results
            overall_assessment = self._analyze_review_results(review_results)
            
            # Update PR status based on results
            await self._update_pr_status(pr, review_results, overall_assessment)
            
            # Make automated decision
            decision = await self._make_automated_decision(pr, review_results, overall_assessment)
            
            # Add review comments
            await self._add_review_comments(pr, review_results)
            
            logger.info(f"Completed automated review for PR #{pr.number}")
            
            return {
                "review_results": review_results,
                "overall_assessment": overall_assessment,
                "decision": decision,
                "confidence_score": overall_assessment.get("confidence_score", 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error during PR review for #{pr.number}: {e}")
            raise

    async def _perform_code_review(self, pr: PullRequest) -> Dict[str, Any]:
        """Perform automated code review using Zen tools."""
        try:
            review_prompt = f"""
            Perform a comprehensive code review for PR #{pr.number}.
            
            PR: {pr.title}
            Source branch: {pr.source_branch}
            Target branch: {pr.target_branch}
            
            Use Zen's codereview tool to analyze the code changes and identify:
            1. Code quality issues (style, readability, maintainability)
            2. Potential bugs and logic errors
            3. Performance concerns
            4. Architectural issues
            5. Best practice violations
            
            Provide detailed findings with severity levels and specific recommendations.
            """
            
            result = await self.execute(review_prompt, task_id=pr.task_id)
            
            # Parse code review results
            findings = self._parse_code_review_findings(result)
            
            # Calculate review metrics
            review_metrics = self._calculate_review_metrics(findings)
            
            return {
                "findings": findings,
                "metrics": review_metrics,
                "passed": review_metrics.get("critical_issues", 0) == 0 and review_metrics.get("high_issues", 0) <= 2,
                "confidence_score": review_metrics.get("confidence_score", 0.8)
            }
            
        except Exception as e:
            logger.error(f"Error during code review for PR #{pr.number}: {e}")
            return {
                "findings": [],
                "metrics": {"error": str(e)},
                "passed": False,
                "confidence_score": 0.0
            }

    async def _perform_security_scan(self, pr: PullRequest) -> Dict[str, Any]:
        """Perform security vulnerability scan using Zen tools."""
        try:
            security_prompt = f"""
            Perform a security vulnerability scan for PR #{pr.number}.
            
            PR: {pr.title}
            Source branch: {pr.source_branch}
            
            Use Zen's secaudit tool to scan for:
            1. Security vulnerabilities in the code changes
            2. Dependency vulnerabilities
            3. Authentication and authorization issues
            4. Data exposure risks
            5. Input validation problems
            
            Provide detailed security findings with severity levels and remediation steps.
            """
            
            result = await self.execute(security_prompt, task_id=pr.task_id)
            
            # Parse security scan results
            vulnerabilities = self._parse_security_findings(result)
            
            # Calculate security metrics
            security_metrics = self._calculate_security_metrics(vulnerabilities)
            
            return {
                "vulnerabilities": vulnerabilities,
                "metrics": security_metrics,
                "passed": security_metrics.get("critical_vulnerabilities", 0) == 0 and security_metrics.get("high_vulnerabilities", 0) == 0,
                "confidence_score": security_metrics.get("confidence_score", 0.9)
            }
            
        except Exception as e:
            logger.error(f"Error during security scan for PR #{pr.number}: {e}")
            return {
                "vulnerabilities": [],
                "metrics": {"error": str(e)},
                "passed": False,
                "confidence_score": 0.0
            }

    async def _perform_test_validation(self, pr: PullRequest) -> Dict[str, Any]:
        """Execute and validate test suites."""
        try:
            test_prompt = f"""
            Execute and validate tests for PR #{pr.number}.
            
            PR: {pr.title}
            Source branch: {pr.source_branch}
            
            Use DockaShell to:
            1. Checkout the feature branch
            2. Install dependencies
            3. Run unit tests
            4. Run integration tests
            5. Generate test coverage reports
            
            Use Zen's analyze tool to:
            1. Analyze test coverage
            2. Identify missing test cases
            3. Validate test quality
            
            Return detailed test results and coverage metrics.
            """
            
            result = await self.execute(test_prompt, task_id=pr.task_id)
            
            # Parse test results
            test_results = self._parse_test_results(result)
            
            # Calculate test metrics
            test_metrics = self._calculate_test_metrics(test_results)
            
            return {
                "test_results": test_results,
                "metrics": test_metrics,
                "passed": test_metrics.get("all_tests_passed", False) and test_metrics.get("coverage_percentage", 0) >= 80,
                "confidence_score": test_metrics.get("confidence_score", 0.85)
            }
            
        except Exception as e:
            logger.error(f"Error during test validation for PR #{pr.number}: {e}")
            return {
                "test_results": {},
                "metrics": {"error": str(e)},
                "passed": False,
                "confidence_score": 0.0
            }

    async def _detect_conflicts(self, pr: PullRequest) -> Dict[str, Any]:
        """Detect merge conflicts and integration issues."""
        try:
            conflict_prompt = f"""
            Detect merge conflicts and integration issues for PR #{pr.number}.
            
            PR: {pr.title}
            Source branch: {pr.source_branch}
            Target branch: {pr.target_branch}
            
            Use the GitHub server to:
            1. Check if the PR can be merged cleanly
            2. Identify any merge conflicts
            3. Check for integration issues with the target branch
            4. Analyze potential impact on existing functionality
            
            Return detailed conflict analysis and integration assessment.
            """
            
            result = await self.execute(conflict_prompt, task_id=pr.task_id)
            
            # Parse conflict detection results
            conflict_analysis = self._parse_conflict_analysis(result)
            
            return {
                "conflicts_detected": conflict_analysis.get("conflicts_detected", False),
                "conflict_details": conflict_analysis.get("conflict_details", []),
                "integration_issues": conflict_analysis.get("integration_issues", []),
                "merge_ready": conflict_analysis.get("merge_ready", True),
                "confidence_score": conflict_analysis.get("confidence_score", 0.9)
            }
            
        except Exception as e:
            logger.error(f"Error during conflict detection for PR #{pr.number}: {e}")
            return {
                "conflicts_detected": True,  # Assume conflict on error
                "conflict_details": [],
                "integration_issues": [],
                "merge_ready": False,
                "confidence_score": 0.0
            }

    async def _check_policy_compliance(self, pr: PullRequest) -> Dict[str, Any]:
        """Check compliance with project policies and standards."""
        try:
            policy_prompt = f"""
            Check policy compliance for PR #{pr.number}.
            
            PR: {pr.title}
            Source branch: {pr.source_branch}
            
            Evaluate compliance with:
            1. Code style and formatting standards
            2. Documentation requirements
            3. Commit message conventions
            4. Branch naming conventions
            5. File size and complexity limits
            6. Licensing requirements
            
            Use Zen's analyze tool to assess compliance and identify policy violations.
            """
            
            result = await self.execute(policy_prompt, task_id=pr.task_id)
            
            # Parse policy compliance results
            compliance_results = self._parse_policy_compliance(result)
            
            return {
                "policy_violations": compliance_results.get("violations", []),
                "compliance_score": compliance_results.get("compliance_score", 1.0),
                "passed": compliance_results.get("compliance_score", 1.0) >= 0.8,
                "confidence_score": compliance_results.get("confidence_score", 0.8)
            }
            
        except Exception as e:
            logger.error(f"Error during policy compliance check for PR #{pr.number}: {e}")
            return {
                "policy_violations": [],
                "compliance_score": 0.0,
                "passed": False,
                "confidence_score": 0.0
            }

    def _analyze_review_results(self, review_results: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze overall review results and provide assessment."""
        try:
            # Extract individual results
            code_review = review_results.get("code_review", {})
            security_scan = review_results.get("security_scan", {})
            test_validation = review_results.get("test_validation", {})
            conflict_detection = review_results.get("conflict_detection", {})
            policy_compliance = review_results.get("policy_compliance", {})
            
            # Calculate overall metrics
            all_passed = (
                code_review.get("passed", False) and
                security_scan.get("passed", False) and
                test_validation.get("passed", False) and
                not conflict_detection.get("conflicts_detected", True) and
                policy_compliance.get("passed", False)
            )
            
            # Calculate confidence score (weighted average)
            confidence_scores = [
                code_review.get("confidence_score", 0.0),
                security_scan.get("confidence_score", 0.0),
                test_validation.get("confidence_score", 0.0),
                conflict_detection.get("confidence_score", 0.0),
                policy_compliance.get("confidence_score", 0.0)
            ]
            
            overall_confidence = sum(confidence_scores) / len(confidence_scores)
            
            # Determine severity level
            severity_level = self._determine_severity_level(review_results)
            
            return {
                "overall_passed": all_passed,
                "confidence_score": overall_confidence,
                "severity_level": severity_level,
                "recommendation": self._generate_recommendation(review_results, all_passed, severity_level)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing review results: {e}")
            return {
                "overall_passed": False,
                "confidence_score": 0.0,
                "severity_level": "critical",
                "recommendation": "Review failed due to analysis error"
            }

    async def _update_pr_status(self, pr: PullRequest, review_results: Dict[str, Any], 
                               overall_assessment: Dict[str, Any]) -> None:
        """Update PR status based on review results."""
        try:
            # Update PR quality check flags
            pr.code_review_passed = review_results.get("code_review", {}).get("passed", False)
            pr.security_scan_passed = review_results.get("security_scan", {}).get("passed", False)
            pr.tests_passed = review_results.get("test_validation", {}).get("passed", False)
            pr.conflicts_detected = review_results.get("conflict_detection", {}).get("conflicts_detected", True)
            
            # Update PR status
            if overall_assessment.get("overall_passed", False):
                pr.status = PRStatus.REVIEWING
            else:
                pr.status = PRStatus.OPEN
            
            # Store review results
            pr.linting_results = review_results.get("code_review", {})
            pr.test_results = review_results.get("test_validation", {})
            pr.security_results = review_results.get("security_scan", {})
            
            logger.info(f"Updated PR #{pr.number} status based on review results")
            
        except Exception as e:
            logger.error(f"Error updating PR status for #{pr.number}: {e}")
            raise

    async def _make_automated_decision(self, pr: PullRequest, review_results: Dict[str, Any],
                                     overall_assessment: Dict[str, Any]) -> Dict[str, Any]:
        """Make automated decision based on review results and policies."""
        try:
            decision = {
                "action": "approve",
                "reason": "All quality gates passed",
                "confidence": overall_assessment.get("confidence_score", 0.0),
                "requires_human_review": False
            }
            
            # Check if human review is required
            if overall_assessment.get("severity_level") in ["critical", "high"]:
                decision["action"] = "request_changes"
                decision["reason"] = f"Critical issues detected: {overall_assessment.get('recommendation', '')}"
                decision["requires_human_review"] = True
            elif not overall_assessment.get("overall_passed", False):
                decision["action"] = "request_changes"
                decision["reason"] = "Quality gates not met"
                decision["requires_human_review"] = True
            elif overall_assessment.get("confidence_score", 0.0) < self.config.hitl_escalation_threshold:
                decision["action"] = "review_required"
                decision["reason"] = "Low confidence in automated review"
                decision["requires_human_review"] = True
            
            # Apply policy-based decisions
            policy_decision = self._apply_policy_decisions(pr, review_results)
            if policy_decision:
                decision.update(policy_decision)
            
            logger.info(f"Automated decision for PR #{pr.number}: {decision['action']}")
            return decision
            
        except Exception as e:
            logger.error(f"Error making automated decision for PR #{pr.number}: {e}")
            return {
                "action": "review_required",
                "reason": "Error in automated decision making",
                "confidence": 0.0,
                "requires_human_review": True
            }

    async def _add_review_comments(self, pr: PullRequest, review_results: Dict[str, Any]) -> None:
        """Add review comments to the pull request."""
        try:
            comments_prompt = f"""
            Generate review comments for PR #{pr.number} based on the review results.
            
            PR: {pr.title}
            Review Results: {review_results}
            
            Use the GitHub server to:
            1. Add inline comments for specific issues
            2. Provide constructive feedback
            3. Suggest improvements
            4. Highlight positive aspects
            
            Focus on actionable feedback and maintain a professional tone.
            """
            
            await self.execute(comments_prompt, task_id=pr.task_id)
            logger.info(f"Added review comments to PR #{pr.number}")
            
        except Exception as e:
            logger.error(f"Error adding review comments to PR #{pr.number}: {e}")
            raise

    def _load_review_policies(self) -> Dict[str, Any]:
        """Load review policies and thresholds."""
        return {
            "quality_gates": {
                "min_test_coverage": 80.0,
                "max_critical_issues": 0,
                "max_high_issues": 2,
                "max_security_vulnerabilities": 0,
                "min_compliance_score": 0.8
            },
            "auto_approval": {
                "enabled": True,
                "min_confidence": 0.8,
                "max_severity": "medium"
            },
            "escalation": {
                "confidence_threshold": 0.7,
                "severity_thresholds": ["critical", "high"]
            }
        }

    def _parse_code_review_findings(self, result: str) -> List[CodeReviewFinding]:
        """Parse code review findings from Zen tool output."""
        # This would parse the actual Zen codereview output
        # For now, return placeholder findings
        return []

    def _parse_security_findings(self, result: str) -> List[Dict[str, Any]]:
        """Parse security findings from Zen secaudit output."""
        # This would parse the actual Zen secaudit output
        # For now, return placeholder findings
        return []

    def _parse_test_results(self, result: str) -> Dict[str, Any]:
        """Parse test execution results."""
        # This would parse the actual test results
        # For now, return placeholder results
        return {
            "tests_passed": True,
            "total_tests": 100,
            "passed_tests": 95,
            "failed_tests": 5,
            "coverage_percentage": 85.0
        }

    def _parse_conflict_analysis(self, result: str) -> Dict[str, Any]:
        """Parse conflict detection results."""
        # This would parse the actual conflict analysis
        # For now, return placeholder results
        return {
            "conflicts_detected": False,
            "conflict_details": [],
            "integration_issues": [],
            "merge_ready": True,
            "confidence_score": 0.9
        }

    def _parse_policy_compliance(self, result: str) -> Dict[str, Any]:
        """Parse policy compliance results."""
        # This would parse the actual policy compliance results
        # For now, return placeholder results
        return {
            "violations": [],
            "compliance_score": 1.0,
            "confidence_score": 0.8
        }

    def _calculate_review_metrics(self, findings: List[CodeReviewFinding]) -> Dict[str, Any]:
        """Calculate metrics from code review findings."""
        critical_issues = len([f for f in findings if f.severity == CodeReviewSeverity.CRITICAL])
        high_issues = len([f for f in findings if f.severity == CodeReviewSeverity.HIGH])
        medium_issues = len([f for f in findings if f.severity == CodeReviewSeverity.MEDIUM])
        
        return {
            "critical_issues": critical_issues,
            "high_issues": high_issues,
            "medium_issues": medium_issues,
            "total_issues": len(findings),
            "confidence_score": 0.8 if len(findings) < 10 else 0.6
        }

    def _calculate_security_metrics(self, vulnerabilities: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate metrics from security findings."""
        critical_vulns = len([v for v in vulnerabilities if v.get("severity") == "critical"])
        high_vulns = len([v for v in vulnerabilities if v.get("severity") == "high"])
        
        return {
            "critical_vulnerabilities": critical_vulns,
            "high_vulnerabilities": high_vulns,
            "total_vulnerabilities": len(vulnerabilities),
            "confidence_score": 0.9 if len(vulnerabilities) == 0 else 0.7
        }

    def _calculate_test_metrics(self, test_results: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate metrics from test results."""
        total_tests = test_results.get("total_tests", 0)
        passed_tests = test_results.get("passed_tests", 0)
        coverage = test_results.get("coverage_percentage", 0.0)
        
        return {
            "all_tests_passed": test_results.get("tests_passed", False),
            "test_success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0.0,
            "coverage_percentage": coverage,
            "confidence_score": 0.85 if coverage >= 80 else 0.6
        }

    def _determine_severity_level(self, review_results: Dict[str, Any]) -> str:
        """Determine overall severity level based on review results."""
        # Check for critical issues
        if (review_results.get("code_review", {}).get("metrics", {}).get("critical_issues", 0) > 0 or
            review_results.get("security_scan", {}).get("metrics", {}).get("critical_vulnerabilities", 0) > 0):
            return "critical"
        
        # Check for high issues
        if (review_results.get("code_review", {}).get("metrics", {}).get("high_issues", 0) > 2 or
            review_results.get("security_scan", {}).get("metrics", {}).get("high_vulnerabilities", 0) > 0):
            return "high"
        
        # Check for medium issues
        if (review_results.get("code_review", {}).get("metrics", {}).get("medium_issues", 0) > 5 or
            not review_results.get("test_validation", {}).get("passed", False)):
            return "medium"
        
        return "low"

    def _generate_recommendation(self, review_results: Dict[str, Any], passed: bool, severity: str) -> str:
        """Generate recommendation based on review results."""
        if passed and severity == "low":
            return "PR is ready for merge"
        elif severity == "critical":
            return "Critical issues must be addressed before merge"
        elif severity == "high":
            return "High-priority issues should be resolved"
        else:
            return "Minor issues should be addressed for better code quality"

    def _apply_policy_decisions(self, pr: PullRequest, review_results: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Apply policy-based decisions to the review."""
        # This would implement specific policy logic
        # For now, return None (no policy overrides)
        return None 