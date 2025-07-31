"""
CLI interface for Orchestrator AI with Temporal integration.

This module provides a command-line interface for interacting with the
Orchestrator AI system, allowing users to start projects, check status,
and manage workflows.
"""

import asyncio
import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from loguru import logger

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from main import OrchestratorAIApplication


class OrchestratorCLI:
    """CLI interface for Orchestrator AI"""
    
    def __init__(self):
        self.app = OrchestratorAIApplication()
        self.initialized = False
    
    async def initialize(self):
        """Initialize the application"""
        if not self.initialized:
            await self.app.initialize()
            self.initialized = True
    
    async def start_project(self, args):
        """Start a new project"""
        await self.initialize()
        
        project_id = args.project_id or f"project-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        initial_request = args.request
        
        if not initial_request:
            print("Error: Initial request is required")
            return 1
        
        try:
            workflow_id = await self.app.start_project(project_id, initial_request)
            print(f"✅ Project '{project_id}' started successfully")
            print(f"   Workflow ID: {workflow_id}")
            return 0
            
        except Exception as e:
            print(f"❌ Failed to start project: {e}")
            return 1
    
    async def status(self, args):
        """Get project status"""
        await self.initialize()
        
        if args.project_id:
            # Get specific project status
            status = await self.app.get_project_status(args.project_id)
            if "error" in status:
                print(f"❌ {status['error']}")
                return 1
            
            print(f"📊 Project Status: {args.project_id}")
            print(json.dumps(status, indent=2, default=str))
            
        else:
            # Get all projects status
            status = await self.app.get_all_projects_status()
            if "error" in status:
                print(f"❌ {status['error']}")
                return 1
            
            print("📊 All Projects Status:")
            print(json.dumps(status, indent=2, default=str))
        
        return 0
    
    async def cancel_project(self, args):
        """Cancel a project"""
        await self.initialize()
        
        if not args.project_id:
            print("Error: Project ID is required")
            return 1
        
        try:
            success = await self.app.cancel_project(args.project_id)
            if success:
                print(f"✅ Project '{args.project_id}' cancelled successfully")
                return 0
            else:
                print(f"❌ Failed to cancel project '{args.project_id}'")
                return 1
                
        except Exception as e:
            print(f"❌ Error cancelling project: {e}")
            return 1
    
    async def demo(self, args):
        """Start a demo project"""
        await self.initialize()
        
        try:
            workflow_id = await self.app.start_demo_project()
            print("🚀 Demo project started successfully!")
            print(f"   Workflow ID: {workflow_id}")
            print("\n📋 Demo project will build an e-commerce application with:")
            print("   - User authentication (login/register)")
            print("   - Product catalog with search and filtering")
            print("   - Shopping cart functionality")
            print("   - Order management")
            print("   - Admin panel for product management")
            print("\n💡 Use 'status' command to check progress")
            return 0
            
        except Exception as e:
            print(f"❌ Failed to start demo project: {e}")
            return 1
    
    async def list_workflows(self, args):
        """List all workflow types"""
        print("🔧 Available Workflow Types:")
        print("   - hierarchical_orchestrator: Main project orchestration")
        print("   - planning: Requirements and project planning")
        print("   - development: Code development tasks")
        print("   - testing: Quality assurance and testing")
        print("   - integration: Code integration and deployment")
        print("   - error_handling: Error resolution and recovery")
        print("   - monitoring: System monitoring and observability")
        print("   - dashboard: Web dashboard for project management")
        print("   - hitl: Human-in-the-loop interactions")
        print("   - cookbook: Knowledge management and templates")
        print("   - library_evaluation: Package and library evaluation")
        print("   - performance_optimization: Performance tuning")
        print("   - mutation_testing: Advanced testing with mutation analysis")
        return 0
    
    async def cleanup(self, args):
        """Clean up completed workflows"""
        await self.initialize()
        
        try:
            await self.app.temporal_integration.cleanup_completed_workflows()
            print("🧹 Cleanup completed successfully")
            return 0
            
        except Exception as e:
            print(f"❌ Error during cleanup: {e}")
            return 1


def create_parser():
    """Create the argument parser"""
    parser = argparse.ArgumentParser(
        description="Orchestrator AI CLI - Autonomous Web Application Development",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Start a demo project
  python cli.py demo

  # Start a custom project
  python cli.py start --project-id my-project --request "Build a blog application"

  # Check project status
  python cli.py status --project-id my-project

  # Check all projects status
  python cli.py status

  # Cancel a project
  python cli.py cancel --project-id my-project

  # List available workflow types
  python cli.py list-workflows

  # Clean up completed workflows
  python cli.py cleanup
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Start project command
    start_parser = subparsers.add_parser('start', help='Start a new project')
    start_parser.add_argument('--project-id', help='Project ID (auto-generated if not provided)')
    start_parser.add_argument('--request', required=True, help='Initial project request')
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Get project status')
    status_parser.add_argument('--project-id', help='Specific project ID (optional)')
    
    # Cancel command
    cancel_parser = subparsers.add_parser('cancel', help='Cancel a project')
    cancel_parser.add_argument('--project-id', required=True, help='Project ID to cancel')
    
    # Demo command
    subparsers.add_parser('demo', help='Start a demo project')
    
    # List workflows command
    subparsers.add_parser('list-workflows', help='List available workflow types')
    
    # Cleanup command
    subparsers.add_parser('cleanup', help='Clean up completed workflows')
    
    return parser


async def main():
    """Main CLI entry point"""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Set up logging
    logger.add(
        "logs/orchestrator-cli.log",
        rotation="1 day",
        retention="7 days",
        level="INFO"
    )
    
    cli = OrchestratorCLI()
    
    try:
        # Execute the command
        if args.command == 'start':
            return await cli.start_project(args)
        elif args.command == 'status':
            return await cli.status(args)
        elif args.command == 'cancel':
            return await cli.cancel_project(args)
        elif args.command == 'demo':
            return await cli.demo(args)
        elif args.command == 'list-workflows':
            return await cli.list_workflows(args)
        elif args.command == 'cleanup':
            return await cli.cleanup(args)
        else:
            print(f"Unknown command: {args.command}")
            return 1
            
    except KeyboardInterrupt:
        print("\n⚠️  Operation cancelled by user")
        return 1
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        logger.exception("CLI error")
        return 1
    finally:
        # Cleanup
        if cli.initialized:
            await cli.app.cleanup()


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code) 