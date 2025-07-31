"""
Phase 10.2.2: CSV Export and Reporting Demo

This demo showcases the comprehensive CSV export and reporting functionality
implemented for the Orchestrator AI dashboard.

Features demonstrated:
1. Enhanced CSV export with detailed metrics
2. Comprehensive reporting engine with multiple report types
3. Analytics dashboard with real-time insights
4. Multiple export formats (JSON, CSV, HTML, Markdown)
5. Report generation with job management
6. Analytics summary with recommendations
"""

import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

from loguru import logger

from src.models.dashboard import DashboardConfig, DashboardMetrics
from src.models.reporting import (
    ReportRequest, ReportType, ReportFormat, ReportPeriod,
    TaskAnalysisReport, PerformanceAnalysisReport, ResourceUsageReport
)
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.agents.reporting_engine import ReportingEngine


class Phase1022Demo:
    """
    Demo class for Phase 10.2.2 CSV Export and Reporting functionality.
    """
    
    def __init__(self):
        self.project_id = "phase-10-2-2-demo"
        self.config = DashboardConfig(
            refresh_interval=30,
            max_tasks_display=100,
            max_alerts_display=50,
            enable_export=True,
            enable_interventions=True
        )
        
        self.dashboard_workflow = None
        self.reporting_engine = None
        self.demo_results = {}
        
        logger.info("🚀 Phase 10.2.2 Demo initialized")
    
    async def run_demo(self):
        """Run the complete Phase 10.2.2 demo"""
        try:
            logger.info("🎯 Starting Phase 10.2.2: CSV Export and Reporting Demo")
            
            # Initialize components
            await self._initialize_components()
            
            # Run demo sections
            await self._demo_enhanced_csv_export()
            await self._demo_reporting_engine()
            await self._demo_analytics_dashboard()
            await self._demo_multiple_export_formats()
            await self._demo_report_generation_workflow()
            await self._demo_analytics_summary()
            
            # Generate completion report
            await self._generate_completion_report()
            
            logger.info("✅ Phase 10.2.2 Demo completed successfully")
            
        except Exception as e:
            logger.error(f"❌ Demo failed: {e}")
            raise
    
    async def _initialize_components(self):
        """Initialize dashboard workflow and reporting engine"""
        logger.info("🔧 Initializing components...")
        
        # Initialize dashboard workflow
        self.dashboard_workflow = DashboardWorkflow(self.project_id, self.config)
        success = await self.dashboard_workflow.start()
        if not success:
            raise Exception("Failed to start dashboard workflow")
        
        # Initialize reporting engine
        self.reporting_engine = ReportingEngine(self.project_id)
        success = await self.reporting_engine.start()
        if not success:
            raise Exception("Failed to start reporting engine")
        
        logger.info("✅ Components initialized successfully")
    
    async def _demo_enhanced_csv_export(self):
        """Demonstrate enhanced CSV export functionality"""
        logger.info("\n📊 Demo 1: Enhanced CSV Export")
        
        try:
            # Get current metrics
            metrics = await self.dashboard_workflow.get_metrics()
            
            # Export as CSV using dashboard agent
            logger.info("Exporting metrics as CSV via dashboard agent...")
            csv_content = await self.dashboard_workflow.dashboard_agent.export_metrics("csv")
            
            # Save CSV to file
            csv_file = Path("phase_10_2_2_metrics_export.csv")
            with open(csv_file, 'w') as f:
                f.write(csv_content)
            
            # Export using dashboard workflow
            logger.info("Exporting metrics as CSV via dashboard workflow...")
            workflow_csv = await self.dashboard_workflow.export_metrics_csv()
            
            # Save workflow CSV
            workflow_csv_file = Path("phase_10_2_2_workflow_export.csv")
            with open(workflow_csv_file, 'w') as f:
                f.write(workflow_csv)
            
            # Analyze CSV content
            lines = csv_content.split('\n')
            sections = [line for line in lines if line.strip() and not line.startswith(',')]
            
            logger.info(f"✅ CSV export completed")
            logger.info(f"  📄 CSV content length: {len(csv_content)} characters")
            logger.info(f"  📊 CSV sections found: {len(sections)}")
            logger.info(f"  💾 Files saved: {csv_file}, {workflow_csv_file}")
            
            # Show CSV preview
            logger.info("\nCSV Preview (first 15 lines):")
            for i, line in enumerate(lines[:15]):
                logger.info(f"  {i+1:2d}: {line}")
            if len(lines) > 15:
                logger.info(f"  ... (total {len(lines)} lines)")
            
            self.demo_results["csv_export"] = {
                "content_length": len(csv_content),
                "sections_count": len(sections),
                "files_saved": [str(csv_file), str(workflow_csv_file)],
                "preview_lines": lines[:15]
            }
            
        except Exception as e:
            logger.error(f"❌ CSV export demo failed: {e}")
            raise
    
    async def _demo_reporting_engine(self):
        """Demonstrate the reporting engine functionality"""
        logger.info("\n📈 Demo 2: Reporting Engine")
        
        try:
            # Test different report types
            report_types = [
                ReportType.TASK_ANALYSIS,
                ReportType.PERFORMANCE_REPORT,
                ReportType.RESOURCE_USAGE,
                ReportType.ALERT_ANALYSIS,
                ReportType.INTERVENTION_HISTORY,
                ReportType.COMPREHENSIVE
            ]
            
            generated_reports = {}
            
            for report_type in report_types:
                logger.info(f"Generating {report_type} report...")
                
                # Create report request
                request = ReportRequest(
                    report_type=report_type,
                    format=ReportFormat.JSON,
                    period=ReportPeriod.DAILY,
                    include_recommendations=True,
                    include_forecasts=True
                )
                
                # Generate report
                job_id = await self.reporting_engine.generate_report(request)
                
                # Wait for completion
                await asyncio.sleep(2)
                
                # Get result
                result = await self.reporting_engine.get_job_result(job_id)
                if result:
                    generated_reports[report_type] = {
                        "job_id": job_id,
                        "status": "completed",
                        "content_length": len(result["report"])
                    }
                    logger.info(f"  ✅ {report_type} report generated ({len(result['report'])} chars)")
                else:
                    generated_reports[report_type] = {
                        "job_id": job_id,
                        "status": "failed"
                    }
                    logger.warning(f"  ⚠️ {report_type} report failed")
            
            # Test report history
            history = await self.reporting_engine.get_report_history(10)
            
            logger.info(f"✅ Reporting engine demo completed")
            logger.info(f"  📊 Reports generated: {len(generated_reports)}")
            logger.info(f"  📋 Report history entries: {len(history)}")
            
            self.demo_results["reporting_engine"] = {
                "generated_reports": generated_reports,
                "history_count": len(history),
                "successful_reports": len([r for r in generated_reports.values() if r["status"] == "completed"])
            }
            
        except Exception as e:
            logger.error(f"❌ Reporting engine demo failed: {e}")
            raise
    
    async def _demo_analytics_dashboard(self):
        """Demonstrate analytics dashboard functionality"""
        logger.info("\n📊 Demo 3: Analytics Dashboard")
        
        try:
            # Get analytics summary
            analytics = await self.dashboard_workflow.get_analytics_summary()
            
            # Display key analytics
            logger.info("Analytics Summary:")
            
            # Project health
            health = analytics.get("project_health", {})
            logger.info(f"  🏥 Project Health: {health.get('status', 'unknown')} ({health.get('overall_score', 0):.1%})")
            
            # Performance metrics
            perf = analytics.get("performance_metrics", {})
            logger.info(f"  ⚡ Avg Response Time: {perf.get('average_response_time', 0):.1f}ms")
            logger.info(f"  📈 Error Rate: {perf.get('error_rate', 0):.1%}")
            
            # Resource utilization
            resources = analytics.get("resource_utilization", {})
            logger.info(f"  💾 Avg Utilization: {resources.get('average_utilization', 0):.1%}")
            logger.info(f"  ⚠️ Critical Resources: {resources.get('critical_resources', 0)}")
            
            # Task analytics
            tasks = analytics.get("task_analytics", {})
            logger.info(f"  ✅ Task Success Rate: {tasks.get('success_rate', 0):.1%}")
            logger.info(f"  📊 Total Tasks: {tasks.get('total_tasks', 0)}")
            
            # Recommendations
            recommendations = analytics.get("recommendations", [])
            logger.info(f"  💡 Recommendations: {len(recommendations)}")
            for i, rec in enumerate(recommendations[:3], 1):
                logger.info(f"    {i}. {rec}")
            
            logger.info("✅ Analytics dashboard demo completed")
            
            self.demo_results["analytics_dashboard"] = {
                "project_health": health,
                "performance_metrics": perf,
                "resource_utilization": resources,
                "task_analytics": tasks,
                "recommendations_count": len(recommendations),
                "recommendations": recommendations[:5]
            }
            
        except Exception as e:
            logger.error(f"❌ Analytics dashboard demo failed: {e}")
            raise
    
    async def _demo_multiple_export_formats(self):
        """Demonstrate multiple export formats"""
        logger.info("\n📄 Demo 4: Multiple Export Formats")
        
        try:
            formats = ["json", "csv", "html", "markdown"]
            export_results = {}
            
            for format_type in formats:
                logger.info(f"Exporting comprehensive report as {format_type.upper()}...")
                
                try:
                    # Export comprehensive report
                    content = await self.dashboard_workflow.export_comprehensive_report(format_type, "daily")
                    
                    # Save to file
                    filename = f"phase_10_2_2_comprehensive_report.{format_type}"
                    with open(filename, 'w') as f:
                        f.write(content)
                    
                    export_results[format_type] = {
                        "status": "success",
                        "content_length": len(content),
                        "filename": filename
                    }
                    
                    logger.info(f"  ✅ {format_type.upper()} export completed ({len(content)} chars)")
                    
                except Exception as e:
                    export_results[format_type] = {
                        "status": "failed",
                        "error": str(e)
                    }
                    logger.warning(f"  ⚠️ {format_type.upper()} export failed: {e}")
            
            logger.info("✅ Multiple export formats demo completed")
            
            self.demo_results["multiple_formats"] = {
                "formats_tested": formats,
                "export_results": export_results,
                "successful_exports": len([r for r in export_results.values() if r["status"] == "success"])
            }
            
        except Exception as e:
            logger.error(f"❌ Multiple export formats demo failed: {e}")
            raise
    
    async def _demo_report_generation_workflow(self):
        """Demonstrate the complete report generation workflow"""
        logger.info("\n🔄 Demo 5: Report Generation Workflow")
        
        try:
            # Create a comprehensive report request
            request = ReportRequest(
                report_type=ReportType.COMPREHENSIVE,
                format=ReportFormat.JSON,
                period=ReportPeriod.DAILY,
                include_recommendations=True,
                include_forecasts=True,
                priority="high"
            )
            
            logger.info("Starting comprehensive report generation...")
            
            # Step 1: Generate report
            job_id = await self.dashboard_workflow.generate_report(request, "demo_user")
            logger.info(f"  📋 Report job created: {job_id}")
            
            # Step 2: Monitor status
            max_wait = 30  # seconds
            start_time = datetime.utcnow()
            
            while (datetime.utcnow() - start_time).total_seconds() < max_wait:
                job = await self.dashboard_workflow.get_report_status(job_id)
                if job:
                    logger.info(f"  📊 Job status: {job.status} (progress: {job.progress:.1f}%)")
                    
                    if job.status.value in ["completed", "failed", "cancelled"]:
                        break
                
                await asyncio.sleep(2)
            
            # Step 3: Get result
            result = await self.dashboard_workflow.get_report_result(job_id)
            
            if result:
                logger.info("  ✅ Report generation completed successfully")
                logger.info(f"  📄 Report content length: {len(result['report'])} characters")
                
                # Save report
                report_file = "phase_10_2_2_workflow_report.json"
                with open(report_file, 'w') as f:
                    f.write(result["report"])
                logger.info(f"  💾 Report saved to: {report_file}")
                
                # Parse and display key metrics
                try:
                    report_data = json.loads(result["report"])
                    if "executive_summary" in report_data:
                        summary = report_data["executive_summary"]
                        logger.info(f"  📈 Project Status: {summary.get('project_status', 'unknown')}")
                        logger.info(f"  📊 Overall Progress: {summary.get('overall_progress', 0):.1f}%")
                        logger.info(f"  🎯 Total Tasks: {summary.get('total_tasks', 0)}")
                except:
                    pass
                
                workflow_result = {
                    "job_id": job_id,
                    "status": "completed",
                    "content_length": len(result["report"]),
                    "filename": report_file
                }
            else:
                logger.warning("  ⚠️ Report generation failed or timed out")
                workflow_result = {
                    "job_id": job_id,
                    "status": "failed",
                    "error": "Timeout or failure"
                }
            
            logger.info("✅ Report generation workflow demo completed")
            
            self.demo_results["report_workflow"] = workflow_result
            
        except Exception as e:
            logger.error(f"❌ Report generation workflow demo failed: {e}")
            raise
    
    async def _demo_analytics_summary(self):
        """Demonstrate detailed analytics summary"""
        logger.info("\n📊 Demo 6: Analytics Summary")
        
        try:
            # Get detailed analytics
            analytics = await self.dashboard_workflow.get_analytics_summary()
            
            # Display comprehensive analytics
            logger.info("Comprehensive Analytics Summary:")
            
            # Project health breakdown
            health = analytics.get("project_health", {})
            factors = health.get("factors", {})
            logger.info(f"  🏥 Project Health Score: {health.get('overall_score', 0):.1%}")
            logger.info(f"  📊 Health Factors:")
            for factor, value in factors.items():
                logger.info(f"    - {factor}: {value:.1%}")
            
            # Performance breakdown
            perf = analytics.get("performance_metrics", {})
            logger.info(f"  ⚡ Performance Metrics:")
            logger.info(f"    - Avg Response Time: {perf.get('average_response_time', 0):.1f}ms")
            logger.info(f"    - Overall Throughput: {perf.get('overall_throughput', 0):.1f}/s")
            logger.info(f"    - Error Rate: {perf.get('error_rate', 0):.1%}")
            logger.info(f"    - Components Monitored: {perf.get('component_count', 0)}")
            
            # Resource breakdown
            resources = analytics.get("resource_utilization", {})
            logger.info(f"  💾 Resource Utilization:")
            logger.info(f"    - Average Utilization: {resources.get('average_utilization', 0):.1%}")
            logger.info(f"    - Critical Resources: {resources.get('critical_resources', 0)}")
            logger.info(f"    - Healthy Resources: {resources.get('healthy_resources', 0)}")
            logger.info(f"    - Total Resources: {resources.get('total_resources', 0)}")
            
            # Task breakdown
            tasks = analytics.get("task_analytics", {})
            logger.info(f"  📋 Task Analytics:")
            logger.info(f"    - Success Rate: {tasks.get('success_rate', 0):.1%}")
            logger.info(f"    - Average Progress: {tasks.get('average_progress', 0):.1f}%")
            logger.info(f"    - Total Tasks: {tasks.get('total_tasks', 0)}")
            logger.info(f"    - Completed Tasks: {tasks.get('completed_tasks', 0)}")
            
            # Agent distribution
            agent_dist = tasks.get("agent_distribution", {})
            if agent_dist:
                logger.info(f"    - Agent Distribution:")
                for agent, count in agent_dist.items():
                    logger.info(f"      * {agent}: {count} tasks")
            
            # Intervention analytics
            interventions = analytics.get("intervention_analytics", {})
            logger.info(f"  🎛️ Intervention Analytics:")
            logger.info(f"    - Success Rate: {interventions.get('success_rate', 0):.1%}")
            logger.info(f"    - Total Interventions: {interventions.get('total_interventions', 0)}")
            logger.info(f"    - Pending Interventions: {interventions.get('pending_interventions', 0)}")
            logger.info(f"    - Completed Interventions: {interventions.get('completed_interventions', 0)}")
            
            # Session analytics
            sessions = analytics.get("session_analytics", {})
            logger.info(f"  👥 Session Analytics:")
            logger.info(f"    - Active Sessions: {sessions.get('active_sessions', 0)}")
            logger.info(f"    - Total Sessions: {sessions.get('total_sessions', 0)}")
            logger.info(f"    - Average Duration: {sessions.get('average_duration_minutes', 0):.1f} minutes")
            
            # Trends
            trends = analytics.get("trends", {})
            logger.info(f"  📈 Trends:")
            for trend_type, trend_value in trends.items():
                logger.info(f"    - {trend_type}: {trend_value}")
            
            # Recommendations
            recommendations = analytics.get("recommendations", [])
            logger.info(f"  💡 Recommendations ({len(recommendations)}):")
            for i, rec in enumerate(recommendations, 1):
                logger.info(f"    {i}. {rec}")
            
            logger.info("✅ Analytics summary demo completed")
            
            self.demo_results["analytics_summary"] = {
                "project_health": health,
                "performance_metrics": perf,
                "resource_utilization": resources,
                "task_analytics": tasks,
                "intervention_analytics": interventions,
                "session_analytics": sessions,
                "trends": trends,
                "recommendations_count": len(recommendations),
                "recommendations": recommendations
            }
            
        except Exception as e:
            logger.error(f"❌ Analytics summary demo failed: {e}")
            raise
    
    async def _generate_completion_report(self):
        """Generate a completion report for the demo"""
        logger.info("\n📋 Generating completion report...")
        
        try:
            # Create comprehensive completion report
            report = {
                "demo_info": {
                    "phase": "10.2.2",
                    "title": "CSV Export and Reporting",
                    "completed_at": datetime.utcnow().isoformat(),
                    "project_id": self.project_id
                },
                "demo_results": self.demo_results,
                "summary": {
                    "total_demos": 6,
                    "successful_demos": len(self.demo_results),
                    "files_generated": self._count_generated_files(),
                    "key_features_demonstrated": [
                        "Enhanced CSV export with detailed metrics",
                        "Comprehensive reporting engine with multiple report types",
                        "Analytics dashboard with real-time insights",
                        "Multiple export formats (JSON, CSV, HTML, Markdown)",
                        "Report generation with job management",
                        "Analytics summary with recommendations"
                    ]
                }
            }
            
            # Save completion report
            report_path = Path("phase_10_2_2_completion_report.json")
            with open(report_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            
            logger.info("📋 Completion Report Summary:")
            logger.info(f"  📄 Phase: {report['demo_info']['phase']}")
            logger.info(f"  🎯 Title: {report['demo_info']['title']}")
            logger.info(f"  ✅ Successful Demos: {report['summary']['successful_demos']}/6")
            logger.info(f"  📁 Files Generated: {report['summary']['files_generated']}")
            logger.info(f"  📄 Full report saved to: {report_path}")
            
            self.demo_results["completion_report"] = report
            
        except Exception as e:
            logger.error(f"Error generating completion report: {e}")
    
    def _count_generated_files(self) -> int:
        """Count the number of files generated during the demo"""
        try:
            count = 0
            for file_path in Path(".").glob("phase_10_2_2_*"):
                if file_path.is_file():
                    count += 1
            return count
        except:
            return 0
    
    async def cleanup(self):
        """Cleanup resources"""
        try:
            if self.dashboard_workflow:
                await self.dashboard_workflow.stop()
            
            if self.reporting_engine:
                await self.reporting_engine.stop()
            
            logger.info("🧹 Cleanup completed")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")


async def main():
    """Main demo function"""
    demo = Phase1022Demo()
    
    try:
        await demo.run_demo()
    finally:
        await demo.cleanup()


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main()) 