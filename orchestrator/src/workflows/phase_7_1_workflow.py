"""
Phase 7.1 Workflow: Critical Missing Components Implementation

This workflow integrates all Phase 7.1 components:
1. Classifier Agent System for dynamic model selection
2. Cost-Monitoring-Agent for LLM token usage tracking
3. Task-Complexity-Classifier for orchestration overhead optimization
4. Post-Mortem Agent and strategic adaptation loop
5. Mutation testing integration for test effectiveness evaluation
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskComplexity, TaskType, CostMetrics
from ..agents.classifier_agent import ClassifierAgent, ClassificationResult, ModelType
from ..agents.cost_monitor import CostMonitorAgent, BudgetConfig, BudgetPeriod
from ..agents.task_complexity_classifier import TaskComplexityClassifier, ComplexityAnalysis, OrchestrationLevel
from ..agents.post_mortem_agent import PostMortemAgent, FailureType, FailureSeverity
from ..agents.mutation_testing_agent import MutationTestingAgent, MutationTestReport


class Phase71WorkflowInput(BaseModel):
    """Input for Phase 7.1 workflow"""
    task: Task
    enable_classification: bool = True
    enable_cost_monitoring: bool = True
    enable_complexity_analysis: bool = True
    enable_mutation_testing: bool = False
    budget_config: Optional[BudgetConfig] = None


class Phase71WorkflowOutput(BaseModel):
    """Output from Phase 7.1 workflow"""
    task_id: str
    classification_result: Optional[ClassificationResult] = None
    complexity_analysis: Optional[ComplexityAnalysis] = None
    cost_metrics: Optional[CostMetrics] = None
    mutation_report: Optional[MutationTestReport] = None
    recommendations: List[str] = Field(default_factory=list)
    execution_time: float = 0.0
    success: bool = True
    error_message: Optional[str] = None


@workflow.defn
class Phase71Workflow:
    """
    Phase 7.1 Workflow for critical missing components implementation.
    
    This workflow orchestrates the execution of all Phase 7.1 components
    to provide comprehensive task analysis, cost monitoring, and quality assessment.
    """
    
    @workflow.run
    async def run(self, input_data: Phase71WorkflowInput) -> Phase71WorkflowOutput:
        """Main workflow execution."""
        start_time = time.time()
        
        try:
            # Initialize agents
            classifier_agent = ClassifierAgent()
            cost_monitor = CostMonitorAgent()
            complexity_classifier = TaskComplexityClassifier()
            post_mortem_agent = PostMortemAgent()
            mutation_agent = MutationTestingAgent()
            
            # Set up budget configuration if provided
            if input_data.budget_config:
                await cost_monitor.set_budget_config(input_data.budget_config)
            
            # Register task for cost monitoring
            await cost_monitor.register_task(input_data.task)
            
            # Step 1: Task Classification (Dynamic Model Selection)
            classification_result = None
            if input_data.enable_classification:
                classification_result = await workflow.execute_activity(
                    classify_task_activity,
                    input_data.task,
                    start_to_close_timeout=timedelta(minutes=5),
                    retry_policy=RetryPolicy(maximum_attempts=3)
                )
                
                # Update task with classification results
                input_data.task.complexity = classification_result.complexity
                input_data.task.task_type = TaskType(classification_result.recommended_model.value)
                input_data.task.recommended_model = classification_result.recommended_model.value
                input_data.task.requires_orchestration = classification_result.requires_orchestration
            
            # Step 2: Task Complexity Analysis (Orchestration Optimization)
            complexity_analysis = None
            if input_data.enable_complexity_analysis:
                complexity_analysis = await workflow.execute_activity(
                    analyze_complexity_activity,
                    input_data.task,
                    start_to_close_timeout=timedelta(minutes=3),
                    retry_policy=RetryPolicy(maximum_attempts=3)
                )
            
            # Step 3: Cost Monitoring and Budget Management
            cost_metrics = None
            if input_data.enable_cost_monitoring:
                # Estimate cost based on classification
                if classification_result:
                    cost_metrics = CostMetrics(
                        llm_tokens_used=classification_result.estimated_tokens,
                        estimated_cost_usd=classification_result.estimated_cost_usd,
                        model_used=classification_result.recommended_model.value
                    )
                    
                    # Update cost monitoring
                    await cost_monitor.update_task_cost(input_data.task.id, cost_metrics)
                    
                    # Check budget status
                    budget_status = await cost_monitor.get_budget_status()
                    workflow.logger.info(f"Budget status: {budget_status}")
            
            # Step 4: Mutation Testing (if enabled and applicable)
            mutation_report = None
            if input_data.enable_mutation_testing and input_data.task.task_type == TaskType.TESTING:
                # This would typically be triggered for test-related tasks
                mutation_report = await workflow.execute_activity(
                    run_mutation_testing_activity,
                    input_data.task,
                    start_to_close_timeout=timedelta(minutes=10),
                    retry_policy=RetryPolicy(maximum_attempts=2)
                )
            
            # Step 5: Generate Recommendations
            recommendations = await workflow.execute_activity(
                generate_recommendations_activity,
                input_data.task,
                classification_result,
                complexity_analysis,
                cost_metrics,
                mutation_report,
                start_to_close_timeout=timedelta(minutes=2)
            )
            
            # Step 6: Post-Mortem Analysis (if needed)
            if not input_data.task.is_within_budget() or (mutation_report and mutation_report.mutation_score < 0.7):
                await workflow.execute_activity(
                    trigger_post_mortem_activity,
                    {
                        "task_id": input_data.task.id,
                        "cost_overrun": not input_data.task.is_within_budget(),
                        "low_mutation_score": mutation_report.mutation_score < 0.7 if mutation_report else False,
                        "affected_tasks": [input_data.task.id],
                        "affected_agents": [input_data.task.assigned_agent_id] if input_data.task.assigned_agent_id else []
                    },
                    start_to_close_timeout=timedelta(minutes=5)
                )
            
            execution_time = time.time() - start_time
            
            return Phase71WorkflowOutput(
                task_id=input_data.task.id,
                classification_result=classification_result,
                complexity_analysis=complexity_analysis,
                cost_metrics=cost_metrics,
                mutation_report=mutation_report,
                recommendations=recommendations,
                execution_time=execution_time,
                success=True
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.exception(f"Phase 7.1 workflow failed for task {input_data.task.id}")
            
            # Trigger post-mortem for workflow failure
            try:
                await workflow.execute_activity(
                    trigger_post_mortem_activity,
                    {
                        "task_id": input_data.task.id,
                        "system_failure": True,
                        "error_message": str(e),
                        "affected_tasks": [input_data.task.id],
                        "affected_agents": ["phase_7_1_workflow"]
                    },
                    start_to_close_timeout=timedelta(minutes=5)
                )
            except:
                pass  # Don't let post-mortem failure affect main workflow
            
            return Phase71WorkflowOutput(
                task_id=input_data.task.id,
                execution_time=execution_time,
                success=False,
                error_message=str(e)
            )


@activity.defn
async def classify_task_activity(task: Task) -> ClassificationResult:
    """Activity for task classification."""
    classifier = ClassifierAgent()
    return await classifier.classify_task(task)


@activity.defn
async def analyze_complexity_activity(task: Task) -> ComplexityAnalysis:
    """Activity for task complexity analysis."""
    complexity_classifier = TaskComplexityClassifier()
    return await complexity_classifier.analyze_complexity(task)


@activity.defn
async def run_mutation_testing_activity(task: Task) -> MutationTestReport:
    """Activity for mutation testing."""
    mutation_agent = MutationTestingAgent()
    
    # This would typically be determined by the task context
    # For now, we'll use placeholder files
    target_file = f"src/{task.id}.py"
    test_file = f"tests/test_{task.id}.py"
    
    return await mutation_agent.run_mutation_testing(target_file, test_file)


@activity.defn
async def generate_recommendations_activity(
    task: Task,
    classification_result: Optional[ClassificationResult],
    complexity_analysis: Optional[ComplexityAnalysis],
    cost_metrics: Optional[CostMetrics],
    mutation_report: Optional[MutationTestReport]
) -> List[str]:
    """Activity for generating comprehensive recommendations."""
    recommendations = []
    
    # Classification-based recommendations
    if classification_result:
        if classification_result.should_escalate_to_hitl:
            recommendations.append("Task should be escalated to human-in-the-loop for review")
        
        if classification_result.estimated_cost_usd > 5.0:
            recommendations.append("High estimated cost - consider task decomposition or alternative approaches")
        
        if classification_result.risk_level in ["high", "critical"]:
            recommendations.append("High-risk task - implement additional safety measures and monitoring")
    
    # Complexity-based recommendations
    if complexity_analysis:
        if complexity_analysis.orchestration_level == OrchestrationLevel.DIRECT_EXECUTION:
            recommendations.append("Task can be executed directly without full orchestration")
        elif complexity_analysis.orchestration_level == OrchestrationLevel.SIMPLE_DELEGATION:
            recommendations.append("Use simple delegation instead of full orchestration")
        
        if complexity_analysis.risk_assessment == "high":
            recommendations.append("High risk of bypassing orchestration - consider full orchestration")
    
    # Cost-based recommendations
    if cost_metrics:
        if cost_metrics.estimated_cost_usd > 10.0:
            recommendations.append("Very high cost - implement strict budget controls")
        
        if not task.is_within_budget():
            recommendations.append("Task exceeds budget limits - require approval or reduce scope")
    
    # Mutation testing recommendations
    if mutation_report:
        recommendations.extend(mutation_report.recommendations)
        
        if mutation_report.mutation_score < 0.7:
            recommendations.append("Low test effectiveness - improve test coverage and quality")
    
    # General recommendations based on task characteristics
    if task.task_type == TaskType.DEPLOYMENT:
        recommendations.append("Deployment task - implement rollback procedures and monitoring")
    
    if task.task_type == TaskType.SECURITY_VIOLATION:
        recommendations.append("Security-related task - implement additional security reviews")
    
    if len(task.success_criteria) > 10:
        recommendations.append("Complex task with many success criteria - consider breaking down")
    
    return recommendations


@activity.defn
async def trigger_post_mortem_activity(failure_data: Dict[str, Any]) -> None:
    """Activity for triggering post-mortem analysis."""
    post_mortem_agent = PostMortemAgent()
    await post_mortem_agent.trigger_post_mortem(failure_data)


class Phase71Orchestrator:
    """
    Phase 7.1 Orchestrator for managing critical missing components.
    
    This orchestrator provides a high-level interface for managing all Phase 7.1
    components and their interactions.
    """
    
    def __init__(self):
        self.classifier_agent = ClassifierAgent()
        self.cost_monitor = CostMonitorAgent()
        self.complexity_classifier = TaskComplexityClassifier()
        self.post_mortem_agent = PostMortemAgent()
        self.mutation_agent = MutationTestingAgent()
    
    async def process_task(self, task: Task, **kwargs) -> Phase71WorkflowOutput:
        """
        Process a task through all Phase 7.1 components.
        
        Args:
            task: The task to process
            **kwargs: Additional configuration options
            
        Returns:
            Phase71WorkflowOutput with comprehensive analysis
        """
        # Create workflow input
        input_data = Phase71WorkflowInput(
            task=task,
            enable_classification=kwargs.get('enable_classification', True),
            enable_cost_monitoring=kwargs.get('enable_cost_monitoring', True),
            enable_complexity_analysis=kwargs.get('enable_complexity_analysis', True),
            enable_mutation_testing=kwargs.get('enable_mutation_testing', False),
            budget_config=kwargs.get('budget_config')
        )
        
        # Execute workflow
        # In a real implementation, this would use Temporal client
        # For now, we'll simulate the workflow execution
        return await self._simulate_workflow_execution(input_data)
    
    async def _simulate_workflow_execution(self, input_data: Phase71WorkflowInput) -> Phase71WorkflowOutput:
        """Simulate workflow execution for testing purposes."""
        start_time = time.time()
        
        try:
            # Step 1: Task Classification
            classification_result = None
            if input_data.enable_classification:
                classification_result = await self.classifier_agent.classify_task(input_data.task)
            
            # Step 2: Complexity Analysis
            complexity_analysis = None
            if input_data.enable_complexity_analysis:
                complexity_analysis = await self.complexity_classifier.analyze_complexity(input_data.task)
            
            # Step 3: Cost Monitoring
            cost_metrics = None
            if input_data.enable_cost_monitoring:
                if classification_result:
                    cost_metrics = CostMetrics(
                        llm_tokens_used=classification_result.estimated_tokens,
                        estimated_cost_usd=classification_result.estimated_cost_usd,
                        model_used=classification_result.recommended_model.value
                    )
                    await self.cost_monitor.update_task_cost(input_data.task.id, cost_metrics)
            
            # Step 4: Mutation Testing
            mutation_report = None
            if input_data.enable_mutation_testing:
                # Simulate mutation testing
                mutation_report = MutationTestReport(
                    test_id=f"test_{input_data.task.id}",
                    target_file=f"src/{input_data.task.id}.py",
                    mutation_score=0.8,
                    quality_assessment="good"
                )
            
            # Step 5: Generate Recommendations
            recommendations = await self._generate_recommendations(
                input_data.task, classification_result, complexity_analysis, cost_metrics, mutation_report
            )
            
            execution_time = time.time() - start_time
            
            return Phase71WorkflowOutput(
                task_id=input_data.task.id,
                classification_result=classification_result,
                complexity_analysis=complexity_analysis,
                cost_metrics=cost_metrics,
                mutation_report=mutation_report,
                recommendations=recommendations,
                execution_time=execution_time,
                success=True
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.exception(f"Phase 7.1 orchestration failed for task {input_data.task.id}")
            
            return Phase71WorkflowOutput(
                task_id=input_data.task.id,
                execution_time=execution_time,
                success=False,
                error_message=str(e)
            )
    
    async def _generate_recommendations(
        self,
        task: Task,
        classification_result: Optional[ClassificationResult],
        complexity_analysis: Optional[ComplexityAnalysis],
        cost_metrics: Optional[CostMetrics],
        mutation_report: Optional[MutationTestReport]
    ) -> List[str]:
        """Generate recommendations based on all analysis results."""
        recommendations = []
        
        # Classification recommendations
        if classification_result:
            if classification_result.should_escalate_to_hitl:
                recommendations.append("Escalate to human-in-the-loop for review")
            
            if classification_result.estimated_cost_usd > 5.0:
                recommendations.append("High cost - consider task decomposition")
        
        # Complexity recommendations
        if complexity_analysis:
            if complexity_analysis.orchestration_level != OrchestrationLevel.FULL_ORCHESTRATION:
                recommendations.append(f"Use {complexity_analysis.orchestration_level.value} instead of full orchestration")
        
        # Cost recommendations
        if cost_metrics and cost_metrics.estimated_cost_usd > 10.0:
            recommendations.append("Very high cost - implement budget controls")
        
        # Mutation testing recommendations
        if mutation_report and mutation_report.mutation_score < 0.7:
            recommendations.append("Low test effectiveness - improve test coverage")
        
        return recommendations
    
    async def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status for all Phase 7.1 components."""
        status = {
            "cost_monitoring": await self.cost_monitor.get_cost_summary(),
            "budget_status": await self.cost_monitor.get_budget_status(),
            "failure_patterns": await self.post_mortem_agent.get_failure_patterns(),
            "adaptation_status": await self.post_mortem_agent.get_adaptation_status(),
            "mutation_statistics": await self.mutation_agent.get_mutation_statistics()
        }
        
        return status
    
    async def configure_budget(self, budget_config: BudgetConfig) -> None:
        """Configure budget for cost monitoring."""
        await self.cost_monitor.set_budget_config(budget_config)
    
    async def trigger_post_mortem(self, failure_data: Dict[str, Any]) -> None:
        """Trigger post-mortem analysis."""
        await self.post_mortem_agent.trigger_post_mortem(failure_data) 