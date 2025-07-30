"""
Buy vs. Build Decision Orchestrator for the Orchestrator AI system.

This orchestrator manages the decision-making process for whether to use existing
packages (Buy) or build custom implementations (Build) based on comprehensive
evaluation and analysis.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pydantic import BaseModel, Field
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..agents.library_evaluation import (
    LibraryEvaluationAgent, EvaluationCriteria, EvaluationResult,
    PackageInfo
)
from ..agents.planner import PlannerAgent
from ..agents.code_reviewer import CodeReviewerAgent
from .communication_system import AgentWorkflow, SignalType, WorkflowSignal, WorkflowState
from .library_evaluation_workflow import LibraryEvaluationWorkflow
from .package_analysis_system import PackageAnalysisWorkflow


class BuyVsBuildDecision(BaseModel):
    """Represents a Buy vs. Build decision for a requirement"""
    requirement: str
    decision: str  # "buy", "build", "consider"
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    selected_package: Optional[PackageInfo] = None
    integration_plan: Optional[str] = None
    estimated_cost: Dict[str, Any] = Field(default_factory=dict)
    risks: List[str] = Field(default_factory=list)
    alternatives: List[str] = Field(default_factory=list)


class DecisionContext(BaseModel):
    """Context for making Buy vs. Build decisions"""
    project_requirements: List[str]
    tech_stack: Dict[str, str]
    budget_constraints: Optional[Dict[str, Any]] = None
    timeline_constraints: Optional[Dict[str, Any]] = None
    security_requirements: Optional[Dict[str, Any]] = None
    performance_requirements: Optional[Dict[str, Any]] = None
    maintenance_preferences: Optional[Dict[str, Any]] = None


class DecisionReport(BaseModel):
    """Comprehensive decision report"""
    decisions: List[BuyVsBuildDecision]
    summary: Dict[str, Any]
    recommendations: List[str]
    risk_assessment: str
    cost_analysis: Dict[str, Any]
    timeline_impact: Dict[str, Any]


@activity.defn
async def create_decision_agents(agent_configs: Dict[str, Any]) -> Dict[str, Any]:
    """Activity to create all agents needed for decision making"""
    try:
        agents = {}
        
        # Create library evaluation agent
        if "library_evaluation" in agent_configs:
            agents["library_evaluation"] = LibraryEvaluationAgent(
                **agent_configs["library_evaluation"]
            )
        
        # Create planner agent for task decomposition
        if "planner" in agent_configs:
            agents["planner"] = PlannerAgent(**agent_configs["planner"])
        
        # Create code reviewer for technical assessment
        if "code_reviewer" in agent_configs:
            agents["code_reviewer"] = CodeReviewerAgent(**agent_configs["code_reviewer"])
        
        return agents
        
    except Exception as e:
        logger.error(f"Error creating decision agents: {e}")
        raise


@activity.defn
async def evaluate_requirement_decision(
    library_agent: LibraryEvaluationAgent,
    requirement: str,
    tech_stack: Dict[str, str],
    criteria: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Activity to evaluate a single requirement for Buy vs. Build decision"""
    try:
        eval_criteria = None
        if criteria:
            eval_criteria = EvaluationCriteria(**criteria)
        
        result = await library_agent.evaluate_requirement(requirement, tech_stack, eval_criteria)
        return result.dict()
        
    except Exception as e:
        logger.error(f"Error evaluating requirement {requirement}: {e}")
        raise


@activity.defn
async def review_decision_technical(
    code_reviewer: CodeReviewerAgent,
    decision: Dict[str, Any],
    tech_stack: Dict[str, str]
) -> Dict[str, Any]:
    """Activity to review a decision from a technical perspective"""
    try:
        review_prompt = f"""
        Review the following Buy vs. Build decision from a technical perspective:
        
        Requirement: {decision.get('requirement', 'Unknown')}
        Decision: {decision.get('recommendation', 'Unknown')}
        Package: {decision.get('package', {}).get('name', 'None')}
        Reasoning: {decision.get('reasoning', 'None')}
        
        Tech Stack: {tech_stack}
        
        Provide a technical review covering:
        1. Technical feasibility
        2. Integration complexity
        3. Performance implications
        4. Security considerations
        5. Maintenance implications
        6. Risk assessment
        7. Recommendations
        """
        
        review_result = await code_reviewer.execute(
            review_prompt,
            task_id=f"technical_review_{decision.get('requirement', 'unknown')}"
        )
        
        return {
            "requirement": decision.get("requirement"),
            "technical_review": review_result,
            "risk_assessment": "medium",  # Would be extracted from review
            "technical_feasibility": "feasible",  # Would be extracted from review
            "integration_complexity": "medium"  # Would be extracted from review
        }
        
    except Exception as e:
        logger.error(f"Error in technical review: {e}")
        raise


