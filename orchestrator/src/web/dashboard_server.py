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


class WebSocketConnectionManager:
    """Enhanced WebSocket connection manager for Phase 10.2.3"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        self.broadcast_queue: asyncio.Queue = asyncio.Queue()
        self.heartbeat_interval = 30  # seconds
        self.max_connections = 100
        
    async def connect(self, session_id: str, websocket: WebSocket, metadata: Dict[str, Any] = None):
        """Connect a new WebSocket client"""
        try:
            if len(self.active_connections) >= self.max_connections:
                await websocket.close(code=1008, reason="Maximum connections reached")
                return False
                
            await websocket.accept()
            self.active_connections[session_id] = websocket
            self.connection_metadata[session_id] = {
                "connected_at": datetime.utcnow(),
                "last_heartbeat": datetime.utcnow(),
                "message_count": 0,
                "metadata": metadata or {}
            }
            
            logger.info(f"WebSocket connected: {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect WebSocket {session_id}: {e}")
            return False
    
    async def disconnect(self, session_id: str):
        """Disconnect a WebSocket client"""
        try:
            if session_id in self.active_connections:
                websocket = self.active_connections[session_id]
                await websocket.close()
                del self.active_connections[session_id]
                
            if session_id in self.connection_metadata:
                del self.connection_metadata[session_id]
                
            logger.info(f"WebSocket disconnected: {session_id}")
            
        except Exception as e:
            logger.error(f"Error disconnecting WebSocket {session_id}: {e}")
    
    async def send_personal_message(self, session_id: str, message: Dict[str, Any]):
        """Send a message to a specific client"""
        try:
            if session_id in self.active_connections:
                websocket = self.active_connections[session_id]
                await websocket.send_text(json.dumps(message))
                
                # Update metadata
                if session_id in self.connection_metadata:
                    self.connection_metadata[session_id]["message_count"] += 1
                    
                return True
            return False
            
        except Exception as e:
            logger.error(f"Failed to send message to {session_id}: {e}")
            await self.disconnect(session_id)
            return False
    
    async def broadcast(self, message: Dict[str, Any], exclude_session: Optional[str] = None):
        """Broadcast a message to all connected clients"""
        try:
            disconnected = []
            
            for session_id, websocket in self.active_connections.items():
                if session_id == exclude_session:
                    continue
                    
                try:
                    await websocket.send_text(json.dumps(message))
                    
                    # Update metadata
                    if session_id in self.connection_metadata:
                        self.connection_metadata[session_id]["message_count"] += 1
                        
                except Exception as e:
                    logger.warning(f"Failed to broadcast to {session_id}: {e}")
                    disconnected.append(session_id)
            
            # Clean up disconnected clients
            for session_id in disconnected:
                await self.disconnect(session_id)
                
        except Exception as e:
            logger.error(f"Error broadcasting message: {e}")
    
    async def get_connection_stats(self) -> Dict[str, Any]:
        """Get connection statistics"""
        return {
            "total_connections": len(self.active_connections),
            "max_connections": self.max_connections,
            "connection_details": {
                session_id: {
                    "connected_at": metadata["connected_at"].isoformat(),
                    "last_heartbeat": metadata["last_heartbeat"].isoformat(),
                    "message_count": metadata["message_count"],
                    "uptime_seconds": (datetime.utcnow() - metadata["connected_at"]).total_seconds()
                }
                for session_id, metadata in self.connection_metadata.items()
            }
        }
    
    async def update_heartbeat(self, session_id: str):
        """Update heartbeat for a connection"""
        if session_id in self.connection_metadata:
            self.connection_metadata[session_id]["last_heartbeat"] = datetime.utcnow()
    
    async def cleanup_stale_connections(self):
        """Clean up stale connections"""
        try:
            current_time = datetime.utcnow()
            stale_connections = []
            
            for session_id, metadata in self.connection_metadata.items():
                time_since_heartbeat = (current_time - metadata["last_heartbeat"]).total_seconds()
                if time_since_heartbeat > self.heartbeat_interval * 2:  # 2x heartbeat interval
                    stale_connections.append(session_id)
            
            for session_id in stale_connections:
                logger.warning(f"Cleaning up stale connection: {session_id}")
                await self.disconnect(session_id)
                
        except Exception as e:
            logger.error(f"Error cleaning up stale connections: {e}")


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
        
        # Initialize WebSocket connection manager
        self.websocket_manager = WebSocketConnectionManager()
        
        # Setup templates
        self.templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
        
        # Setup static files
        static_dir = Path(__file__).parent / "static"
        static_dir.mkdir(exist_ok=True)
        self.app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
        
        # Background tasks
        self.cleanup_task: Optional[asyncio.Task] = None
        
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
                "timestamp": datetime.utcnow().isoformat(),
                "websocket_stats": await self.websocket_manager.get_connection_stats()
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
        
        @self.app.get("/api/metrics/realtime")
        async def get_realtime_metrics(session_id: Optional[str] = None):
            """Get real-time metrics with enhanced data"""
            try:
                metrics = await self.dashboard_workflow.get_metrics(session_id)
                metrics_data = metrics.model_dump()
                
                # Add real-time specific data
                metrics_data["realtime"] = {
                    "timestamp": datetime.utcnow().isoformat(),
                    "websocket_connections": len(self.websocket_manager.active_connections),
                    "last_update": self.dashboard_workflow.last_metrics_update.isoformat(),
                    "update_frequency": self.config.refresh_interval
                }
                
                return metrics_data
            except Exception as e:
                logger.error(f"Failed to get real-time metrics: {e}")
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
                await self.websocket_manager.disconnect(session_id)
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
                
                # Broadcast intervention creation to all connected clients
                await self.websocket_manager.broadcast({
                    "type": "intervention_created",
                    "intervention_id": intervention_id,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                return {"intervention_id": intervention_id}
            except Exception as e:
                logger.error(f"Failed to create intervention: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/api/interventions/{intervention_id}/execute")
        async def execute_intervention(intervention_id: str, executor_id: str):
            """Execute a pending intervention"""
            try:
                success = await self.dashboard_workflow.execute_intervention(intervention_id, executor_id)
                
                # Broadcast intervention execution to all connected clients
                await self.websocket_manager.broadcast({
                    "type": "intervention_executed",
                    "intervention_id": intervention_id,
                    "success": success,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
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
        
        @self.app.post("/api/reports/generate")
        async def generate_report(report_request: dict):
            """Generate a comprehensive report"""
            try:
                from ..models.reporting import ReportRequest
                
                # Convert dict to ReportRequest
                request = ReportRequest(**report_request)
                
                # Generate report
                job_id = await self.dashboard_workflow.generate_report(request)
                
                return {"job_id": job_id, "status": "started"}
                
            except Exception as e:
                logger.error(f"Failed to generate report: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/reports/{job_id}/status")
        async def get_report_status(job_id: str):
            """Get the status of a report generation job"""
            try:
                job = await self.dashboard_workflow.get_report_status(job_id)
                if job:
                    return job.model_dump()
                else:
                    raise HTTPException(status_code=404, detail="Report job not found")
                    
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to get report status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/reports/{job_id}/result")
        async def get_report_result(job_id: str):
            """Get the result of a completed report"""
            try:
                result = await self.dashboard_workflow.get_report_result(job_id)
                if result:
                    return result
                else:
                    raise HTTPException(status_code=404, detail="Report result not found or job not completed")
                    
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to get report result: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.delete("/api/reports/{job_id}")
        async def cancel_report(job_id: str):
            """Cancel a running report generation job"""
            try:
                success = await self.dashboard_workflow.cancel_report(job_id)
                if success:
                    return {"status": "cancelled"}
                else:
                    raise HTTPException(status_code=400, detail="Failed to cancel report or job not found")
                    
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to cancel report: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/reports/history")
        async def get_report_history(limit: int = 50):
            """Get recent report generation history"""
            try:
                history = await self.dashboard_workflow.get_report_history(limit)
                return [job.model_dump() for job in history]
                
            except Exception as e:
                logger.error(f"Failed to get report history: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/reports/comprehensive")
        async def export_comprehensive_report(format: str = "json", period: str = "daily"):
            """Export a comprehensive report in the specified format"""
            try:
                report_content = await self.dashboard_workflow.export_comprehensive_report(format, period)
                
                if format.lower() == "json":
                    return JSONResponse(
                        content=json.loads(report_content),
                        media_type="application/json"
                    )
                elif format.lower() == "csv":
                    from fastapi.responses import Response
                    return Response(
                        content=report_content,
                        media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=comprehensive_report_{self.project_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"}
                    )
                elif format.lower() == "html":
                    from fastapi.responses import Response
                    return Response(
                        content=report_content,
                        media_type="text/html",
                        headers={"Content-Disposition": f"attachment; filename=comprehensive_report_{self.project_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.html"}
                    )
                elif format.lower() == "markdown":
                    from fastapi.responses import Response
                    return Response(
                        content=report_content,
                        media_type="text/markdown",
                        headers={"Content-Disposition": f"attachment; filename=comprehensive_report_{self.project_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.md"}
                    )
                else:
                    raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")
                    
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to export comprehensive report: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/analytics/summary")
        async def get_analytics_summary():
            """Get analytics summary"""
            try:
                analytics = await self.dashboard_workflow.get_analytics_summary()
                return analytics
                
            except Exception as e:
                logger.error(f"Failed to get analytics summary: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/status")
        async def get_workflow_status():
            """Get workflow status"""
            try:
                return await self.dashboard_workflow.get_workflow_status()
            except Exception as e:
                logger.error(f"Failed to get workflow status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/sessions")
        async def get_all_sessions(include_inactive: bool = False):
            """Get all dashboard sessions"""
            try:
                sessions = await self.dashboard_workflow.get_all_sessions(include_inactive)
                return sessions
            except Exception as e:
                logger.error(f"Failed to get all sessions: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/api/sessions/{session_id}/heartbeat")
        async def update_session_heartbeat(session_id: str):
            """Update session heartbeat to keep it active"""
            try:
                if session_id in self.dashboard_workflow.sessions:
                    session = self.dashboard_workflow.sessions[session_id]
                    session.last_activity = datetime.utcnow()
                    await self.dashboard_workflow._save_sessions()
                    return {"status": "success", "last_activity": session.last_activity.isoformat()}
                else:
                    raise HTTPException(status_code=404, detail="Session not found")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to update session heartbeat: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/sessions/statistics")
        async def get_session_statistics():
            """Get session statistics"""
            try:
                stats = await self.dashboard_workflow._get_session_statistics()
                return stats
            except Exception as e:
                logger.error(f"Failed to get session statistics: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.get("/api/websocket/stats")
        async def get_websocket_stats():
            """Get WebSocket connection statistics"""
            try:
                if self.websocket_manager:
                    stats = await self.websocket_manager.get_connection_stats()
                    return stats
                else:
                    return {"error": "WebSocket manager not available"}
            except Exception as e:
                logger.error(f"Failed to get WebSocket stats: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.post("/api/dashboard/optimize")
        async def optimize_dashboard():
            """Optimize dashboard performance"""
            try:
                optimization_results = await self.dashboard_workflow.optimize_dashboard_performance()
                return optimization_results
            except Exception as e:
                logger.error(f"Failed to optimize dashboard: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.get("/api/dashboard/customization")
        async def get_customization_options():
            """Get available dashboard customization options"""
            try:
                options = await self.dashboard_workflow.get_dashboard_customization_options()
                return options
            except Exception as e:
                logger.error(f"Failed to get customization options: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.post("/api/dashboard/customization")
        async def apply_customization(customization: dict):
            """Apply dashboard customization settings"""
            try:
                success = await self.dashboard_workflow.apply_dashboard_customization(customization)
                if success:
                    return {"status": "success", "message": "Customization applied successfully"}
                else:
                    raise HTTPException(status_code=400, detail="Failed to apply customization")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to apply customization: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.get("/api/dashboard/performance")
        async def get_dashboard_performance():
            """Get dashboard performance metrics"""
            try:
                # Get session statistics
                session_stats = await self.dashboard_workflow._get_session_statistics()
                
                # Get WebSocket stats
                websocket_stats = {}
                if self.websocket_manager:
                    websocket_stats = await self.websocket_manager.get_connection_stats()
                
                # Get cache performance
                cache_performance = {
                    "cache_age_seconds": (datetime.utcnow() - self.dashboard_workflow.last_metrics_update).total_seconds(),
                    "cache_ttl": self.dashboard_workflow.cache_ttl,
                    "cache_size_bytes": len(str(self.dashboard_workflow.metrics_cache.model_dump())) if self.dashboard_workflow.metrics_cache else 0
                }
                
                return {
                    "session_statistics": session_stats,
                    "websocket_statistics": websocket_stats,
                    "cache_performance": cache_performance,
                    "intervention_counts": {
                        "pending": len(self.dashboard_workflow.pending_interventions),
                        "completed": len(self.dashboard_workflow.completed_interventions)
                    }
                }
            except Exception as e:
                logger.error(f"Failed to get dashboard performance: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.get("/api/monitoring/realtime")
        async def get_realtime_monitoring():
            """Get real-time monitoring data"""
            try:
                monitoring_data = await self.dashboard_workflow.get_realtime_monitoring_data()
                return monitoring_data
            except Exception as e:
                logger.error(f"Failed to get real-time monitoring data: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.app.post("/api/monitoring/setup")
        async def setup_monitoring():
            """Setup real-time monitoring integration"""
            try:
                success = await self.dashboard_workflow.setup_realtime_monitoring()
                if success:
                    return {"status": "success", "message": "Real-time monitoring setup completed"}
                else:
                    raise HTTPException(status_code=500, detail="Failed to setup monitoring")
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Failed to setup monitoring: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.websocket("/ws/{session_id}")
        async def websocket_endpoint(websocket: WebSocket, session_id: str):
            """Enhanced WebSocket endpoint for real-time updates"""
            await self._handle_websocket_connection(websocket, session_id)
    
    async def _handle_websocket_connection(self, websocket: WebSocket, session_id: str):
        """Handle WebSocket connection with enhanced features"""
        try:
            # Connect using the manager
            metadata = {
                "user_agent": websocket.headers.get("user-agent", "unknown"),
                "ip_address": websocket.client.host if websocket.client else "unknown"
            }
            
            connected = await self.websocket_manager.connect(session_id, websocket, metadata)
            if not connected:
                return
            
            # Send initial metrics
            metrics = await self.dashboard_workflow.get_metrics(session_id)
            await self.websocket_manager.send_personal_message(session_id, {
                "type": "initial_metrics",
                "timestamp": datetime.utcnow().isoformat(),
                "metrics": metrics.model_dump(),
                "session_id": session_id
            })
            
            # Send connection confirmation
            await self.websocket_manager.send_personal_message(session_id, {
                "type": "connection_established",
                "session_id": session_id,
                "timestamp": datetime.utcnow().isoformat(),
                "config": {
                    "refresh_interval": self.config.refresh_interval,
                    "enable_real_time_updates": self.config.enable_real_time_updates
                }
            })
            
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
                    await self.websocket_manager.send_personal_message(session_id, {
                        "type": "error",
                        "message": str(e),
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    
        except Exception as e:
            logger.error(f"Error in WebSocket connection: {e}")
        finally:
            # Cleanup
            await self.websocket_manager.disconnect(session_id)
    
    async def _handle_websocket_message(self, websocket: WebSocket, session_id: str, message: Dict):
        """Handle WebSocket messages from client with enhanced features"""
        try:
            message_type = message.get("type")
            
            # Update heartbeat
            await self.websocket_manager.update_heartbeat(session_id)
            
            if message_type == "ping":
                # Respond to ping
                await self.websocket_manager.send_personal_message(session_id, {
                    "type": "pong",
                    "timestamp": datetime.utcnow().isoformat(),
                    "session_id": session_id
                })
            
            elif message_type == "update_filters":
                # Update session filters
                filters_data = message.get("filters", {})
                filters = DashboardFilter(**filters_data)
                await self.dashboard_workflow.update_session_filters(session_id, filters)
                
                # Send updated metrics
                metrics = await self.dashboard_workflow.get_metrics(session_id)
                await self.websocket_manager.send_personal_message(session_id, {
                    "type": "metrics_update",
                    "timestamp": datetime.utcnow().isoformat(),
                    "metrics": metrics.model_dump(),
                    "session_id": session_id
                })
            
            elif message_type == "create_intervention":
                # Create intervention
                intervention_data = message.get("intervention", {})
                intervention = Intervention(**intervention_data)
                intervention_id = await self.dashboard_workflow.create_intervention(intervention)
                
                await self.websocket_manager.send_personal_message(session_id, {
                    "type": "intervention_created",
                    "intervention_id": intervention_id,
                    "timestamp": datetime.utcnow().isoformat(),
                    "session_id": session_id
                })
            
            elif message_type == "execute_intervention":
                # Execute intervention
                intervention_id = message.get("intervention_id")
                executor_id = message.get("executor_id", "dashboard_user")
                
                success = await self.dashboard_workflow.execute_intervention(intervention_id, executor_id)
                
                await self.websocket_manager.send_personal_message(session_id, {
                    "type": "intervention_executed",
                    "intervention_id": intervention_id,
                    "success": success,
                    "timestamp": datetime.utcnow().isoformat(),
                    "session_id": session_id
                })
            
            elif message_type == "request_realtime_metrics":
                # Send real-time metrics on demand
                metrics = await self.dashboard_workflow.get_metrics(session_id)
                await self.websocket_manager.send_personal_message(session_id, {
                    "type": "realtime_metrics",
                    "timestamp": datetime.utcnow().isoformat(),
                    "metrics": metrics.model_dump(),
                    "session_id": session_id
                })
            
            elif message_type == "dashboard_control":
                # Handle dashboard control commands
                control_type = message.get("control_type")
                control_data = message.get("control_data", {})
                
                success = await self._handle_dashboard_control(control_type, control_data, session_id)
                
                await self.websocket_manager.send_personal_message(session_id, {
                    "type": "control_response",
                    "control_type": control_type,
                    "success": success,
                    "timestamp": datetime.utcnow().isoformat(),
                    "session_id": session_id
                })
            
            else:
                logger.warning(f"Unknown WebSocket message type: {message_type}")
                
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {e}")
            await self.websocket_manager.send_personal_message(session_id, {
                "type": "error",
                "message": str(e),
                "timestamp": datetime.utcnow().isoformat()
            })
    
    async def _handle_dashboard_control(self, control_type: str, control_data: Dict, session_id: str) -> bool:
        """Handle dashboard control commands"""
        try:
            if control_type == "refresh_metrics":
                # Force refresh metrics
                await self.dashboard_workflow.dashboard_agent.refresh_metrics()
                return True
                
            elif control_type == "update_config":
                # Update dashboard configuration
                config_updates = control_data.get("config_updates", {})
                for key, value in config_updates.items():
                    if hasattr(self.config, key):
                        setattr(self.config, key, value)
                return True
                
            elif control_type == "clear_cache":
                # Clear dashboard cache
                if hasattr(self.dashboard_workflow.dashboard_agent, 'clear_cache'):
                    await self.dashboard_workflow.dashboard_agent.clear_cache()
                return True
                
            elif control_type == "export_data":
                # Trigger data export
                export_format = control_data.get("format", "json")
                # This would trigger an export - implementation depends on requirements
                return True
                
            else:
                logger.warning(f"Unknown dashboard control type: {control_type}")
                return False
                
        except Exception as e:
            logger.error(f"Error handling dashboard control: {e}")
            return False
    
    async def _cleanup_stale_connections_loop(self):
        """Background loop to clean up stale connections"""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self.websocket_manager.cleanup_stale_connections()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
    
    async def start(self):
        """Start the dashboard server"""
        try:
            # Connect WebSocket manager to workflow
            self.dashboard_workflow.set_websocket_manager(self.websocket_manager)
            
            # Start dashboard workflow
            success = await self.dashboard_workflow.start()
            if not success:
                raise Exception("Failed to start dashboard workflow")
            
            # Start cleanup task
            self.cleanup_task = asyncio.create_task(self._cleanup_stale_connections_loop())
            
            logger.info("Dashboard Server started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Dashboard Server: {e}")
            return False
    
    async def stop(self):
        """Stop the dashboard server"""
        try:
            # Stop cleanup task
            if self.cleanup_task:
                self.cleanup_task.cancel()
                try:
                    await self.cleanup_task
                except asyncio.CancelledError:
                    pass
            
            # Close all WebSocket connections
            for session_id in list(self.websocket_manager.active_connections.keys()):
                await self.websocket_manager.disconnect(session_id)
            
            # Stop dashboard workflow
            await self.dashboard_workflow.stop()
            
            logger.info("Dashboard Server stopped successfully")
            
        except Exception as e:
            logger.error(f"Error during Dashboard Server shutdown: {e}")
    
    def get_app(self) -> FastAPI:
        """Get the FastAPI app instance"""
        return self.app 