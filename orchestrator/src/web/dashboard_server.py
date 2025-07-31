"""
Dashboard Web Server for Phase 6.2.

This module provides a FastAPI web server that serves the project dashboard
with real-time updates and intervention capabilities.
"""

import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
import json

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from loguru import logger

from ..models.dashboard import (
    DashboardConfig, DashboardFilter, Intervention, InterventionType,
    InterventionStatus
)
from ..workflows.dashboard_workflow import DashboardWorkflow


class DashboardServer:
    """
    FastAPI web server for the project dashboard.
    """
    
    def __init__(self, project_id: str, config: DashboardConfig):
        self.project_id = project_id
        self.config = config
        
        # Initialize FastAPI app
        self.app = FastAPI(
            title="OrchestratorAI Project Dashboard",
            description="Real-time project monitoring and intervention dashboard",
            version="1.0.0"
        )
        
        # Initialize dashboard workflow
        self.dashboard_workflow = DashboardWorkflow(project_id, config)
        
        # Setup templates
        self.templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
        
        # Setup static files
        static_dir = Path(__file__).parent / "static"
        static_dir.mkdir(exist_ok=True)
        self.app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
        
        # Setup routes
        self._setup_routes()
        
        logger.info(f"Dashboard Server initialized for project {project_id}")
    
    def _setup_routes(self):
        """Setup FastAPI routes"""
        
        @self.app.get("/", response_class=HTMLResponse)
        async def dashboard_home(request):
            """Main dashboard page"""
            return self.templates.TemplateResponse(
                "dashboard.html",
                {
                    "request": request,
                    "project_id": self.project_id,
                    "config": self.config.model_dump()
                }
            )
        
        @self.app.get("/api/health")
        async def health_check():
            """Health check endpoint"""
            return {
                "status": "healthy",
                "project_id": self.project_id,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        @self.app.get("/api/metrics")
        async def get_metrics(session_id: Optional[str] = None):
            """Get current dashboard metrics"""
            try:
                metrics = await self.dashboard_workflow.get_metrics(session_id)
                return metrics.model_dump()
            except Exception as e:
                logger.error(f"Failed to get metrics: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/api/session")
        async def create_session(user_id: Optional[str] = None):
            """Create a new dashboard session"""
            try:
                session_id = await self.dashboard_workflow.create_session(user_id)
                return {"session_id": session_id}
            except Exception as e:
                logger.error(f"Failed to create session: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.delete("/api/session/{session_id}")
        async def remove_session(session_id: str):
            """Remove a dashboard session"""
            try:
                await self.dashboard_workflow.remove_session(session_id)
                return {"status": "success"}
            except Exception as e:
                logger.error(f"Failed to remove session: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.put("/api/session/{session_id}/filters")
        async def update_filters(session_id: str, filters: DashboardFilter):
            """Update filters for a session"""
            try:
                await self.dashboard_workflow.update_session_filters(session_id, filters)
                return {"status": "success"}
            except Exception as e:
                logger.error(f"Failed to update filters: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/session/{session_id}")
        async def get_session_info(session_id: str):
            """Get session information"""
            try:
                info = await self.dashboard_workflow.get_session_info(session_id)
                if info:
                    return info
                else:
                    raise HTTPException(status_code=404, detail="Session not found")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to get session info: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/interventions/pending")
        async def get_pending_interventions():
            """Get pending interventions"""
            try:
                interventions = await self.dashboard_workflow.get_pending_interventions()
                return [intervention.model_dump() for intervention in interventions]
            except Exception as e:
                logger.error(f"Failed to get pending interventions: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/interventions/completed")
        async def get_completed_interventions(limit: int = 50):
            """Get completed interventions"""
            try:
                interventions = await self.dashboard_workflow.get_completed_interventions(limit)
                return [intervention.model_dump() for intervention in interventions]
            except Exception as e:
                logger.error(f"Failed to get completed interventions: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/api/interventions")
        async def create_intervention(intervention: Intervention):
            """Create a new intervention"""
            try:
                intervention_id = await self.dashboard_workflow.create_intervention(intervention)
                return {"intervention_id": intervention_id}
            except Exception as e:
                logger.error(f"Failed to create intervention: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/api/interventions/{intervention_id}/execute")
        async def execute_intervention(intervention_id: str, executor_id: str):
            """Execute a pending intervention"""
            try:
                success = await self.dashboard_workflow.execute_intervention(intervention_id, executor_id)
                return {"success": success}
            except Exception as e:
                logger.error(f"Failed to execute intervention: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/export")
        async def export_metrics(format: str = "json"):
            """Export dashboard metrics"""
            try:
                if format.lower() == "json":
                    metrics = await self.dashboard_workflow.get_metrics()
                    return JSONResponse(
                        content=metrics.model_dump(),
                        media_type="application/json"
                    )
                elif format.lower() == "csv":
                    csv_content = await self.dashboard_workflow.export_metrics_csv()
                    from fastapi.responses import Response
                    return Response(
                        content=csv_content,
                        media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=dashboard_metrics_{self.project_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"}
                    )
                else:
                    raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to export metrics: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/status")
        async def get_workflow_status():
            """Get workflow status"""
            try:
                return await self.dashboard_workflow.get_workflow_status()
            except Exception as e:
                logger.error(f"Failed to get workflow status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.websocket("/ws/{session_id}")
        async def websocket_endpoint(websocket: WebSocket, session_id: str):
            """WebSocket endpoint for real-time updates"""
            await self._handle_websocket_connection(websocket, session_id)
    
    async def _handle_websocket_connection(self, websocket: WebSocket, session_id: str):
        """Handle WebSocket connection"""
        try:
            await websocket.accept()
            
            # Store connection
            self.dashboard_workflow.websocket_connections[session_id] = websocket
            
            # Send initial metrics
            metrics = await self.dashboard_workflow.get_metrics(session_id)
            await websocket.send_text(json.dumps({
                "type": "initial_metrics",
                "timestamp": datetime.utcnow().isoformat(),
                "metrics": metrics.model_dump()
            }))
            
            # Keep connection alive and handle messages
            while True:
                try:
                    # Wait for messages from client
                    data = await websocket.receive_text()
                    message = json.loads(data)
                    
                    # Handle different message types
                    await self._handle_websocket_message(websocket, session_id, message)
                    
                except WebSocketDisconnect:
                    logger.info(f"WebSocket disconnected for session {session_id}")
                    break
                except Exception as e:
                    logger.error(f"Error handling WebSocket message: {e}")
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "message": str(e)
                    }))
                    
        except Exception as e:
            logger.error(f"Error in WebSocket connection: {e}")
        finally:
            # Cleanup
            if session_id in self.dashboard_workflow.websocket_connections:
                del self.dashboard_workflow.websocket_connections[session_id]
    
    async def _handle_websocket_message(self, websocket: WebSocket, session_id: str, message: Dict):
        """Handle WebSocket messages from client"""
        try:
            message_type = message.get("type")
            
            if message_type == "ping":
                # Respond to ping
                await websocket.send_text(json.dumps({
                    "type": "pong",
                    "timestamp": datetime.utcnow().isoformat()
                }))
            
            elif message_type == "update_filters":
                # Update session filters
                filters_data = message.get("filters", {})
                filters = DashboardFilter(**filters_data)
                await self.dashboard_workflow.update_session_filters(session_id, filters)
                
                # Send updated metrics
                metrics = await self.dashboard_workflow.get_metrics(session_id)
                await websocket.send_text(json.dumps({
                    "type": "metrics_update",
                    "timestamp": datetime.utcnow().isoformat(),
                    "metrics": metrics.model_dump()
                }))
            
            elif message_type == "create_intervention":
                # Create intervention
                intervention_data = message.get("intervention", {})
                intervention = Intervention(**intervention_data)
                intervention_id = await self.dashboard_workflow.create_intervention(intervention)
                
                await websocket.send_text(json.dumps({
                    "type": "intervention_created",
                    "intervention_id": intervention_id,
                    "timestamp": datetime.utcnow().isoformat()
                }))
            
            elif message_type == "execute_intervention":
                # Execute intervention
                intervention_id = message.get("intervention_id")
                executor_id = message.get("executor_id", "dashboard_user")
                
                success = await self.dashboard_workflow.execute_intervention(intervention_id, executor_id)
                
                await websocket.send_text(json.dumps({
                    "type": "intervention_executed",
                    "intervention_id": intervention_id,
                    "success": success,
                    "timestamp": datetime.utcnow().isoformat()
                }))
            
            else:
                logger.warning(f"Unknown WebSocket message type: {message_type}")
                
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {e}")
            await websocket.send_text(json.dumps({
                "type": "error",
                "message": str(e)
            }))
    
    async def start(self):
        """Start the dashboard server"""
        try:
            # Start dashboard workflow
            success = await self.dashboard_workflow.start()
            if not success:
                raise Exception("Failed to start dashboard workflow")
            
            logger.info("Dashboard Server started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Dashboard Server: {e}")
            return False
    
    async def stop(self):
        """Stop the dashboard server"""
        try:
            # Stop dashboard workflow
            await self.dashboard_workflow.stop()
            
            logger.info("Dashboard Server stopped successfully")
            
        except Exception as e:
            logger.error(f"Error during Dashboard Server shutdown: {e}")
    
    def get_app(self) -> FastAPI:
        """Get the FastAPI app instance"""
        return self.app 