@activity.defn
async def plan_integration_strategy(
    planner: PlannerAgent,
    decision: Dict[str, Any],
    tech_stack: Dict[str, str]
) -> Dict[str, Any]:
    """Activity to plan integration strategy for Buy decisions"""
    try:
        if decision.get("recommendation") != "buy":
            return {"integration_plan": "Not applicable - Build decision"}
        
        planning_prompt = f"""
        Create an integration plan for package {decision.get('package', {}).get('name', 'Unknown')} 
        to satisfy requirement: {decision.get('requirement', 'Unknown')}
        
        Tech Stack: {tech_stack}
        Package Details: {decision.get('package', {})}
        
        Create a detailed integration plan including:
        1. Installation and setup steps
        2. Configuration requirements
        3. Integration points with existing code
        4. Testing strategy
        5. Migration considerations
        6. Timeline estimation
        7. Risk mitigation steps
        """
        
        plan_result = await planner.execute(
            planning_prompt,
            task_id=f"integration_planning_{decision.get('requirement', 'unknown')}"
        )
        
        return {
            "requirement": decision.get("requirement"),
            "integration_plan": plan_result,
            "estimated_timeline": "1-2 weeks",  # Would be extracted from plan
            "complexity": "medium"  # Would be extracted from plan
        }
        
    except Exception as e:
        logger.error(f"Error in integration planning: {e}")
        raise


@activity.defn
async def assess_cost_impact(
    library_agent: LibraryEvaluationAgent,
    decisions: List[Dict[str, Any]],
    context: Dict[str, Any]
) -> Dict[str, Any]:
    """Activity to assess cost impact of decisions"""
    try:
        cost_analysis = {
            "total_estimated_cost": 0,
            "buy_cost": 0,
            "build_cost": 0,
            "integration_cost": 0,
            "maintenance_cost": 0,
            "risk_cost": 0,
            "breakdown": []
        }
        
        for decision in decisions:
            requirement = decision.get("requirement", "Unknown")
            recommendation = decision.get("recommendation", "build")
            
            # Estimate costs based on decision type
            if recommendation == "buy":
                # Integration and maintenance costs
                integration_cost = 40  # hours
                maintenance_cost = 10  # hours per month
                risk_cost = 5  # hours for risk mitigation
                
                cost_analysis["buy_cost"] += integration_cost
                cost_analysis["integration_cost"] += integration_cost
                cost_analysis["maintenance_cost"] += maintenance_cost
                cost_analysis["risk_cost"] += risk_cost
                
            else:  # build
                # Development costs (higher)
                development_cost = 160  # hours
                testing_cost = 40  # hours
                documentation_cost = 20  # hours
                
                cost_analysis["build_cost"] += development_cost + testing_cost + documentation_cost
            
            cost_analysis["breakdown"].append({
                "requirement": requirement,
                "decision": recommendation,
                "estimated_cost": cost_analysis["buy_cost"] if recommendation == "buy" else cost_analysis["build_cost"]
            })
        
        cost_analysis["total_estimated_cost"] = (
            cost_analysis["buy_cost"] + 
            cost_analysis["build_cost"] + 
            cost_analysis["integration_cost"] + 
            cost_analysis["maintenance_cost"] + 
            cost_analysis["risk_cost"]
        )
        
        return cost_analysis
        
    except Exception as e:
        logger.error(f"Error in cost assessment: {e}")
        raise


