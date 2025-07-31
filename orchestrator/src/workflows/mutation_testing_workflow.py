"""
Mutation Testing Workflow for Orchestrator AI.

This workflow integrates mutation testing with the QA process and provides
comprehensive mutation testing orchestration with performance optimization.
"""

import asyncio
import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from loguru import logger

from mcp_agent.workflows.workflow import Workflow
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..agents.mutation_testing_agent import MutationTestingAgent, MutationTestReport
from ..agents.test_quality_critic import TestQualityCriticAgent, TestQualityReport
from ..models.task import Task
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity
from ..agents.hitl_manager import HITLManagerAgent


class MutationTestingWorkflowConfig(BaseModel):
    """Configuration for mutation testing workflow."""
    enable_mutation_testing: bool = True
    min_mutation_score_threshold: float = 0.7
    max_mutations_per_file: int = 50
    parallel_execution: bool = True
    enable_caching: bool = True
    cache_duration_hours: int = 24
    intelligent_selection: bool = True
    auto_escalation: bool = True
    performance_monitoring: bool = True


class MutationTestingWorkflowResult(BaseModel):
    """Result of mutation testing workflow execution."""
    workflow_id: str
    target_file: str
    test_file: str
    mutation_report: Optional[MutationTestReport] = None
    quality_report: Optional[TestQualityReport] = None
    is_successful: bool = False
    execution_time: float = 0.0
    performance_metrics: Dict[str, Any] = Field(default_factory=dict)
    recommendations: List[str] = Field(default_factory=list)
    requires_human_review: bool = False
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class MutationTestingWorkflow(Workflow):
    """
    Workflow for comprehensive mutation testing integration.
    
    This workflow orchestrates mutation testing with the QA process,
    providing performance optimization and intelligent decision making.
    """
    
    def __init__(self, config: Optional[MutationTestingWorkflowConfig] = None):
        super().__init__(
            name="mutation_testing_workflow",
            llm_factory=AnthropicAugmentedLLM
        )
        
        self.config = config or MutationTestingWorkflowConfig()
        
        # Initialize agents
        self.mutation_agent = MutationTestingAgent()
        self.quality_critic = TestQualityCriticAgent()
        self.hitl_manager = HITLManagerAgent()
        
        # Performance tracking
        self.workflow_history: List[MutationTestingWorkflowResult] = []
        self.performance_stats: Dict[str, Any] = {
            "total_executions": 0,
            "successful_executions": 0,
            "average_execution_time": 0.0,
            "cache_hit_rate": 0.0,
            "human_review_rate": 0.0
        }

    async def execute_mutation_testing_workflow(
        self,
        target_file: str,
        test_file: str,
        task_context: Dict[str, Any]
    ) -> MutationTestingWorkflowResult:
        """
        Execute comprehensive mutation testing workflow.
        
        Args:
            target_file: Path to the target file to test
            test_file: Path to the test file
            task_context: Additional context for the task
            
        Returns:
            MutationTestingWorkflowResult with comprehensive results
        """
        workflow_id = f"mutation_workflow_{int(time.time())}"
        start_time = time.time()
        
        try:
            logger.info(f"Starting mutation testing workflow {workflow_id} for {target_file}")
            
            # Step 1: Run mutation testing
            mutation_report = None
            if self.config.enable_mutation_testing:
                mutation_report = await self._run_mutation_testing(target_file, test_file)
            
            # Step 2: Run comprehensive quality assessment
            quality_report = await self._run_quality_assessment(
                target_file, test_file, mutation_report, task_context
            )
            
            # Step 3: Analyze results and generate recommendations
            recommendations = await self._analyze_results_and_recommend(
                mutation_report, quality_report
            )
            
            # Step 4: Determine if human review is needed
            requires_human_review = await self._determine_human_review_needed(
                mutation_report, quality_report, recommendations
            )
            
            # Step 5: Calculate performance metrics
            execution_time = time.time() - start_time
            performance_metrics = self._calculate_workflow_performance_metrics(
                execution_time, mutation_report, quality_report
            )
            
            # Step 6: Create workflow result
            result = MutationTestingWorkflowResult(
                workflow_id=workflow_id,
                target_file=target_file,
                test_file=test_file,
                mutation_report=mutation_report,
                quality_report=quality_report,
                is_successful=True,
                execution_time=execution_time,
                performance_metrics=performance_metrics,
                recommendations=recommendations,
                requires_human_review=requires_human_review
            )
            
            # Step 7: Update performance stats
            self._update_performance_stats(result)
            
            # Step 8: Store workflow history
            self.workflow_history.append(result)
            
            # Step 9: Trigger human review if needed
            if requires_human_review and self.config.auto_escalation:
                await self._trigger_human_review(result)
            
            logger.info(f"Mutation testing workflow {workflow_id} completed successfully")
            return result
            
        except Exception as e:
            logger.exception(f"Mutation testing workflow {workflow_id} failed")
            execution_time = time.time() - start_time
            
            return MutationTestingWorkflowResult(
                workflow_id=workflow_id,
                target_file=target_file,
                test_file=test_file,
                is_successful=False,
                execution_time=execution_time,
                recommendations=[f"Workflow failed: {str(e)}"],
                requires_human_review=True
            )

    async def _run_mutation_testing(self, target_file: str, test_file: str) -> Optional[MutationTestReport]:
        """Run mutation testing with performance optimization."""
        try:
            logger.info(f"Running mutation testing for {target_file}")
            
            # Configure mutation agent with workflow settings
            self.mutation_agent.max_mutations_per_file = self.config.max_mutations_per_file
            self.mutation_agent.enable_caching = self.config.enable_caching
            self.mutation_agent.cache_duration_hours = self.config.cache_duration_hours
            self.mutation_agent.intelligent_mutation_selection = self.config.intelligent_selection
            
            # Run mutation testing
            report = await self.mutation_agent.run_mutation_testing(target_file, test_file)
            
            logger.info(f"Mutation testing completed: score={report.mutation_score:.2f}")
            return report
            
        except Exception as e:
            logger.error(f"Mutation testing failed: {e}")
            return None

    async def _run_quality_assessment(
        self,
        target_file: str,
        test_file: str,
        mutation_report: Optional[MutationTestReport],
        task_context: Dict[str, Any]
    ) -> Optional[TestQualityReport]:
        """Run comprehensive quality assessment including mutation testing results."""
        try:
            logger.info(f"Running quality assessment for {target_file}")
            
            # Read test and target code
            test_code = await self._read_file(test_file)
            target_code = await self._read_file(target_file)
            
            if not test_code or not target_code:
                logger.error("Failed to read test or target code")
                return None
            
            # Run comprehensive quality assessment
            quality_report = await self.quality_critic.evaluate_test_quality(
                test_code=test_code,
                target_code=target_code,
                task_context=task_context
            )
            
            # If we have mutation testing results, enhance the quality report
            if mutation_report:
                quality_report.metrics.mutation_score = mutation_report.mutation_score
                quality_report.mutation_test_report = mutation_report
                
                # Update quality assessment based on mutation score
                if mutation_report.mutation_score < self.config.min_mutation_score_threshold:
                    quality_report.is_sufficient = False
                    quality_report.requires_human_review = True
            
            logger.info(f"Quality assessment completed: sufficient={quality_report.is_sufficient}")
            return quality_report
            
        except Exception as e:
            logger.error(f"Quality assessment failed: {e}")
            return None

    async def _analyze_results_and_recommend(
        self,
        mutation_report: Optional[MutationTestReport],
        quality_report: Optional[TestQualityReport]
    ) -> List[str]:
        """Analyze results and generate comprehensive recommendations."""
        recommendations = []
        
        # Add mutation testing recommendations
        if mutation_report:
            if mutation_report.mutation_score < self.config.min_mutation_score_threshold:
                recommendations.append(f"Mutation score ({mutation_report.mutation_score:.2%}) is below threshold ({self.config.min_mutation_score_threshold:.2%})")
                recommendations.append("Consider adding more specific test cases to detect mutations")
            
            if mutation_report.recommendations:
                recommendations.extend(mutation_report.recommendations)
        
        # Add quality assessment recommendations
        if quality_report:
            if not quality_report.is_sufficient:
                recommendations.append("Test quality is insufficient - review and improve test cases")
            
            if quality_report.recommendations:
                recommendations.extend(quality_report.recommendations)
        
        # Add performance recommendations
        if mutation_report and mutation_report.performance_metrics:
            perf_metrics = mutation_report.performance_metrics
            if perf_metrics.get("parallel_efficiency", 0) < 50:
                recommendations.append("Consider increasing parallel execution for better performance")
            
            if perf_metrics.get("mutations_per_second", 0) < 1:
                recommendations.append("Test execution is slow - optimize test setup and teardown")
        
        return recommendations

    async def _determine_human_review_needed(
        self,
        mutation_report: Optional[MutationTestReport],
        quality_report: Optional[TestQualityReport],
        recommendations: List[str]
    ) -> bool:
        """Determine if human review is needed based on results."""
        # Check mutation testing results
        if mutation_report:
            if mutation_report.mutation_score < self.config.min_mutation_score_threshold:
                return True
            
            if mutation_report.quality_assessment in ["poor", "fair"]:
                return True
        
        # Check quality assessment results
        if quality_report:
            if quality_report.requires_human_review:
                return True
            
            if not quality_report.is_sufficient:
                return True
        
        # Check number of recommendations
        if len(recommendations) > 5:
            return True
        
        return False

    async def _trigger_human_review(self, result: MutationTestingWorkflowResult) -> None:
        """Trigger human review for the workflow result."""
        try:
            request = HITLRequest(
                request_type=HITLRequestType.REVIEW,
                title=f"Mutation Testing Review - {result.target_file}",
                description=f"""
                Mutation testing workflow requires human review.
                
                Workflow ID: {result.workflow_id}
                Target File: {result.target_file}
                Test File: {result.test_file}
                
                Mutation Score: {result.mutation_report.mutation_score if result.mutation_report else 'N/A'}
                Quality Assessment: {result.quality_report.quality_assessment if result.quality_report else 'N/A'}
                Execution Time: {result.execution_time:.2f}s
                
                Recommendations:
                {chr(10).join(result.recommendations)}
                
                Please review the mutation testing results and quality assessment.
                """,
                severity=HITLRequestSeverity.MEDIUM,
                urgency="normal",
                context={
                    "workflow_id": result.workflow_id,
                    "target_file": result.target_file,
                    "mutation_score": result.mutation_report.mutation_score if result.mutation_report else 0.0,
                    "quality_assessment": result.quality_report.quality_assessment if result.quality_report else "unknown"
                }
            )
            
            await self.hitl_manager.create_request(request)
            logger.info(f"Human review triggered for workflow {result.workflow_id}")
            
        except Exception as e:
            logger.error(f"Failed to trigger human review: {e}")

    def _calculate_workflow_performance_metrics(
        self,
        execution_time: float,
        mutation_report: Optional[MutationTestReport],
        quality_report: Optional[TestQualityReport]
    ) -> Dict[str, Any]:
        """Calculate performance metrics for the workflow."""
        metrics = {
            "workflow_execution_time": execution_time,
            "mutation_testing_time": mutation_report.execution_time if mutation_report else 0.0,
            "quality_assessment_time": execution_time - (mutation_report.execution_time if mutation_report else 0.0)
        }
        
        # Add mutation testing performance metrics
        if mutation_report and mutation_report.performance_metrics:
            metrics.update(mutation_report.performance_metrics)
        
        return metrics

    def _update_performance_stats(self, result: MutationTestingWorkflowResult) -> None:
        """Update workflow performance statistics."""
        self.performance_stats["total_executions"] += 1
        
        if result.is_successful:
            self.performance_stats["successful_executions"] += 1
        
        # Update average execution time
        total_executions = self.performance_stats["total_executions"]
        current_avg = self.performance_stats["average_execution_time"]
        new_avg = ((current_avg * (total_executions - 1)) + result.execution_time) / total_executions
        self.performance_stats["average_execution_time"] = new_avg
        
        # Update cache hit rate
        if result.mutation_report and result.mutation_report.performance_metrics.get("cached", False):
            cache_hits = self.performance_stats.get("cache_hits", 0) + 1
            self.performance_stats["cache_hits"] = cache_hits
            self.performance_stats["cache_hit_rate"] = cache_hits / total_executions
        
        # Update human review rate
        if result.requires_human_review:
            human_reviews = self.performance_stats.get("human_reviews", 0) + 1
            self.performance_stats["human_reviews"] = human_reviews
            self.performance_stats["human_review_rate"] = human_reviews / total_executions

    async def _read_file(self, file_path: str) -> Optional[str]:
        """Read file content."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read file {file_path}: {e}")
            return None

    async def get_workflow_statistics(self) -> Dict[str, Any]:
        """Get comprehensive workflow statistics."""
        if not self.workflow_history:
            return {"message": "No workflow history available"}
        
        stats = {
            "total_workflows": len(self.workflow_history),
            "successful_workflows": sum(1 for w in self.workflow_history if w.is_successful),
            "average_execution_time": sum(w.execution_time for w in self.workflow_history) / len(self.workflow_history),
            "human_review_rate": sum(1 for w in self.workflow_history if w.requires_human_review) / len(self.workflow_history),
            "average_mutation_score": 0.0,
            "quality_distribution": {},
            "recent_workflows": []
        }
        
        # Calculate average mutation score
        mutation_scores = [w.mutation_report.mutation_score for w in self.workflow_history 
                          if w.mutation_report]
        if mutation_scores:
            stats["average_mutation_score"] = sum(mutation_scores) / len(mutation_scores)
        
        # Quality distribution
        for workflow in self.workflow_history:
            if workflow.quality_report:
                quality = workflow.quality_report.quality_assessment
                stats["quality_distribution"][quality] = stats["quality_distribution"].get(quality, 0) + 1
        
        # Recent workflows (last 10)
        recent_workflows = sorted(self.workflow_history, key=lambda x: x.timestamp, reverse=True)[:10]
        stats["recent_workflows"] = [
            {
                "workflow_id": w.workflow_id,
                "target_file": w.target_file,
                "mutation_score": w.mutation_report.mutation_score if w.mutation_report else 0.0,
                "quality_assessment": w.quality_report.quality_assessment if w.quality_report else "unknown",
                "execution_time": w.execution_time,
                "requires_human_review": w.requires_human_review,
                "timestamp": w.timestamp.isoformat()
            }
            for w in recent_workflows
        ]
        
        return stats

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the mutation testing workflow."""
        # Parse task input to extract file paths and context
        try:
            # This would typically parse the task input to extract target_file, test_file, and context
            # For now, return a message indicating the workflow is ready
            return "Mutation Testing Workflow is ready. Use execute_mutation_testing_workflow() method with target_file, test_file, and task_context parameters."
        except Exception as e:
            return f"Error executing mutation testing workflow: {str(e)}" 