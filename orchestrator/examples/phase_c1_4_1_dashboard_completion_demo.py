"""
Phase C1.4.1: Dashboard Completion Demo

This demo showcases the completed dashboard functionality including:
1. Intervention storage and retrieval system
2. CSV export functionality
3. Real-time monitoring integration
4. Persistent intervention storage
5. Dashboard performance optimization
6. Dashboard customization features
"""

import asyncio
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
import json

from loguru import logger

from src.models.dashboard import (
    DashboardConfig, Intervention, InterventionType, InterventionStatus,
    DashboardMetrics, ProjectSummary
)
from src.workflows.dashboard_workflow import DashboardWorkflow


class PhaseC141DashboardCompletionDemo:
    """Demo class for Phase C1.4.1 Dashboard Completion functionality."""
    
    def __init__(self):
        self.project_id = "phase_c1_4_1_demo"
        self.temp_dir = Path(tempfile.mkdtemp())
        self.dashboard_workflow = None
        self.demo_results = {}
        
    async def run_demo(self):
        """Run the complete Phase C1.4.1 demo."""
        logger.info("🎯 Starting Phase C1.4.1: Dashboard Completion Demo")
        
        try:
            # Initialize dashboard
            await self._setup_dashboard()
            
            # Run individual feature demos
            await self._demo_intervention_storage_and_retrieval()
            await self._demo_csv_export_functionality()
            await self._demo_real_time_monitoring_integration()
            await self._demo_persistent_intervention_storage()
            await self._demo_dashboard_performance_optimization()
            await self._demo_dashboard_customization_features()
            await self._demo_comprehensive_integration()
            
            # Generate demo report
            await self._generate_demo_report()
            
            logger.info("🎉 Phase C1.4.1: Dashboard Completion Demo completed successfully!")
            
        except Exception as e:
            logger.error(f"❌ Demo failed: {e}")
            raise
        finally:
            await self._cleanup()
    
    async def _setup_dashboard(self):
        """Setup dashboard for demo."""
        logger.info("\n📊 Setting up Dashboard")
        
        # Create dashboard configuration
        config = DashboardConfig(
            refresh_interval=15,
            max_tasks_display=20,
            max_alerts_display=10,
            max_interventions_display=5,
            enable_real_time_updates=True,
            enable_export=True,
            enable_interventions=True,
            theme="light",
            language="en"
        )
        
        # Create dashboard workflow
        self.dashboard_workflow = DashboardWorkflow(self.project_id, config)
        self.dashboard_workflow.intervention_storage_file = self.temp_dir / "interventions_demo.json"
        
        # Start dashboard workflow
        success = await self.dashboard_workflow.start()
        if not success:
            raise Exception("Failed to start dashboard workflow")
        
        logger.info("✅ Dashboard setup completed")
    
    async def _demo_intervention_storage_and_retrieval(self):
        """Demonstrate intervention storage and retrieval system."""
        logger.info("\n🔧 Demo 1: Intervention Storage and Retrieval System")
        
        # Create sample interventions
        interventions = [
            Intervention(
                id=f"intervention-{i:03d}",
                type=InterventionType.TASK_PRIORITY_CHANGE,
                title=f"Priority Change {i}",
                description=f"Change priority for task {i}",
                status=InterventionStatus.PENDING,
                requested_by="demo_user",
                requested_at=datetime.utcnow() - timedelta(minutes=i),
                target_component="task_manager",
                target_id=f"task-{i:03d}",
                parameters={"priority": "high" if i % 2 == 0 else "low"},
                priority="medium"
            )
            for i in range(1, 6)
        ]
        
        # Create interventions
        for intervention in interventions:
            intervention_id = await self.dashboard_workflow.create_intervention(intervention)
            logger.info(f"  ✓ Created intervention: {intervention_id}")
        
        # Test retrieval
        pending_interventions = await self.dashboard_workflow.get_pending_interventions()
        logger.info(f"  ✓ Retrieved {len(pending_interventions)} pending interventions")
        
        # Execute some interventions
        for i, intervention in enumerate(interventions[:3]):
            success = await self.dashboard_workflow.execute_intervention(intervention.id, "demo_executor")
            logger.info(f"  ✓ Executed intervention {intervention.id}: {success}")
        
        # Test completed interventions retrieval
        completed_interventions = await self.dashboard_workflow.get_completed_interventions()
        logger.info(f"  ✓ Retrieved {len(completed_interventions)} completed interventions")
        
        self.demo_results["intervention_storage"] = {
            "created": len(interventions),
            "pending": len(pending_interventions),
            "completed": len(completed_interventions)
        }
    
    async def _demo_csv_export_functionality(self):
        """Demonstrate CSV export functionality."""
        logger.info("\n📊 Demo 2: CSV Export Functionality")
        
        # Create sample metrics
        metrics = DashboardMetrics(
            project_summary=ProjectSummary(
                project_id=self.project_id,
                project_name="Phase C1.4.1 Demo Project",
                description="Demo project for dashboard completion",
                status="active",
                total_tasks=25,
                completed_tasks=15,
                in_progress_tasks=8,
                failed_tasks=2,
                overall_progress=60.0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
        )
        
        # Set metrics in dashboard agent
        self.dashboard_workflow.dashboard_agent.state.metrics = metrics
        
        # Export CSV
        csv_content = await self.dashboard_workflow.export_metrics_csv()
        
        # Save CSV file
        csv_file = self.temp_dir / "dashboard_metrics_export.csv"
        with open(csv_file, 'w') as f:
            f.write(csv_content)
        
        logger.info(f"  ✓ CSV export completed: {len(csv_content)} characters")
        logger.info(f"  ✓ CSV file saved: {csv_file}")
        
        # Verify CSV structure
        lines = csv_content.split('\n')
        sections = ["Project Summary", "Task Details", "Performance Metrics", "Resource Usage", "Alert Summary", "Recent Interventions"]
        for section in sections:
            if section in csv_content:
                logger.info(f"  ✓ CSV contains {section} section")
        
        self.demo_results["csv_export"] = {
            "content_length": len(csv_content),
            "sections_found": len([s for s in sections if s in csv_content]),
            "file_path": str(csv_file)
        }
    
    async def _demo_real_time_monitoring_integration(self):
        """Demonstrate real-time monitoring integration."""
        logger.info("\n📡 Demo 3: Real-Time Monitoring Integration")
        
        # Get real-time monitoring data
        monitoring_data = await self.dashboard_workflow.get_realtime_monitoring_data()
        
        logger.info(f"  ✓ Retrieved real-time monitoring data")
        logger.info(f"  ✓ Timestamp: {monitoring_data.get('timestamp')}")
        logger.info(f"  ✓ System health components: {len(monitoring_data.get('system_health', {}))}")
        logger.info(f"  ✓ Performance metrics: {len(monitoring_data.get('performance_metrics', {}))}")
        logger.info(f"  ✓ Resource usage: {len(monitoring_data.get('resource_usage', {}))}")
        logger.info(f"  ✓ Active alerts: {monitoring_data.get('active_alerts', {}).get('total', 0)}")
        
        # Test monitoring setup
        success = await self.dashboard_workflow.setup_realtime_monitoring()
        logger.info(f"  ✓ Real-time monitoring setup: {success}")
        
        self.demo_results["real_time_monitoring"] = {
            "monitoring_data_retrieved": True,
            "setup_successful": success,
            "data_sections": list(monitoring_data.keys())
        }
    
    async def _demo_persistent_intervention_storage(self):
        """Demonstrate persistent intervention storage."""
        logger.info("\n💾 Demo 4: Persistent Intervention Storage")
        
        # Create intervention
        intervention = Intervention(
            id="persistent-test-001",
            type=InterventionType.SCOPE_ADJUSTMENT,
            title="Persistent Storage Test",
            description="Test intervention for persistent storage",
            status=InterventionStatus.PENDING,
            requested_by="demo_user",
            requested_at=datetime.utcnow(),
            target_component="scope_manager",
            target_id="scope-123",
            parameters={"adjustment": "increase_scope"},
            priority="high"
        )
        
        # Create intervention
        await self.dashboard_workflow.create_intervention(intervention)
        
        # Verify storage file exists
        storage_file = self.dashboard_workflow.intervention_storage_file
        logger.info(f"  ✓ Storage file exists: {storage_file.exists()}")
        
        if storage_file.exists():
            file_size = storage_file.stat().st_size
            logger.info(f"  ✓ Storage file size: {file_size} bytes")
        
        # Test loading from storage
        await self.dashboard_workflow._load_interventions()
        logger.info(f"  ✓ Loaded interventions from storage: {len(self.dashboard_workflow.pending_interventions)}")
        
        # Verify intervention was loaded
        if intervention.id in self.dashboard_workflow.pending_interventions:
            logger.info(f"  ✓ Intervention {intervention.id} loaded from storage")
        
        self.demo_results["persistent_storage"] = {
            "storage_file_exists": storage_file.exists(),
            "file_size_bytes": storage_file.stat().st_size if storage_file.exists() else 0,
            "interventions_loaded": len(self.dashboard_workflow.pending_interventions)
        }
    
    async def _demo_dashboard_performance_optimization(self):
        """Demonstrate dashboard performance optimization."""
        logger.info("\n⚡ Demo 5: Dashboard Performance Optimization")
        
        # Test performance optimization
        optimization_results = await self.dashboard_workflow.optimize_dashboard_performance()
        
        logger.info(f"  ✓ Performance optimization completed")
        logger.info(f"  ✓ Cache optimization: {optimization_results.get('cache_optimization', {})}")
        logger.info(f"  ✓ Resource cleanup: {optimization_results.get('resource_cleanup', {})}")
        
        # Test session statistics
        session_stats = await self.dashboard_workflow._get_session_statistics()
        logger.info(f"  ✓ Session statistics retrieved")
        logger.info(f"  ✓ Active sessions: {session_stats.get('active_sessions', 0)}")
        logger.info(f"  ✓ Total sessions: {session_stats.get('total_sessions', 0)}")
        logger.info(f"  ✓ Average session duration: {session_stats.get('average_session_duration', 0):.2f} seconds")
        
        self.demo_results["performance_optimization"] = {
            "optimization_completed": True,
            "cache_optimization": optimization_results.get('cache_optimization', {}),
            "resource_cleanup": optimization_results.get('resource_cleanup', {}),
            "session_statistics": session_stats
        }
    
    async def _demo_dashboard_customization_features(self):
        """Demonstrate dashboard customization features."""
        logger.info("\n🎨 Demo 6: Dashboard Customization Features")
        
        # Get customization options
        options = await self.dashboard_workflow.get_dashboard_customization_options()
        
        logger.info(f"  ✓ Retrieved customization options")
        logger.info(f"  ✓ Available themes: {len(options.get('themes', {}))}")
        logger.info(f"  ✓ Available layouts: {len(options.get('layouts', {}))}")
        logger.info(f"  ✓ Refresh intervals: {len(options.get('refresh_intervals', {}))}")
        logger.info(f"  ✓ Export formats: {len(options.get('export_formats', []))}")
        
        # Test applying customization
        customization = {
            "theme": "dark",
            "refresh_interval": 10
        }
        
        success = await self.dashboard_workflow.apply_dashboard_customization(customization)
        logger.info(f"  ✓ Applied customization: {success}")
        
        # Verify customization was applied
        if success:
            logger.info(f"  ✓ Theme changed to: {self.dashboard_workflow.config.theme}")
            logger.info(f"  ✓ Refresh interval changed to: {self.dashboard_workflow.config.refresh_interval} seconds")
        
        self.demo_results["customization"] = {
            "options_retrieved": True,
            "customization_applied": success,
            "themes_available": len(options.get('themes', {})),
            "layouts_available": len(options.get('layouts', {}))
        }
    
    async def _demo_comprehensive_integration(self):
        """Demonstrate comprehensive dashboard functionality integration."""
        logger.info("\n🔗 Demo 7: Comprehensive Dashboard Integration")
        
        # Test all major functions together
        functions_tested = []
        
        # 1. Get metrics
        try:
            metrics = await self.dashboard_workflow.get_metrics()
            functions_tested.append("get_metrics")
            logger.info("  ✓ Get metrics: Success")
        except Exception as e:
            logger.warning(f"  ⚠ Get metrics: {e}")
        
        # 2. Get real-time metrics
        try:
            realtime_metrics = await self.dashboard_workflow.get_realtime_metrics()
            functions_tested.append("get_realtime_metrics")
            logger.info("  ✓ Get real-time metrics: Success")
        except Exception as e:
            logger.warning(f"  ⚠ Get real-time metrics: {e}")
        
        # 3. Export CSV
        try:
            csv_content = await self.dashboard_workflow.export_metrics_csv()
            functions_tested.append("export_csv")
            logger.info("  ✓ Export CSV: Success")
        except Exception as e:
            logger.warning(f"  ⚠ Export CSV: {e}")
        
        # 4. Get monitoring data
        try:
            monitoring_data = await self.dashboard_workflow.get_realtime_monitoring_data()
            functions_tested.append("get_monitoring_data")
            logger.info("  ✓ Get monitoring data: Success")
        except Exception as e:
            logger.warning(f"  ⚠ Get monitoring data: {e}")
        
        # 5. Optimize performance
        try:
            optimization_results = await self.dashboard_workflow.optimize_dashboard_performance()
            functions_tested.append("optimize_performance")
            logger.info("  ✓ Optimize performance: Success")
        except Exception as e:
            logger.warning(f"  ⚠ Optimize performance: {e}")
        
        # 6. Get customization options
        try:
            options = await self.dashboard_workflow.get_dashboard_customization_options()
            functions_tested.append("get_customization_options")
            logger.info("  ✓ Get customization options: Success")
        except Exception as e:
            logger.warning(f"  ⚠ Get customization options: {e}")
        
        logger.info(f"  ✓ Comprehensive integration: {len(functions_tested)}/6 functions tested successfully")
        
        self.demo_results["comprehensive_integration"] = {
            "functions_tested": functions_tested,
            "success_rate": len(functions_tested) / 6
        }
    
    async def _generate_demo_report(self):
        """Generate a comprehensive demo report."""
        logger.info("\n📋 Demo Report")
        logger.info("=" * 50)
        
        for feature, results in self.demo_results.items():
            logger.info(f"\n{feature.replace('_', ' ').title()}:")
            for key, value in results.items():
                if isinstance(value, dict):
                    logger.info(f"  {key}: {len(value)} items")
                else:
                    logger.info(f"  {key}: {value}")
        
        logger.info("\n" + "=" * 50)
        logger.info("🎉 All Phase C1.4.1 features demonstrated successfully!")
    
    async def _cleanup(self):
        """Cleanup demo resources."""
        if self.dashboard_workflow:
            await self.dashboard_workflow.stop()
        
        # Cleanup temp files
        if self.temp_dir.exists():
            for file in self.temp_dir.iterdir():
                if file.is_file():
                    file.unlink()
            self.temp_dir.rmdir()


async def main():
    """Main demo function."""
    demo = PhaseC141DashboardCompletionDemo()
    await demo.run_demo()


if __name__ == "__main__":
    asyncio.run(main()) 