@workflow.defn
class BuyVsBuildOrchestrator(AgentWorkflow):
    """Orchestrator for Buy vs. Build decision making"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_configs: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Task:
        """Main Buy vs. Build decision workflow execution"""
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        self._register_handlers()
        
        try:
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = datetime.utcnow()
            
            # Create decision context
            decision_context = DecisionContext(**context)
            
            # Create agents
            agents = await workflow.execute_activity(
                create_decision_agents,
                agent_configs,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = "buy_vs_build_orchestrator"
            
            # Step 1: Evaluate each requirement
            evaluation_results = []
            for requirement in decision_context.project_requirements:
                evaluation = await workflow.execute_activity(
                    evaluate_requirement_decision,
                    agents["library_evaluation"],
                    requirement,
                    decision_context.tech_stack,
                    start_to_close_timeout=timedelta(minutes=15),
                    retry_policy=RetryPolicy(maximum_attempts=2)
                )
                evaluation_results.append(evaluation)
            
            # Step 2: Technical review of decisions
            technical_reviews = []
            for evaluation in evaluation_results:
                if evaluation.get("recommendation") in ["buy", "consider"]:
                    review = await workflow.execute_activity(
                        review_decision_technical,
                        agents["code_reviewer"],
                        evaluation,
                        decision_context.tech_stack,
                        start_to_close_timeout=timedelta(minutes=10),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                    technical_reviews.append(review)
            
            # Step 3: Plan integration strategies for Buy decisions
            integration_plans = []
            for evaluation in evaluation_results:
                if evaluation.get("recommendation") == "buy":
                    plan = await workflow.execute_activity(
                        plan_integration_strategy,
                        agents["planner"],
                        evaluation,
                        decision_context.tech_stack,
                        start_to_close_timeout=timedelta(minutes=15),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                    integration_plans.append(plan)
            
            # Step 4: Assess cost impact
            cost_analysis = await workflow.execute_activity(
                assess_cost_impact,
                agents["library_evaluation"],
                evaluation_results,
                context,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Step 5: Generate final decisions
            decisions = await self._generate_final_decisions(
                evaluation_results, technical_reviews, integration_plans
            )
            
            # Step 6: Generate comprehensive report
            report = await self._generate_decision_report(
                decisions, cost_analysis, decision_context
            )
            
            # Update task with results
            task.result = {
                "decisions": [d.dict() for d in decisions],
                "evaluation_results": evaluation_results,
                "technical_reviews": technical_reviews,
                "integration_plans": integration_plans,
                "cost_analysis": cost_analysis,
                "report": report.dict()
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            return task
            
        except Exception as e:
            logger.exception(f"Error in Buy vs. Build orchestrator: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise
    
    async def _generate_final_decisions(
        self,
        evaluation_results: List[Dict[str, Any]],
        technical_reviews: List[Dict[str, Any]],
        integration_plans: List[Dict[str, Any]]
    ) -> List[BuyVsBuildDecision]:
        """Generate final Buy vs. Build decisions"""
        decisions = []
        
        for evaluation in evaluation_results:
            requirement = evaluation.get("requirement", "Unknown")
            recommendation = evaluation.get("recommendation", "build")
            
            # Find corresponding technical review
            technical_review = next(
                (r for r in technical_reviews if r.get("requirement") == requirement),
                None
            )
            
            # Find corresponding integration plan
            integration_plan = next(
                (p for p in integration_plans if p.get("requirement") == requirement),
                None
            )
            
            # Create decision
            decision = BuyVsBuildDecision(
                requirement=requirement,
                decision=recommendation,
                confidence=evaluation.get("confidence", 0.5),
                reasoning=evaluation.get("reasoning", "No reasoning provided"),
                selected_package=PackageInfo(**evaluation.get("package", {})) if evaluation.get("package") else None,
                integration_plan=integration_plan.get("integration_plan") if integration_plan else None,
                risks=evaluation.get("risks", []),
                alternatives=evaluation.get("alternatives", [])
            )
            
            # Adjust decision based on technical review
            if technical_review:
                if technical_review.get("risk_assessment") == "high":
                    decision.risks.append("High technical risk identified")
                if technical_review.get("technical_feasibility") == "infeasible":
                    decision.decision = "build"
                    decision.reasoning += " Technical review indicates infeasibility."
            
            decisions.append(decision)
        
        return decisions
    
    async def _generate_decision_report(
        self,
        decisions: List[BuyVsBuildDecision],
        cost_analysis: Dict[str, Any],
        context: DecisionContext
    ) -> DecisionReport:
        """Generate comprehensive decision report"""
        # Count decisions by type
        buy_count = sum(1 for d in decisions if d.decision == "buy")
        build_count = sum(1 for d in decisions if d.decision == "build")
        consider_count = sum(1 for d in decisions if d.decision == "consider")
        
        # Generate recommendations
        recommendations = []
        if buy_count > build_count:
            recommendations.append("Proceed with package integration strategy")
        if consider_count > 0:
            recommendations.append("Review 'consider' decisions with stakeholders")
        if build_count > buy_count:
            recommendations.append("Plan custom development timeline")
        
        # Assess overall risk
        high_risk_decisions = [d for d in decisions if len(d.risks) > 2]
        risk_assessment = "high" if len(high_risk_decisions) > len(decisions) // 2 else "medium" if high_risk_decisions else "low"
        
        # Calculate timeline impact
        timeline_impact = {
            "estimated_duration": "4-8 weeks",
            "critical_path": "Package integration",
            "bottlenecks": ["Security reviews", "Integration testing"]
        }
        
        summary = {
            "total_requirements": len(decisions),
            "buy_decisions": buy_count,
            "build_decisions": build_count,
            "consider_decisions": consider_count,
            "total_estimated_cost": cost_analysis.get("total_estimated_cost", 0),
            "risk_level": risk_assessment
        }
        
        return DecisionReport(
            decisions=decisions,
            summary=summary,
            recommendations=recommendations,
            risk_assessment=risk_assessment,
            cost_analysis=cost_analysis,
            timeline_impact=timeline_impact
        )


@workflow.defn
class DecisionValidationWorkflow(AgentWorkflow):
    """Workflow for validating Buy vs. Build decisions"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_configs: Dict[str, Any],
        decisions: List[Dict[str, Any]],
        context: Dict[str, Any]
    ) -> Task:
        """Decision validation workflow execution"""
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        self._register_handlers()
        
        try:
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = datetime.utcnow()
            
            # Create agents
            agents = await workflow.execute_activity(
                create_decision_agents,
                agent_configs,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Validate each decision
            validation_results = []
            for decision in decisions:
                validation = await self._validate_decision(
                    agents, decision, context
                )
                validation_results.append(validation)
            
            # Generate validation report
            validation_report = await self._generate_validation_report(validation_results)
            
            task.result = {
                "validation_results": validation_results,
                "validation_report": validation_report
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            return task
            
        except Exception as e:
            logger.exception(f"Error in decision validation workflow: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise
    
    async def _validate_decision(
        self,
        agents: Dict[str, Any],
        decision: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate a single decision"""
        validation = {
            "requirement": decision.get("requirement"),
            "decision": decision.get("decision"),
            "validation_status": "valid",
            "issues": [],
            "recommendations": []
        }
        
        # Validate Buy decisions
        if decision.get("decision") == "buy":
            package = decision.get("selected_package")
            if not package:
                validation["validation_status"] = "invalid"
                validation["issues"].append("No package selected for Buy decision")
            
            # Check if package is still available
            try:
                # This would check if the package is still available
                pass
            except Exception as e:
                validation["validation_status"] = "invalid"
                validation["issues"].append(f"Package availability check failed: {e}")
        
        # Validate Build decisions
        elif decision.get("decision") == "build":
            # Check if custom implementation is feasible
            if not decision.get("integration_plan"):
                validation["recommendations"].append("Create detailed implementation plan")
        
        return validation
    
    async def _generate_validation_report(
        self,
        validation_results: List[Dict[str, Any]]
    ) -> str:
        """Generate validation report"""
        report = "# Decision Validation Report\n\n"
        
        valid_count = sum(1 for r in validation_results if r["validation_status"] == "valid")
        invalid_count = sum(1 for r in validation_results if r["validation_status"] == "invalid")
        
        report += f"""
## Summary
- **Total Decisions**: {len(validation_results)}
- **Valid Decisions**: {valid_count}
- **Invalid Decisions**: {invalid_count}
- **Validation Rate**: {valid_count / len(validation_results) * 100:.1f}%

## Detailed Results
"""
        
        for result in validation_results:
            report += f"""
### {result['requirement']}
- **Decision**: {result['decision']}
- **Status**: {result['validation_status'].upper()}
"""
            
            if result["issues"]:
                report += "**Issues:**\n"
                for issue in result["issues"]:
                    report += f"- {issue}\n"
            
            if result["recommendations"]:
                report += "**Recommendations:**\n"
                for rec in result["recommendations"]:
                    report += f"- {rec}\n"
            
            report += "\n"
        
        return report


class BuyVsBuildWorkflowFactory:
    """Factory for creating Buy vs. Build workflows"""
    
    @staticmethod
    def create_workflow(workflow_type: str):
        """Create a workflow based on type"""
        if workflow_type == "decision":
            return BuyVsBuildOrchestrator
        elif workflow_type == "validation":
            return DecisionValidationWorkflow
        else:
            raise ValueError(f"Unknown workflow type: {workflow_type}") 