"""
Post-Mortem Agent and strategic adaptation loop for learning from failures.

This agent analyzes systemic failures, identifies root causes, and generates
actionable recommendations for system improvement.
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
from pydantic import BaseModel, Field
from loguru import logger
import json
import os

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.task import Task, TaskStatus
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity
from ..agents.hitl_manager import HITLManagerAgent
from ..agents.cost_monitor import CostMonitorAgent


class FailureType(str, Enum):
    MISSED_DEADLINE = "missed_deadline"
    MAJOR_BUG = "major_bug"
    COST_OVERRUN = "cost_overrun"
    SYSTEM_FAILURE = "system_failure"
    AGENT_FAILURE = "agent_failure"
    ORCHESTRATION_FAILURE = "orchestration_failure"
    INTEGRATION_FAILURE = "integration_failure"
    SECURITY_VIOLATION = "security_violation"


class FailureSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RootCauseCategory(str, Enum):
    TECHNICAL = "technical"
    PROCESS = "process"
    RESOURCE = "resource"
    COMMUNICATION = "communication"
    PLANNING = "planning"
    EXTERNAL = "external"


class PostMortemReport(BaseModel):
    """Post-mortem analysis report"""
    failure_id: str
    failure_type: FailureType
    severity: FailureSeverity
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    affected_tasks: List[str] = Field(default_factory=list)
    affected_agents: List[str] = Field(default_factory=list)
    root_causes: List[Dict[str, Any]] = Field(default_factory=list)
    impact_analysis: Dict[str, Any] = Field(default_factory=dict)
    lessons_learned: List[str] = Field(default_factory=list)
    recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    action_items: List[Dict[str, Any]] = Field(default_factory=list)
    status: str = Field(default="draft", description="draft, reviewed, approved, implemented")


class StrategicAdaptation(BaseModel):
    """Strategic adaptation based on post-mortem analysis"""
    adaptation_id: str
    post_mortem_id: str
    adaptation_type: str = Field(description="policy_update, agent_config, architectural_change, process_improvement")
    description: str
    priority: str = Field(description="low, medium, high, critical")
    implementation_plan: Dict[str, Any] = Field(default_factory=dict)
    expected_impact: Dict[str, Any] = Field(default_factory=dict)
    approval_required: bool = True
    status: str = Field(default="proposed", description="proposed, approved, implemented, rejected")


class PostMortemAgent(Agent):
    """
    Post-Mortem Agent for analyzing systemic failures and driving strategic improvements.
    
    This agent analyzes failure patterns, identifies root causes, and generates
    actionable recommendations for system improvement through strategic adaptation.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="post_mortem_agent",
            instruction=self._get_instruction(),
            server_names=["zen"],
            **kwargs
        )
        
        # Failure tracking
        self.failure_history: List[PostMortemReport] = []
        self.adaptation_history: List[StrategicAdaptation] = []
        
        # Integration with other agents
        self.hitl_manager = HITLManagerAgent()
        self.cost_monitor = CostMonitorAgent()
        
        # Analysis patterns and thresholds
        self.failure_thresholds = {
            FailureType.MISSED_DEADLINE: {"time_overrun_hours": 24, "severity": FailureSeverity.MEDIUM},
            FailureType.MAJOR_BUG: {"affected_tasks": 3, "severity": FailureSeverity.HIGH},
            FailureType.COST_OVERRUN: {"percentage_overrun": 50, "severity": FailureSeverity.MEDIUM},
            FailureType.SYSTEM_FAILURE: {"downtime_minutes": 30, "severity": FailureSeverity.CRITICAL},
            FailureType.AGENT_FAILURE: {"consecutive_failures": 5, "severity": FailureSeverity.HIGH},
            FailureType.ORCHESTRATION_FAILURE: {"failed_delegations": 3, "severity": FailureSeverity.HIGH},
            FailureType.INTEGRATION_FAILURE: {"conflict_count": 2, "severity": FailureSeverity.MEDIUM},
            FailureType.SECURITY_VIOLATION: {"any_violation": True, "severity": FailureSeverity.CRITICAL}
        }
        
        # Load existing data
        self._load_data()

    def _get_instruction(self) -> str:
        """Get the instruction for the post-mortem agent."""
        return """
        You are a Post-Mortem Agent responsible for analyzing systemic failures and driving strategic improvements.
        
        Your role is to:
        1. Monitor system performance and identify failure patterns
        2. Conduct comprehensive post-mortem analysis of significant failures
        3. Identify root causes and contributing factors
        4. Generate actionable recommendations for system improvement
        5. Drive strategic adaptation through policy updates and architectural changes
        6. Learn from failures to prevent future occurrences
        
        Key responsibilities:
        - Failure pattern recognition and analysis
        - Root cause identification using systematic approaches
        - Impact assessment and lessons learned extraction
        - Strategic recommendation generation
        - Adaptation planning and implementation tracking
        
        Always focus on systemic improvements that prevent future failures.
        """

    async def trigger_post_mortem(self, failure_data: Dict[str, Any]) -> PostMortemReport:
        """
        Trigger a post-mortem analysis for a significant failure.
        
        Args:
            failure_data: Data about the failure to analyze
            
        Returns:
            PostMortemReport with analysis results
        """
        failure_id = f"failure_{int(time.time())}"
        
        try:
            # Determine failure type and severity
            failure_type = self._classify_failure(failure_data)
            severity = self._assess_severity(failure_data, failure_type)
            
            # Collect affected components
            affected_tasks = failure_data.get("affected_tasks", [])
            affected_agents = failure_data.get("affected_agents", [])
            
            # Analyze root causes
            root_causes = await self._analyze_root_causes(failure_data, failure_type)
            
            # Assess impact
            impact_analysis = await self._assess_impact(failure_data, failure_type, severity)
            
            # Extract lessons learned
            lessons_learned = await self._extract_lessons_learned(failure_data, root_causes)
            
            # Generate recommendations
            recommendations = await self._generate_recommendations(failure_data, root_causes, lessons_learned)
            
            # Create action items
            action_items = await self._create_action_items(recommendations, severity)
            
            # Create post-mortem report
            report = PostMortemReport(
                failure_id=failure_id,
                failure_type=failure_type,
                severity=severity,
                affected_tasks=affected_tasks,
                affected_agents=affected_agents,
                root_causes=root_causes,
                impact_analysis=impact_analysis,
                lessons_learned=lessons_learned,
                recommendations=recommendations,
                action_items=action_items
            )
            
            # Store report
            self.failure_history.append(report)
            
            # Trigger strategic adaptation if needed
            if severity in [FailureSeverity.HIGH, FailureSeverity.CRITICAL]:
                await self._trigger_strategic_adaptation(report)
            
            # Escalate to HITL for critical failures
            if severity == FailureSeverity.CRITICAL:
                await self._escalate_to_hitl(report)
            
            logger.info(f"Post-mortem analysis completed for failure {failure_id}")
            return report
            
        except Exception as e:
            logger.exception(f"Error in post-mortem analysis for failure {failure_id}")
            # Create minimal report
            return PostMortemReport(
                failure_id=failure_id,
                failure_type=FailureType.SYSTEM_FAILURE,
                severity=FailureSeverity.HIGH,
                lessons_learned=[f"Post-mortem analysis failed: {str(e)}"],
                recommendations=[{"type": "investigation", "description": "Manual investigation required"}]
            )

    def _classify_failure(self, failure_data: Dict[str, Any]) -> FailureType:
        """Classify the type of failure based on data."""
        
        # Check for cost overruns
        if "cost_overrun" in failure_data:
            return FailureType.COST_OVERRUN
        
        # Check for missed deadlines
        if "deadline_missed" in failure_data:
            return FailureType.MISSED_DEADLINE
        
        # Check for major bugs
        if "bug_count" in failure_data and failure_data["bug_count"] > 5:
            return FailureType.MAJOR_BUG
        
        # Check for system failures
        if "system_downtime" in failure_data:
            return FailureType.SYSTEM_FAILURE
        
        # Check for agent failures
        if "agent_failures" in failure_data:
            return FailureType.AGENT_FAILURE
        
        # Check for orchestration failures
        if "orchestration_failures" in failure_data:
            return FailureType.ORCHESTRATION_FAILURE
        
        # Check for integration failures
        if "integration_conflicts" in failure_data:
            return FailureType.INTEGRATION_FAILURE
        
        # Check for security violations
        if "security_violations" in failure_data:
            return FailureType.SECURITY_VIOLATION
        
        # Default to system failure
        return FailureType.SYSTEM_FAILURE

    def _assess_severity(self, failure_data: Dict[str, Any], failure_type: FailureType) -> FailureSeverity:
        """Assess the severity of the failure."""
        
        threshold_config = self.failure_thresholds.get(failure_type, {})
        
        if failure_type == FailureType.COST_OVERRUN:
            overrun_percentage = failure_data.get("cost_overrun_percentage", 0)
            if overrun_percentage > 100:
                return FailureSeverity.CRITICAL
            elif overrun_percentage > 50:
                return FailureSeverity.HIGH
            elif overrun_percentage > 25:
                return FailureSeverity.MEDIUM
            else:
                return FailureSeverity.LOW
        
        elif failure_type == FailureType.MISSED_DEADLINE:
            overrun_hours = failure_data.get("deadline_overrun_hours", 0)
            if overrun_hours > 72:
                return FailureSeverity.CRITICAL
            elif overrun_hours > 24:
                return FailureSeverity.HIGH
            elif overrun_hours > 6:
                return FailureSeverity.MEDIUM
            else:
                return FailureSeverity.LOW
        
        elif failure_type == FailureType.MAJOR_BUG:
            bug_count = failure_data.get("bug_count", 0)
            if bug_count > 20:
                return FailureSeverity.CRITICAL
            elif bug_count > 10:
                return FailureSeverity.HIGH
            elif bug_count > 5:
                return FailureSeverity.MEDIUM
            else:
                return FailureSeverity.LOW
        
        elif failure_type == FailureType.SYSTEM_FAILURE:
            downtime_minutes = failure_data.get("system_downtime_minutes", 0)
            if downtime_minutes > 120:
                return FailureSeverity.CRITICAL
            elif downtime_minutes > 60:
                return FailureSeverity.HIGH
            elif downtime_minutes > 30:
                return FailureSeverity.MEDIUM
            else:
                return FailureSeverity.LOW
        
        # Default severity based on threshold config
        return threshold_config.get("severity", FailureSeverity.MEDIUM)

    async def _analyze_root_causes(self, failure_data: Dict[str, Any], failure_type: FailureType) -> List[Dict[str, Any]]:
        """Analyze root causes of the failure."""
        root_causes = []
        
        # Technical root causes
        if "error_messages" in failure_data:
            root_causes.append({
                "category": RootCauseCategory.TECHNICAL,
                "description": "Technical errors detected in system logs",
                "details": failure_data["error_messages"],
                "confidence": 0.8
            })
        
        # Process root causes
        if "process_violations" in failure_data:
            root_causes.append({
                "category": RootCauseCategory.PROCESS,
                "description": "Process violations or deviations detected",
                "details": failure_data["process_violations"],
                "confidence": 0.7
            })
        
        # Resource root causes
        if "resource_shortages" in failure_data:
            root_causes.append({
                "category": RootCauseCategory.RESOURCE,
                "description": "Resource shortages or constraints identified",
                "details": failure_data["resource_shortages"],
                "confidence": 0.6
            })
        
        # Communication root causes
        if "communication_issues" in failure_data:
            root_causes.append({
                "category": RootCauseCategory.COMMUNICATION,
                "description": "Communication issues between components",
                "details": failure_data["communication_issues"],
                "confidence": 0.5
            })
        
        # Planning root causes
        if "planning_issues" in failure_data:
            root_causes.append({
                "category": RootCauseCategory.PLANNING,
                "description": "Planning or estimation issues identified",
                "details": failure_data["planning_issues"],
                "confidence": 0.6
            })
        
        # External root causes
        if "external_factors" in failure_data:
            root_causes.append({
                "category": RootCauseCategory.EXTERNAL,
                "description": "External factors contributed to failure",
                "details": failure_data["external_factors"],
                "confidence": 0.4
            })
        
        return root_causes

    async def _assess_impact(self, failure_data: Dict[str, Any], failure_type: FailureType, severity: FailureSeverity) -> Dict[str, Any]:
        """Assess the impact of the failure."""
        impact = {
            "severity": severity.value,
            "affected_components": [],
            "cost_impact": 0.0,
            "time_impact": 0,
            "quality_impact": "unknown",
            "reputation_impact": "unknown"
        }
        
        # Assess cost impact
        if "cost_overrun" in failure_data:
            impact["cost_impact"] = failure_data.get("cost_overrun_amount", 0.0)
        
        # Assess time impact
        if "deadline_overrun_hours" in failure_data:
            impact["time_impact"] = failure_data["deadline_overrun_hours"]
        
        # Assess quality impact
        if "bug_count" in failure_data:
            bug_count = failure_data["bug_count"]
            if bug_count > 10:
                impact["quality_impact"] = "severe"
            elif bug_count > 5:
                impact["quality_impact"] = "moderate"
            else:
                impact["quality_impact"] = "minor"
        
        # Assess affected components
        if "affected_tasks" in failure_data:
            impact["affected_components"].extend(failure_data["affected_tasks"])
        if "affected_agents" in failure_data:
            impact["affected_components"].extend(failure_data["affected_agents"])
        
        return impact

    async def _extract_lessons_learned(self, failure_data: Dict[str, Any], root_causes: List[Dict[str, Any]]) -> List[str]:
        """Extract lessons learned from the failure."""
        lessons = []
        
        # Technical lessons
        technical_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.TECHNICAL]
        if technical_causes:
            lessons.append("Improve error handling and monitoring systems")
            lessons.append("Implement better testing and validation procedures")
        
        # Process lessons
        process_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.PROCESS]
        if process_causes:
            lessons.append("Review and improve process compliance mechanisms")
            lessons.append("Enhance process monitoring and enforcement")
        
        # Resource lessons
        resource_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.RESOURCE]
        if resource_causes:
            lessons.append("Improve resource allocation and capacity planning")
            lessons.append("Implement better resource monitoring and alerting")
        
        # Communication lessons
        communication_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.COMMUNICATION]
        if communication_causes:
            lessons.append("Enhance inter-component communication protocols")
            lessons.append("Improve error reporting and escalation procedures")
        
        # Planning lessons
        planning_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.PLANNING]
        if planning_causes:
            lessons.append("Improve estimation and planning processes")
            lessons.append("Implement better risk assessment and mitigation")
        
        # General lessons
        if failure_data.get("cost_overrun"):
            lessons.append("Implement stricter cost monitoring and controls")
        
        if failure_data.get("deadline_missed"):
            lessons.append("Improve deadline tracking and early warning systems")
        
        if failure_data.get("bug_count", 0) > 5:
            lessons.append("Enhance quality assurance and testing procedures")
        
        return lessons

    async def _generate_recommendations(self, failure_data: Dict[str, Any], root_causes: List[Dict[str, Any]], lessons_learned: List[str]) -> List[Dict[str, Any]]:
        """Generate actionable recommendations based on analysis."""
        recommendations = []
        
        # Technical recommendations
        technical_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.TECHNICAL]
        if technical_causes:
            recommendations.append({
                "type": "technical_improvement",
                "priority": "high",
                "description": "Implement comprehensive error handling and monitoring",
                "implementation": "Add error tracking, logging, and alerting systems",
                "estimated_effort": "medium",
                "expected_impact": "high"
            })
        
        # Process recommendations
        process_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.PROCESS]
        if process_causes:
            recommendations.append({
                "type": "process_improvement",
                "priority": "medium",
                "description": "Enhance process compliance and monitoring",
                "implementation": "Add process validation and enforcement mechanisms",
                "estimated_effort": "low",
                "expected_impact": "medium"
            })
        
        # Resource recommendations
        resource_causes = [rc for rc in root_causes if rc["category"] == RootCauseCategory.RESOURCE]
        if resource_causes:
            recommendations.append({
                "type": "resource_optimization",
                "priority": "medium",
                "description": "Improve resource allocation and capacity planning",
                "implementation": "Implement dynamic resource scaling and monitoring",
                "estimated_effort": "high",
                "expected_impact": "high"
            })
        
        # Cost control recommendations
        if failure_data.get("cost_overrun"):
            recommendations.append({
                "type": "cost_control",
                "priority": "high",
                "description": "Implement stricter cost monitoring and controls",
                "implementation": "Add real-time cost tracking and budget alerts",
                "estimated_effort": "low",
                "expected_impact": "high"
            })
        
        # Quality improvement recommendations
        if failure_data.get("bug_count", 0) > 5:
            recommendations.append({
                "type": "quality_improvement",
                "priority": "high",
                "description": "Enhance quality assurance and testing procedures",
                "implementation": "Add automated testing and quality gates",
                "estimated_effort": "medium",
                "expected_impact": "high"
            })
        
        return recommendations

    async def _create_action_items(self, recommendations: List[Dict[str, Any]], severity: FailureSeverity) -> List[Dict[str, Any]]:
        """Create specific action items from recommendations."""
        action_items = []
        
        for rec in recommendations:
            priority = "high" if severity in [FailureSeverity.HIGH, FailureSeverity.CRITICAL] else rec["priority"]
            
            action_items.append({
                "recommendation_id": f"rec_{len(action_items)}",
                "type": rec["type"],
                "priority": priority,
                "description": rec["description"],
                "implementation": rec["implementation"],
                "estimated_effort": rec["estimated_effort"],
                "expected_impact": rec["expected_impact"],
                "assigned_to": "system_administrator",
                "due_date": (datetime.utcnow() + timedelta(days=7)).isoformat(),
                "status": "pending"
            })
        
        return action_items

    async def _trigger_strategic_adaptation(self, report: PostMortemReport) -> None:
        """Trigger strategic adaptation based on post-mortem findings."""
        
        for recommendation in report.recommendations:
            adaptation = StrategicAdaptation(
                adaptation_id=f"adapt_{int(time.time())}",
                post_mortem_id=report.failure_id,
                adaptation_type=recommendation["type"],
                description=recommendation["description"],
                priority=recommendation["priority"],
                implementation_plan={
                    "steps": recommendation["implementation"].split(", "),
                    "estimated_effort": recommendation["estimated_effort"],
                    "timeline": "1-2 weeks"
                },
                expected_impact={
                    "type": recommendation["expected_impact"],
                    "description": f"Expected to prevent similar {report.failure_type.value} failures"
                },
                approval_required=report.severity in [FailureSeverity.HIGH, FailureSeverity.CRITICAL]
            )
            
            self.adaptation_history.append(adaptation)
            
            # Request approval if needed
            if adaptation.approval_required:
                await self._request_adaptation_approval(adaptation)
            
            logger.info(f"Strategic adaptation triggered: {adaptation.adaptation_id}")

    async def _request_adaptation_approval(self, adaptation: StrategicAdaptation) -> None:
        """Request approval for strategic adaptation."""
        try:
            request = HITLRequest(
                request_type=HITLRequestType.APPROVAL,
                title=f"Strategic Adaptation Approval - {adaptation.adaptation_type}",
                description=f"""
                Strategic adaptation required based on post-mortem analysis.
                
                Adaptation Type: {adaptation.adaptation_type}
                Description: {adaptation.description}
                Priority: {adaptation.priority}
                Expected Impact: {adaptation.expected_impact['type']}
                
                Implementation Plan:
                {json.dumps(adaptation.implementation_plan, indent=2)}
                
                Please review and approve this strategic adaptation.
                """,
                severity=HITLRequestSeverity.HIGH if adaptation.priority in ["high", "critical"] else HITLRequestSeverity.MEDIUM,
                urgency="high" if adaptation.priority in ["high", "critical"] else "normal",
                context={
                    "adaptation_id": adaptation.adaptation_id,
                    "post_mortem_id": adaptation.post_mortem_id,
                    "adaptation_type": adaptation.adaptation_type
                }
            )
            
            await self.hitl_manager.create_request(request)
            logger.info(f"Adaptation approval requested for {adaptation.adaptation_id}")
            
        except Exception as e:
            logger.exception(f"Failed to request adaptation approval: {e}")

    async def _escalate_to_hitl(self, report: PostMortemReport) -> None:
        """Escalate critical failure to human-in-the-loop."""
        try:
            request = HITLRequest(
                request_type=HITLRequestType.EMERGENCY,
                title=f"Critical Failure - {report.failure_type.value}",
                description=f"""
                Critical failure detected requiring immediate human attention.
                
                Failure Type: {report.failure_type.value}
                Severity: {report.severity.value}
                Affected Tasks: {len(report.affected_tasks)}
                Affected Agents: {len(report.affected_agents)}
                
                Root Causes:
                {json.dumps(report.root_causes, indent=2)}
                
                Impact Analysis:
                {json.dumps(report.impact_analysis, indent=2)}
                
                Immediate action required to prevent further issues.
                """,
                severity=HITLRequestSeverity.CRITICAL,
                urgency="urgent",
                context={
                    "failure_id": report.failure_id,
                    "failure_type": report.failure_type.value,
                    "severity": report.severity.value
                }
            )
            
            await self.hitl_manager.create_request(request)
            logger.info(f"Critical failure escalated to HITL: {report.failure_id}")
            
        except Exception as e:
            logger.exception(f"Failed to escalate critical failure to HITL: {e}")

    async def get_failure_patterns(self) -> Dict[str, Any]:
        """Analyze failure patterns across multiple post-mortems."""
        if not self.failure_history:
            return {"message": "No failure history available"}
        
        patterns = {
            "total_failures": len(self.failure_history),
            "failure_types": {},
            "severity_distribution": {},
            "root_cause_categories": {},
            "trends": {},
            "recommendations": []
        }
        
        # Analyze failure types
        for report in self.failure_history:
            failure_type = report.failure_type.value
            patterns["failure_types"][failure_type] = patterns["failure_types"].get(failure_type, 0) + 1
        
        # Analyze severity distribution
        for report in self.failure_history:
            severity = report.severity.value
            patterns["severity_distribution"][severity] = patterns["severity_distribution"].get(severity, 0) + 1
        
        # Analyze root cause categories
        for report in self.failure_history:
            for root_cause in report.root_causes:
                category = root_cause["category"].value
                patterns["root_cause_categories"][category] = patterns["root_cause_categories"].get(category, 0) + 1
        
        # Generate recommendations based on patterns
        if patterns["failure_types"].get("cost_overrun", 0) > 2:
            patterns["recommendations"].append("Implement stricter cost controls and monitoring")
        
        if patterns["failure_types"].get("major_bug", 0) > 3:
            patterns["recommendations"].append("Enhance quality assurance and testing procedures")
        
        if patterns["severity_distribution"].get("critical", 0) > 1:
            patterns["recommendations"].append("Review system architecture and failure prevention mechanisms")
        
        return patterns

    async def get_adaptation_status(self) -> Dict[str, Any]:
        """Get status of strategic adaptations."""
        status = {
            "total_adaptations": len(self.adaptation_history),
            "by_status": {},
            "by_priority": {},
            "recent_adaptations": [],
            "pending_approvals": []
        }
        
        for adaptation in self.adaptation_history:
            # Count by status
            status["by_status"][adaptation.status] = status["by_status"].get(adaptation.status, 0) + 1
            
            # Count by priority
            status["by_priority"][adaptation.priority] = status["by_priority"].get(adaptation.priority, 0) + 1
            
            # Recent adaptations (last 30 days)
            if (datetime.utcnow() - adaptation.timestamp).days <= 30:
                status["recent_adaptations"].append({
                    "id": adaptation.adaptation_id,
                    "type": adaptation.adaptation_type,
                    "priority": adaptation.priority,
                    "status": adaptation.status
                })
            
            # Pending approvals
            if adaptation.status == "proposed" and adaptation.approval_required:
                status["pending_approvals"].append({
                    "id": adaptation.adaptation_id,
                    "type": adaptation.adaptation_type,
                    "priority": adaptation.priority
                })
        
        return status

    def _load_data(self) -> None:
        """Load existing post-mortem and adaptation data."""
        try:
            data_file = "post_mortem_data.json"
            if os.path.exists(data_file):
                with open(data_file, 'r') as f:
                    data = json.load(f)
                    self.failure_history = [PostMortemReport(**report) for report in data.get("failures", [])]
                    self.adaptation_history = [StrategicAdaptation(**adaptation) for adaptation in data.get("adaptations", [])]
                    logger.info("Loaded existing post-mortem data")
        except Exception as e:
            logger.warning(f"Failed to load post-mortem data: {e}")

    async def _save_data(self) -> None:
        """Save post-mortem and adaptation data."""
        try:
            data_file = "post_mortem_data.json"
            data = {
                "failures": [report.dict() for report in self.failure_history],
                "adaptations": [adaptation.dict() for adaptation in self.adaptation_history],
                "timestamp": datetime.utcnow().isoformat()
            }
            with open(data_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save post-mortem data: {e}")

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the post-mortem agent."""
        # Parse command from task input
        if "patterns" in task_input.lower():
            patterns = await self.get_failure_patterns()
            return f"Failure Patterns: {json.dumps(patterns, indent=2)}"
        elif "adaptations" in task_input.lower():
            status = await self.get_adaptation_status()
            return f"Adaptation Status: {json.dumps(status, indent=2)}"
        elif "analyze" in task_input.lower():
            # This would typically be triggered by monitoring systems
            return "Post-mortem analysis triggered. Use trigger_post_mortem() method with failure data."
        else:
            return "Available commands: patterns, adaptations, analyze" 