"""
Dashboard Launcher for Phase 6.2.

This script launches the project dashboard web server.
"""

import asyncio
import uvicorn
from pathlib import Path
import argparse
import sys
import os

from loguru import logger

# Add the orchestrator src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from .dashboard_server import DashboardServer
from ..models.dashboard import DashboardConfig


async def main():
    """Main function to launch the dashboard"""
    parser = argparse.ArgumentParser(description="Launch OrchestratorAI Project Dashboard")
    parser.add_argument("--project-id", default="default", help="Project ID for the dashboard")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind the server to")
    parser.add_argument("--port", type=int, default=8080, help="Port to bind the server to")
    parser.add_argument("--refresh-interval", type=int, default=30, help="Metrics refresh interval in seconds")
    parser.add_argument("--max-tasks", type=int, default=50, help="Maximum tasks to display")
    parser.add_argument("--max-alerts", type=int, default=20, help="Maximum alerts to display")
    parser.add_argument("--max-interventions", type=int, default=10, help="Maximum interventions to display")
    parser.add_argument("--enable-real-time", action="store_true", default=True, help="Enable real-time updates")
    parser.add_argument("--enable-export", action="store_true", default=True, help="Enable data export")
    parser.add_argument("--enable-interventions", action="store_true", default=True, help="Enable intervention capabilities")
    parser.add_argument("--theme", default="light", help="Dashboard theme")
    parser.add_argument("--language", default="en", help="Dashboard language")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    
    args = parser.parse_args()
    
    # Create dashboard configuration
    config = DashboardConfig(
        refresh_interval=args.refresh_interval,
        max_tasks_display=args.max_tasks,
        max_alerts_display=args.max_alerts,
        max_interventions_display=args.max_interventions,
        enable_real_time_updates=args.enable_real_time,
        enable_export=args.enable_export,
        enable_interventions=args.enable_interventions,
        theme=args.theme,
        language=args.language
    )
    
    try:
        # Create and start dashboard server
        dashboard_server = DashboardServer(args.project_id, config)
        
        # Start the dashboard workflow
        success = await dashboard_server.start()
        if not success:
            logger.error("Failed to start dashboard server")
            return 1
        
        logger.info(f"Dashboard server started successfully")
        logger.info(f"Project ID: {args.project_id}")
        logger.info(f"Server URL: http://{args.host}:{args.port}")
        logger.info(f"Refresh interval: {args.refresh_interval} seconds")
        logger.info(f"Real-time updates: {'Enabled' if args.enable_real_time else 'Disabled'}")
        logger.info(f"Interventions: {'Enabled' if args.enable_interventions else 'Disabled'}")
        
        # Run the FastAPI server
        app = dashboard_server.get_app()
        
        # Configure uvicorn
        uvicorn_config = {
            "app": app,
            "host": args.host,
            "port": args.port,
            "log_level": "debug" if args.debug else "info",
            "reload": args.debug,
            "access_log": True
        }
        
        # Start the server
        uvicorn.run(**uvicorn_config)
        
    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down...")
    except Exception as e:
        logger.error(f"Error running dashboard: {e}")
        return 1
    finally:
        # Cleanup
        try:
            await dashboard_server.stop()
            logger.info("Dashboard server stopped")
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code) 