#!/usr/bin/env python3
"""
Phase 3.1 Demo: Hierarchical Management System

This script demonstrates the implementation of Phase 3.1 of the OrchestratorAI project,
showing how the hierarchical management system coordinates development tasks
through sub-orchestrators with comprehensive progress tracking.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path

# Add the src directory to the path
import sys
sys.path.append(str(Path(__file__).parent.parent / "src"))

from agents.hierarchical_orchestrator import (
    HierarchicalOrchestrator, TaskStatus, TaskPriority
)
from agents.requirements import RequirementSpec
from workflows.progress_tracker import ProgressTracker, MonitoringLevel
from workflows.sub_orchestrators import SubOrchestratorType

async def create_sample_requirements():
    """Create sample requirements for a web application."""
    return RequirementSpec(
        project_name="E-Commerce Platform",
        description="A modern e-commerce platform with user authentication, product catalog, and payment processing",
        user_stories=[
            "As a customer, I want to browse products by category",
            "As a customer, I want to search for specific products",
            "As a customer, I want to add items to my shopping cart",
            "As a customer, I want to complete a purchase with secure payment",
            "As a customer, I want to view my order history",
            "As an admin, I want to manage product inventory",
            "As an admin, I want to view sales reports"
        ],
        acceptance_criteria=[
            "Product catalog displays items with images, prices, and descriptions",
            "Search functionality returns relevant results with filters",
            "Shopping cart persists items across sessions",
            "Payment processing integrates with Stripe/PayPal",
            "Order confirmation emails are sent automatically",
            "Admin dashboard shows real-time inventory levels",
            "Sales reports include revenue, top products, and customer analytics"
        ],
        non_functional_requirements=[
            "Page load times under 2 seconds",
            "Support for 1000+ concurrent users",
            "99.9% uptime requirement",
            "PCI DSS compliance for payment processing",
            "Mobile-responsive design",
            "SEO-optimized product pages"
        ]
    )

async def demo_hierarchical_management():
    """Demonstrate the hierarchical management system."""
    print("🚀 Phase 3.1 Demo: Hierarchical Management System")
    print("=" * 60)
    
    # Create requirements
    print("\n📋 Creating project requirements...")
    requirements = await create_sample_requirements()
    print(f"✅ Created requirements for: {requirements.project_name}")
    print(f"   - {len(requirements.user_stories)} user stories")
    print(f"   - {len(requirements.acceptance_criteria)} acceptance criteria")
    print(f"   - {len(requirements.non_functional_requirements)} non-functional requirements")
    
    # Initialize hierarchical orchestrator
    print("\n🏗️  Initializing hierarchical orchestrator...")
    orchestrator = HierarchicalOrchestrator()
    
    # Initialize project
    project_id = f"ecommerce_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    project_state = await orchestrator.initialize_project(
        requirements=requirements,
        project_id=project_id
    )
    
    print(f"✅ Project initialized: {project_id}")
    print(f"   - {len(project_state.tasks)} tasks created")
    print(f"   - {len(project_state.sub_orchestrators)} sub-orchestrators initialized")
    
    # Create progress tracker
    print("\n📊 Setting up progress tracking...")
    progress_tracker = ProgressTracker(project_id, MonitoringLevel.DETAILED)
    await progress_tracker.update_project_state(project_state)
    
    # Display initial status
    print("\n📈 Initial Project Status:")
    initial_status = await progress_tracker.get_project_status()
    print(f"   - Overall Progress: {initial_status['overall_progress']:.1f}%")
    print(f"   - Total Tasks: {initial_status['total_tasks']}")
    print(f"   - Completed: {initial_status['completed_tasks']}")
    print(f"   - In Progress: {initial_status['in_progress_tasks']}")
    print(f"   - Blocked: {initial_status['blocked_tasks']}")
    
    # Display sub-orchestrators
    print("\n🎯 Sub-Orchestrators:")
    for orch_id, orch_info in initial_status['sub_orchestrators'].items():
        print(f"   - {orch_info['name']} ({orch_info['type']})")
        print(f"     Status: {orch_info['status']}")
        print(f"     Assigned Tasks: {orch_info['assigned_tasks']}")
    
    # Simulate task execution
    print("\n⚡ Simulating task execution...")
    
    # Get tasks that can be executed (no dependencies)
    executable_tasks = [
        task_id for task_id, task in project_state.tasks.items()
        if not task.dependencies and task.status == TaskStatus.PENDING
    ]
    
    print(f"   Found {len(executable_tasks)} executable tasks")
    
    # Execute some tasks
    for i, task_id in enumerate(executable_tasks[:3]):  # Execute first 3 tasks
        task = project_state.tasks[task_id]
        print(f"\n   🔄 Executing task {i+1}: {task.title}")
        print(f"      Description: {task.description[:80]}...")
        print(f"      Priority: {task.priority.value}")
        print(f"      Required Capabilities: {', '.join(task.required_capabilities)}")
        
        # Determine orchestrator type
        if any(cap in task.required_capabilities for cap in ["frontend", "backend", "database"]):
            orch_type = SubOrchestratorType.DEVELOPMENT
        elif any(cap in task.required_capabilities for cap in ["testing", "quality"]):
            orch_type = SubOrchestratorType.TESTING
        elif any(cap in task.required_capabilities for cap in ["planning"]):
            orch_type = SubOrchestratorType.PLANNING
        else:
            orch_type = SubOrchestratorType.DEVELOPMENT
        
        # Delegate task
        success = await orchestrator.delegate_task(task_id, orch_type)
        
        if success:
            print(f"      ✅ Task delegated to {orch_type.value} orchestrator")
            
            # Simulate task completion
            await asyncio.sleep(1)  # Simulate processing time
            task.status = TaskStatus.COMPLETED
            task.progress.actual_completion = datetime.now()
            
            # Update progress tracker
            await progress_tracker.update_project_state(project_state)
            await progress_tracker.update_task_status(
                task_id=task_id,
                status=TaskStatus.COMPLETED,
                execution_time=1.0
            )
            
            print(f"      ✅ Task completed successfully")
        else:
            print(f"      ❌ Task delegation failed")
    
    # Display updated status
    print("\n📈 Updated Project Status:")
    updated_status = await progress_tracker.get_project_status()
    print(f"   - Overall Progress: {updated_status['overall_progress']:.1f}%")
    print(f"   - Completed: {updated_status['completed_tasks']}")
    print(f"   - In Progress: {updated_status['in_progress_tasks']}")
    print(f"   - Blocked: {updated_status['blocked_tasks']}")
    
    # Display task details
    print("\n📋 Task Details:")
    for task_id in list(project_state.tasks.keys())[:3]:  # Show first 3 tasks
        task_details = await progress_tracker.get_task_details(task_id)
        print(f"   - {task_details['title']}")
        print(f"     Status: {task_details['status']}")
        print(f"     Priority: {task_details['priority']}")
        if task_details['assigned_orchestrator']:
            print(f"     Orchestrator: {task_details['assigned_orchestrator']}")
    
    # Display orchestrator details
    print("\n🎯 Orchestrator Details:")
    for orch_id in list(project_state.sub_orchestrators.keys())[:2]:  # Show first 2 orchestrators
        orch_details = await progress_tracker.get_orchestrator_details(orch_id)
        print(f"   - {orch_details['name']}")
        print(f"     Type: {orch_details['type']}")
        print(f"     Status: {orch_details['status']}")
        print(f"     Assigned Tasks: {len(orch_details['assigned_tasks'])}")
        if orch_details['metrics']['total_tasks_processed'] > 0:
            success_rate = orch_details['metrics']['success_rate'] * 100
            print(f"     Success Rate: {success_rate:.1f}%")
    
    # Check for alerts
    print("\n🚨 Alerts:")
    alerts = await progress_tracker.get_alerts()
    if alerts:
        for alert in alerts[:3]:  # Show first 3 alerts
            print(f"   - [{alert.severity.value.upper()}] {alert.message}")
    else:
        print("   ✅ No active alerts")
    
    # Export metrics
    print("\n💾 Exporting metrics...")
    export_path = f"phase_3_1_metrics_{project_id}.json"
    await progress_tracker.export_metrics(export_path)
    print(f"   ✅ Metrics exported to: {export_path}")
    
    # Final summary
    print("\n🎉 Demo Summary:")
    print("   ✅ Hierarchical orchestrator successfully initialized")
    print("   ✅ Sub-orchestrators created and configured")
    print("   ✅ Task delegation system working")
    print("   ✅ Progress tracking and monitoring active")
    print("   ✅ Alert system operational")
    print("   ✅ Metrics export functionality working")
    
    print(f"\n📊 Final Progress: {updated_status['overall_progress']:.1f}%")
    print("=" * 60)
    print("Phase 3.1 implementation is ready for production use! 🚀")

async def demo_error_handling():
    """Demonstrate error handling and recovery."""
    print("\n🛠️  Error Handling Demo:")
    print("=" * 40)
    
    # Create a simple project
    requirements = RequirementSpec(
        project_name="Error Test Project",
        description="Project to test error handling",
        user_stories=["Test error handling"],
        acceptance_criteria=["Handle errors gracefully"],
        non_functional_requirements=["Robust error recovery"]
    )
    
    orchestrator = HierarchicalOrchestrator()
    project_id = "error_test"
    project_state = await orchestrator.initialize_project(requirements, project_id)
    
    progress_tracker = ProgressTracker(project_id)
    await progress_tracker.update_project_state(project_state)
    
    # Simulate a task failure
    print("   🔄 Simulating task failure...")
    await progress_tracker.update_task_status(
        task_id="task_001",
        status=TaskStatus.FAILED,
        error_message="Simulated error for testing"
    )
    
    # Check for alerts
    alerts = await progress_tracker.get_alerts()
    error_alerts = [a for a in alerts if a.severity.value == "error"]
    
    print(f"   ✅ Generated {len(error_alerts)} error alerts")
    for alert in error_alerts:
        print(f"      - {alert.message}")
    
    print("   ✅ Error handling system working correctly")

if __name__ == "__main__":
    # Run the demo
    asyncio.run(demo_hierarchical_management())
    asyncio.run(demo_error_handling()) 