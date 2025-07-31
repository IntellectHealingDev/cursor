"""
Reporting Engine for Phase 10.2.2.

This module provides a comprehensive reporting engine that generates
detailed analytics reports for the Orchestrator AI dashboard.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
import json
import csv
import io
from pathlib import Path

from loguru import logger

from ..models.reporting import (
    ReportType, ReportFormat, ReportPeriod, ReportStatus, ReportRequest,
    ReportJob, ComprehensiveReport, TaskAnalysisReport, PerformanceAnalysisReport,
    ResourceUsageReport, AlertAnalysisReport, InterventionAnalysisReport,
    CostAnalysisReport, AgentPerformanceReport, WorkflowEfficiencyReport,
    ReportContext
)
from ..models.dashboard import DashboardMetrics, Intervention, TaskSummary
from ..models.monitoring import Alert, SystemHealth, PerformanceMetrics, ResourceUsage


class ReportingEngine:
    """
    Comprehensive reporting engine for generating analytics reports.
    
    This engine provides advanced reporting capabilities including:
    - Task analysis and performance metrics
    - Resource usage and cost analysis
    - Alert and intervention analysis
    - Agent performance evaluation
    - Workflow efficiency assessment
    - Comprehensive project reports
    """
    
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.active_jobs: Dict[str, ReportJob] = {}
        self.report_history: List[ReportJob] = []
        self.is_running = False
        
        logger.info(f"Reporting Engine initialized for project {project_id}")
    
    async def start(self):
        """Start the reporting engine"""
        try:
            self.is_running = True
            logger.info("Reporting Engine started successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to start Reporting Engine: {e}")
            return False
    
    async def stop(self):
        """Stop the reporting engine"""
        try:
            self.is_running = False
            logger.info("Reporting Engine stopped successfully")
        except Exception as e:
            logger.error(f"Error during Reporting Engine shutdown: {e}")
    
    async def generate_report(self, request: ReportRequest, user_id: str = "system") -> str:
        """Generate a report based on the request"""
        try:
            # Create report job
            job_id = f"report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{request.report_type}"
            job = ReportJob(
                job_id=job_id,
                request=request,
                status=ReportStatus.PENDING,
                created_at=datetime.utcnow(),
                generated_by=user_id
            )
            
            self.active_jobs[job_id] = job
            
            # Start report generation
            asyncio.create_task(self._generate_report_async(job))
            
            logger.info(f"Started report generation: {job_id}")
            return job_id
            
        except Exception as e:
            logger.error(f"Failed to start report generation: {e}")
            raise
    
    async def _generate_report_async(self, job: ReportJob):
        """Asynchronously generate a report"""
        try:
            job.status = ReportStatus.GENERATING
            job.started_at = datetime.utcnow()
            
            # Determine time period
            period_start, period_end = await self._calculate_period(job.request)
            
            # Get metrics data (this would come from the dashboard workflow)
            # For now, we'll create sample data
            metrics = await self._get_metrics_data(period_start, period_end)
            
            # Create report context
            context = ReportContext(
                project_id=self.project_id,
                period_start=period_start,
                period_end=period_end,
                metrics=metrics,
                user_id=job.generated_by
            )
            
            # Generate report based on type
            if job.request.report_type == ReportType.COMPREHENSIVE:
                report = await self._generate_comprehensive_report(context)
            elif job.request.report_type == ReportType.TASK_ANALYSIS:
                report = await self._generate_task_analysis_report(context)
            elif job.request.report_type == ReportType.PERFORMANCE_REPORT:
                report = await self._generate_performance_report(context)
            elif job.request.report_type == ReportType.RESOURCE_USAGE:
                report = await self._generate_resource_usage_report(context)
            elif job.request.report_type == ReportType.ALERT_ANALYSIS:
                report = await self._generate_alert_analysis_report(context)
            elif job.request.report_type == ReportType.INTERVENTION_HISTORY:
                report = await self._generate_intervention_analysis_report(context)
            elif job.request.report_type == ReportType.COST_ANALYSIS:
                report = await self._generate_cost_analysis_report(context)
            elif job.request.report_type == ReportType.AGENT_PERFORMANCE:
                report = await self._generate_agent_performance_report(context)
            elif job.request.report_type == ReportType.WORKFLOW_EFFICIENCY:
                report = await self._generate_workflow_efficiency_report(context)
            else:
                raise ValueError(f"Unsupported report type: {job.request.report_type}")
            
            # Convert to requested format
            formatted_report = await self._format_report(report, job.request.format)
            
            # Update job status
            job.status = ReportStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            job.progress = 100.0
            job.result = {
                "report": formatted_report,
                "metadata": {
                    "report_type": job.request.report_type,
                    "format": job.request.format,
                    "period_start": period_start.isoformat(),
                    "period_end": period_end.isoformat(),
                    "generated_at": job.completed_at.isoformat()
                }
            }
            
            # Move to history
            self.report_history.append(job)
            if job.job_id in self.active_jobs:
                del self.active_jobs[job.job_id]
            
            logger.info(f"Report generation completed: {job.job_id}")
            
        except Exception as e:
            logger.error(f"Error generating report {job.job_id}: {e}")
            job.status = ReportStatus.FAILED
            job.completed_at = datetime.utcnow()
            job.error_message = str(e)
    
    async def _calculate_period(self, request: ReportRequest) -> tuple[datetime, datetime]:
        """Calculate the time period for the report"""
        end_time = datetime.utcnow()
        
        if request.period == ReportPeriod.HOURLY:
            start_time = end_time - timedelta(hours=1)
        elif request.period == ReportPeriod.DAILY:
            start_time = end_time - timedelta(days=1)
        elif request.period == ReportPeriod.WEEKLY:
            start_time = end_time - timedelta(weeks=1)
        elif request.period == ReportPeriod.MONTHLY:
            start_time = end_time - timedelta(days=30)
        elif request.period == ReportPeriod.CUSTOM:
            if request.custom_start and request.custom_end:
                start_time = request.custom_start
                end_time = request.custom_end
            else:
                start_time = end_time - timedelta(days=1)
        else:
            start_time = end_time - timedelta(days=1)
        
        return start_time, end_time
    
    async def _get_metrics_data(self, start_time: datetime, end_time: datetime) -> DashboardMetrics:
        """Get metrics data for the specified time period"""
        # This would integrate with the dashboard workflow to get actual data
        # For now, return sample data
        from ..models.dashboard import (
            ProjectSummary, TaskSummary, PerformanceSummary, ResourceSummary,
            AlertSummary, DashboardMetrics
        )
        from ..models.task import TaskStatus
        
        # Create sample project summary
        project_summary = ProjectSummary(
            project_id=self.project_id,
            project_name="Sample Project",
            description="Sample project for reporting",
            status="in_progress",
            total_tasks=100,
            completed_tasks=65,
            in_progress_tasks=25,
            failed_tasks=5,
            blocked_tasks=5,
            overall_progress=65.0,
            created_at=start_time,
            updated_at=end_time,
            active_agents=8,
            active_workflows=3,
            critical_alerts=2
        )
        
        # Create sample task summaries
        task_summaries = [
            TaskSummary(
                task_id="task-001",
                description="Sample task 1",
                status=TaskStatus.COMPLETED,
                progress=100.0,
                assigned_agent="agent-1",
                created_at=start_time,
                updated_at=end_time,
                priority="high"
            ),
            TaskSummary(
                task_id="task-002",
                description="Sample task 2",
                status=TaskStatus.IN_PROGRESS,
                progress=75.0,
                assigned_agent="agent-2",
                created_at=start_time,
                updated_at=end_time,
                priority="medium"
            )
        ]
        
        # Create sample performance summaries
        performance_summaries = [
            PerformanceSummary(
                component="orchestrator",
                response_time_avg=150.0,
                throughput=100.0,
                error_rate=2.5,
                success_rate=97.5,
                last_check=end_time,
                status="healthy"
            )
        ]
        
        # Create sample resource summaries
        resource_summaries = [
            ResourceSummary(
                resource_type="CPU",
                current_usage=45.0,
                usage_percentage=45.0,
                unit="%",
                limit=100.0,
                available=55.0,
                last_updated=end_time,
                trend="stable"
            )
        ]
        
        # Create sample alert summary
        alert_summary = AlertSummary(
            total_alerts=10,
            critical_alerts=2,
            error_alerts=3,
            warning_alerts=5,
            active_alerts=3
        )
        
        # Create sample interventions
        recent_interventions = [
            Intervention(
                id="int-001",
                type="task_priority_change",
                title="Priority change for task-001",
                description="Changed priority of task-001 to high",
                status="completed",
                requested_by="user-1",
                requested_at=start_time,
                completed_at=end_time,
                target_component="task",
                target_id="task-001"
            )
        ]
        
        return DashboardMetrics(
            project_summary=project_summary,
            task_summaries=task_summaries,
            performance_summaries=performance_summaries,
            resource_summaries=resource_summaries,
            alert_summary=alert_summary,
            recent_interventions=recent_interventions
        )
    
    async def _generate_comprehensive_report(self, context: ReportContext) -> ComprehensiveReport:
        """Generate a comprehensive report"""
        # Generate all individual reports
        task_analysis = await self._generate_task_analysis_report(context)
        performance_analysis = await self._generate_performance_report(context)
        resource_usage = await self._generate_resource_usage_report(context)
        alert_analysis = await self._generate_alert_analysis_report(context)
        intervention_analysis = await self._generate_intervention_analysis_report(context)
        cost_analysis = await self._generate_cost_analysis_report(context)
        agent_performance = await self._generate_agent_performance_report(context)
        workflow_efficiency = await self._generate_workflow_efficiency_report(context)
        
        # Create executive summary
        executive_summary = {
            "project_status": context.metrics.project_summary.status,
            "overall_progress": context.metrics.project_summary.overall_progress,
            "total_tasks": context.metrics.project_summary.total_tasks,
            "completed_tasks": context.metrics.project_summary.completed_tasks,
            "active_agents": context.metrics.project_summary.active_agents,
            "critical_alerts": context.metrics.project_summary.critical_alerts,
            "key_metrics": {
                "task_success_rate": task_analysis.task_success_rate,
                "performance_score": performance_analysis.overall_performance_score,
                "resource_health": resource_usage.overall_resource_health,
                "intervention_success_rate": intervention_analysis.intervention_success_rate
            }
        }
        
        # Generate recommendations
        key_recommendations = []
        priority_actions = []
        
        if task_analysis.task_failure_rate > 0.1:
            key_recommendations.append("High task failure rate detected - review task assignments and agent capabilities")
            priority_actions.append("Investigate failed tasks and implement corrective measures")
        
        if performance_analysis.overall_performance_score < 0.8:
            key_recommendations.append("Performance below target - optimize resource allocation")
            priority_actions.append("Review performance bottlenecks and implement optimizations")
        
        if resource_usage.overall_resource_health == "critical":
            key_recommendations.append("Critical resource usage - scale up infrastructure")
            priority_actions.append("Immediate resource scaling required")
        
        # Risk assessment
        risk_assessment = {
            "overall_risk": "medium",
            "risk_factors": [
                {"factor": "Task failures", "severity": "medium", "probability": "high"},
                {"factor": "Resource constraints", "severity": "high", "probability": "low"},
                {"factor": "Performance degradation", "severity": "medium", "probability": "medium"}
            ]
        }
        
        return ComprehensiveReport(
            report_id=f"comprehensive_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
            project_id=self.project_id,
            generated_at=datetime.utcnow(),
            report_period=ReportPeriod.DAILY,
            period_start=context.period_start,
            period_end=context.period_end,
            executive_summary=executive_summary,
            task_analysis=task_analysis,
            performance_analysis=performance_analysis,
            resource_usage=resource_usage,
            alert_analysis=alert_analysis,
            intervention_analysis=intervention_analysis,
            cost_analysis=cost_analysis,
            agent_performance=agent_performance,
            workflow_efficiency=workflow_efficiency,
            key_recommendations=key_recommendations,
            priority_actions=priority_actions,
            risk_assessment=risk_assessment,
            data_sources=["dashboard_metrics", "performance_data", "resource_monitoring"],
            report_confidence=0.85,
            generated_by=context.user_id or "system"
        )
    
    async def _generate_task_analysis_report(self, context: ReportContext) -> TaskAnalysisReport:
        """Generate task analysis report"""
        tasks = context.metrics.task_summaries
        total_tasks = len(tasks)
        
        if total_tasks == 0:
            return TaskAnalysisReport(
                total_tasks=0,
                completed_tasks=0,
                in_progress_tasks=0,
                failed_tasks=0,
                blocked_tasks=0,
                task_success_rate=0.0,
                task_failure_rate=0.0,
                average_retry_count=0.0,
                top_performing_agents=[],
                slowest_tasks=[],
                most_failed_tasks=[],
                task_trends={},
                recommendations=[]
            )
        
        # Calculate basic metrics
        completed_tasks = len([t for t in tasks if t.status.value == "completed"])
        in_progress_tasks = len([t for t in tasks if t.status.value == "in_progress"])
        failed_tasks = len([t for t in tasks if t.status.value == "failed"])
        blocked_tasks = len([t for t in tasks if t.status.value == "blocked"])
        
        task_success_rate = completed_tasks / total_tasks if total_tasks > 0 else 0.0
        task_failure_rate = failed_tasks / total_tasks if total_tasks > 0 else 0.0
        average_retry_count = sum(t.retry_count for t in tasks) / total_tasks if total_tasks > 0 else 0.0
        
        # Agent performance analysis
        agent_stats = {}
        for task in tasks:
            agent = task.assigned_agent or "unassigned"
            if agent not in agent_stats:
                agent_stats[agent] = {"completed": 0, "total": 0, "failed": 0}
            agent_stats[agent]["total"] += 1
            if task.status.value == "completed":
                agent_stats[agent]["completed"] += 1
            elif task.status.value == "failed":
                agent_stats[agent]["failed"] += 1
        
        top_performing_agents = [
            {
                "agent_id": agent,
                "success_rate": stats["completed"] / stats["total"] if stats["total"] > 0 else 0.0,
                "total_tasks": stats["total"],
                "completed_tasks": stats["completed"]
            }
            for agent, stats in agent_stats.items()
            if stats["total"] > 0
        ]
        top_performing_agents.sort(key=lambda x: x["success_rate"], reverse=True)
        
        # Generate recommendations
        recommendations = []
        if task_failure_rate > 0.1:
            recommendations.append("High task failure rate detected - review task complexity and agent assignments")
        if average_retry_count > 2:
            recommendations.append("High retry count indicates task complexity issues - simplify task definitions")
        if blocked_tasks > total_tasks * 0.2:
            recommendations.append("High number of blocked tasks - review dependencies and resource allocation")
        
        return TaskAnalysisReport(
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            in_progress_tasks=in_progress_tasks,
            failed_tasks=failed_tasks,
            blocked_tasks=blocked_tasks,
            task_success_rate=task_success_rate,
            task_failure_rate=task_failure_rate,
            average_retry_count=average_retry_count,
            top_performing_agents=top_performing_agents[:5],
            slowest_tasks=[],
            most_failed_tasks=[],
            task_trends={},
            recommendations=recommendations
        )
    
    async def _generate_performance_report(self, context: ReportContext) -> PerformanceAnalysisReport:
        """Generate performance analysis report"""
        performance_data = context.metrics.performance_summaries
        
        if not performance_data:
            return PerformanceAnalysisReport(
                overall_performance_score=0.0,
                component_performance={},
                response_time_trends={},
                throughput_analysis={},
                error_rate_analysis={},
                performance_bottlenecks=[],
                optimization_opportunities=[],
                performance_forecast={}
            )
        
        # Calculate overall performance score
        total_score = 0.0
        component_performance = {}
        
        for perf in performance_data:
            # Calculate component score based on multiple factors
            score = 0.0
            factors = 0
            
            if perf.success_rate is not None:
                score += perf.success_rate / 100.0
                factors += 1
            
            if perf.error_rate is not None:
                score += (100.0 - perf.error_rate) / 100.0
                factors += 1
            
            if perf.response_time_avg is not None:
                # Normalize response time (lower is better)
                normalized_time = max(0.0, 1.0 - (perf.response_time_avg / 1000.0))
                score += normalized_time
                factors += 1
            
            component_score = score / factors if factors > 0 else 0.0
            total_score += component_score
            
            component_performance[perf.component] = {
                "score": component_score,
                "status": perf.status,
                "response_time_avg": perf.response_time_avg,
                "throughput": perf.throughput,
                "error_rate": perf.error_rate,
                "success_rate": perf.success_rate
            }
        
        overall_performance_score = total_score / len(performance_data) if performance_data else 0.0
        
        # Generate optimization opportunities
        optimization_opportunities = []
        if overall_performance_score < 0.8:
            optimization_opportunities.append("Overall performance below target - implement performance optimizations")
        
        for component, data in component_performance.items():
            if data["score"] < 0.7:
                optimization_opportunities.append(f"Low performance in {component} - review and optimize")
            if data.get("error_rate", 0) > 5.0:
                optimization_opportunities.append(f"High error rate in {component} - investigate and fix issues")
        
        return PerformanceAnalysisReport(
            overall_performance_score=overall_performance_score,
            component_performance=component_performance,
            response_time_trends={},
            throughput_analysis={},
            error_rate_analysis={},
            performance_bottlenecks=[],
            optimization_opportunities=optimization_opportunities,
            performance_forecast={}
        )
    
    async def _generate_resource_usage_report(self, context: ReportContext) -> ResourceUsageReport:
        """Generate resource usage report"""
        resource_data = context.metrics.resource_summaries
        
        if not resource_data:
            return ResourceUsageReport(
                overall_resource_health="unknown",
                resource_utilization={},
                resource_trends={},
                capacity_planning={},
                resource_alerts=[],
                optimization_recommendations=[],
                cost_implications={}
            )
        
        # Calculate overall resource health
        critical_resources = 0
        warning_resources = 0
        healthy_resources = 0
        
        resource_utilization = {}
        resource_alerts = []
        optimization_recommendations = []
        
        for resource in resource_data:
            resource_utilization[resource.resource_type] = {
                "current_usage": resource.current_usage,
                "usage_percentage": resource.usage_percentage,
                "limit": resource.limit,
                "available": resource.available,
                "trend": resource.trend
            }
            
            # Categorize resource health
            if resource.usage_percentage >= 90:
                critical_resources += 1
                resource_alerts.append({
                    "resource": resource.resource_type,
                    "severity": "critical",
                    "message": f"Critical usage: {resource.usage_percentage}%"
                })
                optimization_recommendations.append(f"Immediate scaling required for {resource.resource_type}")
            elif resource.usage_percentage >= 75:
                warning_resources += 1
                resource_alerts.append({
                    "resource": resource.resource_type,
                    "severity": "warning",
                    "message": f"High usage: {resource.usage_percentage}%"
                })
                optimization_recommendations.append(f"Monitor {resource.resource_type} usage closely")
            else:
                healthy_resources += 1
        
        # Determine overall health
        if critical_resources > 0:
            overall_health = "critical"
        elif warning_resources > 0:
            overall_health = "warning"
        else:
            overall_health = "healthy"
        
        return ResourceUsageReport(
            overall_resource_health=overall_health,
            resource_utilization=resource_utilization,
            resource_trends={},
            capacity_planning={},
            resource_alerts=resource_alerts,
            optimization_recommendations=optimization_recommendations,
            cost_implications={}
        )
    
    async def _generate_alert_analysis_report(self, context: ReportContext) -> AlertAnalysisReport:
        """Generate alert analysis report"""
        alert_data = context.metrics.alert_summary
        
        alert_distribution = {
            "critical": alert_data.critical_alerts,
            "error": alert_data.error_alerts,
            "warning": alert_data.warning_alerts,
            "info": alert_data.info_alerts
        }
        
        # Generate recommendations
        alert_prevention_recommendations = []
        if alert_data.critical_alerts > 0:
            alert_prevention_recommendations.append("Critical alerts detected - implement immediate fixes and monitoring")
        if alert_data.error_alerts > alert_data.total_alerts * 0.3:
            alert_prevention_recommendations.append("High error alert rate - review system stability and error handling")
        
        return AlertAnalysisReport(
            total_alerts=alert_data.total_alerts,
            alert_distribution=alert_distribution,
            alert_trends={},
            most_common_alerts=[],
            alert_resolution_time={},
            alert_impact_analysis={},
            alert_prevention_recommendations=alert_prevention_recommendations
        )
    
    async def _generate_intervention_analysis_report(self, context: ReportContext) -> InterventionAnalysisReport:
        """Generate intervention analysis report"""
        interventions = context.metrics.recent_interventions
        
        if not interventions:
            return InterventionAnalysisReport(
                total_interventions=0,
                intervention_types={},
                intervention_success_rate=0.0,
                most_common_interventions=[],
                intervention_trends={},
                human_workload_analysis={},
                automation_opportunities=[]
            )
        
        # Analyze intervention types
        intervention_types = {}
        successful_interventions = 0
        
        for intervention in interventions:
            intervention_type = intervention.type
            intervention_types[intervention_type] = intervention_types.get(intervention_type, 0) + 1
            
            if intervention.status.value == "completed":
                successful_interventions += 1
        
        intervention_success_rate = successful_interventions / len(interventions) if interventions else 0.0
        
        # Generate automation opportunities
        automation_opportunities = []
        if intervention_types.get("task_priority_change", 0) > 5:
            automation_opportunities.append("Frequent priority changes - implement automated priority optimization")
        if intervention_types.get("agent_reassignment", 0) > 3:
            automation_opportunities.append("Frequent agent reassignments - improve initial agent assignment logic")
        
        return InterventionAnalysisReport(
            total_interventions=len(interventions),
            intervention_types=intervention_types,
            intervention_success_rate=intervention_success_rate,
            most_common_interventions=[],
            intervention_trends={},
            human_workload_analysis={},
            automation_opportunities=automation_opportunities
        )
    
    async def _generate_cost_analysis_report(self, context: ReportContext) -> CostAnalysisReport:
        """Generate cost analysis report"""
        # This would integrate with actual cost tracking
        # For now, provide sample data
        total_cost = 150.0  # Sample cost in dollars
        cost_breakdown = {
            "compute": 80.0,
            "storage": 20.0,
            "network": 15.0,
            "services": 35.0
        }
        
        cost_per_task = total_cost / context.metrics.project_summary.total_tasks if context.metrics.project_summary.total_tasks > 0 else 0.0
        
        cost_optimization_opportunities = []
        if cost_per_task > 2.0:
            cost_optimization_opportunities.append("High cost per task - optimize resource usage and task efficiency")
        if cost_breakdown.get("compute", 0) > total_cost * 0.6:
            cost_optimization_opportunities.append("High compute costs - review resource allocation and scaling policies")
        
        return CostAnalysisReport(
            total_cost=total_cost,
            cost_breakdown=cost_breakdown,
            cost_trends={},
            cost_per_task=cost_per_task,
            cost_per_agent={},
            cost_optimization_opportunities=cost_optimization_opportunities,
            cost_forecast={}
        )
    
    async def _generate_agent_performance_report(self, context: ReportContext) -> AgentPerformanceReport:
        """Generate agent performance report"""
        # Analyze agent performance from task data
        agent_stats = {}
        tasks = context.metrics.task_summaries
        
        for task in tasks:
            agent = task.assigned_agent or "unassigned"
            if agent not in agent_stats:
                agent_stats[agent] = {
                    "total": 0, "completed": 0, "failed": 0, "errors": 0
                }
            agent_stats[agent]["total"] += 1
            if task.status.value == "completed":
                agent_stats[agent]["completed"] += 1
            elif task.status.value == "failed":
                agent_stats[agent]["failed"] += 1
            agent_stats[agent]["errors"] += task.error_count
        
        # Calculate agent metrics
        agent_success_rates = {}
        agent_error_rates = {}
        agent_utilization = {}
        top_performing_agents = []
        
        for agent, stats in agent_stats.items():
            if stats["total"] > 0:
                success_rate = stats["completed"] / stats["total"]
                error_rate = stats["errors"] / stats["total"]
                utilization = stats["total"] / len(tasks) if tasks else 0.0
                
                agent_success_rates[agent] = success_rate
                agent_error_rates[agent] = error_rate
                agent_utilization[agent] = utilization
                
                top_performing_agents.append({
                    "agent_id": agent,
                    "success_rate": success_rate,
                    "total_tasks": stats["total"],
                    "completed_tasks": stats["completed"]
                })
        
        top_performing_agents.sort(key=lambda x: x["success_rate"], reverse=True)
        
        # Generate recommendations
        agent_training_needs = []
        agent_recommendations = []
        
        for agent, success_rate in agent_success_rates.items():
            if success_rate < 0.7:
                agent_training_needs.append(f"Agent {agent} has low success rate ({success_rate:.1%})")
                agent_recommendations.append(f"Provide additional training for agent {agent}")
        
        return AgentPerformanceReport(
            total_agents=len(agent_stats),
            active_agents=len([a for a in agent_stats if agent_stats[a]["total"] > 0]),
            agent_success_rates=agent_success_rates,
            agent_productivity={},
            agent_error_rates=agent_error_rates,
            agent_utilization=agent_utilization,
            top_performing_agents=top_performing_agents[:5],
            agent_training_needs=agent_training_needs,
            agent_recommendations=agent_recommendations
        )
    
    async def _generate_workflow_efficiency_report(self, context: ReportContext) -> WorkflowEfficiencyReport:
        """Generate workflow efficiency report"""
        # This would integrate with actual workflow data
        # For now, provide sample data
        total_workflows = 3
        active_workflows = 2
        workflow_success_rate = 0.85
        
        workflow_optimization_opportunities = []
        if workflow_success_rate < 0.9:
            workflow_optimization_opportunities.append("Workflow success rate below target - review workflow design and error handling")
        
        return WorkflowEfficiencyReport(
            total_workflows=total_workflows,
            active_workflows=active_workflows,
            workflow_success_rate=workflow_success_rate,
            workflow_bottlenecks=[],
            workflow_optimization_opportunities=workflow_optimization_opportunities,
            workflow_trends={},
            efficiency_metrics={}
        )
    
    async def _format_report(self, report: Any, format: ReportFormat) -> str:
        """Format report in the requested format"""
        if format == ReportFormat.JSON:
            return report.model_dump_json(indent=2)
        elif format == ReportFormat.CSV:
            return await self._export_report_csv(report)
        elif format == ReportFormat.HTML:
            return await self._export_report_html(report)
        elif format == ReportFormat.MARKDOWN:
            return await self._export_report_markdown(report)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    async def _export_report_csv(self, report: Any) -> str:
        """Export report as CSV"""
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write report header
        writer.writerow(["Report Type", report.__class__.__name__])
        writer.writerow(["Generated At", datetime.utcnow().isoformat()])
        writer.writerow([])
        
        # Convert report to CSV format
        report_dict = report.model_dump()
        
        def flatten_dict(d, parent_key='', sep='_'):
            items = []
            for k, v in d.items():
                new_key = f"{parent_key}{sep}{k}" if parent_key else k
                if isinstance(v, dict):
                    items.extend(flatten_dict(v, new_key, sep=sep).items())
                elif isinstance(v, list):
                    if v and isinstance(v[0], dict):
                        # Handle list of dictionaries
                        for i, item in enumerate(v):
                            items.extend(flatten_dict(item, f"{new_key}_{i}", sep=sep).items())
                    else:
                        items.append((new_key, str(v)))
                else:
                    items.append((new_key, str(v)))
            return dict(items)
        
        flattened = flatten_dict(report_dict)
        
        # Write flattened data
        for key, value in flattened.items():
            writer.writerow([key, value])
        
        return output.getvalue()
    
    async def _export_report_html(self, report: Any) -> str:
        """Export report as HTML"""
        # Simple HTML template
        html_template = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Orchestrator AI Report</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; }
                .header { background-color: #f0f0f0; padding: 10px; margin-bottom: 20px; }
                .section { margin-bottom: 20px; }
                .section h2 { color: #333; }
                .metric { margin: 10px 0; }
                .metric label { font-weight: bold; }
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Orchestrator AI Report</h1>
                <p>Generated: {timestamp}</p>
                <p>Report Type: {report_type}</p>
            </div>
            
            <div class="content">
                {content}
            </div>
        </body>
        </html>
        """
        
        # Convert report to HTML content
        report_dict = report.model_dump()
        content = ""
        
        for key, value in report_dict.items():
            if isinstance(value, dict):
                content += f'<div class="section"><h2>{key.replace("_", " ").title()}</h2>'
                for k, v in value.items():
                    content += f'<div class="metric"><label>{k}:</label> {v}</div>'
                content += '</div>'
            elif isinstance(value, list):
                content += f'<div class="section"><h2>{key.replace("_", " ").title()}</h2>'
                for item in value:
                    if isinstance(item, dict):
                        for k, v in item.items():
                            content += f'<div class="metric"><label>{k}:</label> {v}</div>'
                    else:
                        content += f'<div class="metric">{item}</div>'
                content += '</div>'
            else:
                content += f'<div class="metric"><label>{key}:</label> {value}</div>'
        
        return html_template.format(
            timestamp=datetime.utcnow().isoformat(),
            report_type=report.__class__.__name__,
            content=content
        )
    
    async def _export_report_markdown(self, report: Any) -> str:
        """Export report as Markdown"""
        markdown = f"# Orchestrator AI Report\n\n"
        markdown += f"**Generated:** {datetime.utcnow().isoformat()}\n"
        markdown += f"**Report Type:** {report.__class__.__name__}\n\n"
        
        # Convert report to markdown
        report_dict = report.model_dump()
        
        for key, value in report_dict.items():
            if isinstance(value, dict):
                markdown += f"## {key.replace('_', ' ').title()}\n\n"
                for k, v in value.items():
                    markdown += f"**{k}:** {v}\n\n"
            elif isinstance(value, list):
                markdown += f"## {key.replace('_', ' ').title()}\n\n"
                for item in value:
                    if isinstance(item, dict):
                        for k, v in item.items():
                            markdown += f"**{k}:** {v}\n"
                        markdown += "\n"
                    else:
                        markdown += f"- {item}\n"
                markdown += "\n"
            else:
                markdown += f"**{key}:** {value}\n\n"
        
        return markdown
    
    async def get_job_status(self, job_id: str) -> Optional[ReportJob]:
        """Get the status of a report job"""
        if job_id in self.active_jobs:
            return self.active_jobs[job_id]
        
        # Check history
        for job in self.report_history:
            if job.job_id == job_id:
                return job
        
        return None
    
    async def get_job_result(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get the result of a completed report job"""
        job = await self.get_job_status(job_id)
        if job and job.status == ReportStatus.COMPLETED:
            return job.result
        return None
    
    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a running report job"""
        if job_id in self.active_jobs:
            job = self.active_jobs[job_id]
            if job.status == ReportStatus.GENERATING:
                job.status = ReportStatus.CANCELLED
                job.completed_at = datetime.utcnow()
                return True
        return False
    
    async def get_report_history(self, limit: int = 50) -> List[ReportJob]:
        """Get recent report history"""
        return self.report_history[-limit:] 