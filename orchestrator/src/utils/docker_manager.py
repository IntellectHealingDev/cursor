import os
from typing import Dict, List, Optional
import docker
from docker.models.containers import Container
from loguru import logger


class DockerManager:
    """Manages Docker containers for development environments."""

    def __init__(self):
        self.client = docker.from_env()
        self.containers: Dict[str, Container] = {}

    def build_base_images(self) -> None:
        """Build all base Docker images."""
        base_images = ['frontend', 'backend', 'full-stack']
        docker_dir = os.path.join(os.path.dirname(__file__), '..', 'docker')
        
        for image in base_images:
            image_path = os.path.join(docker_dir, f'web-app-base-{image}')
            try:
                logger.info(f"Building base image: web-app-base-{image}")
                self.client.images.build(
                    path=image_path,
                    tag=f'orchestrator-ai/web-app-base-{image}:latest',
                    rm=True
                )
                logger.info(f"Successfully built base image: web-app-base-{image}")
            except Exception as e:
                logger.error(f"Error building image web-app-base-{image}: {str(e)}")
                raise

    def create_container(
        self,
        container_id: str,
        image_type: str,
        volumes: Optional[Dict[str, Dict[str, str]]] = None,
        environment: Optional[Dict[str, str]] = None
    ) -> Container:
        """Create a new container for development."""
        if container_id in self.containers:
            raise ValueError(f"Container with ID {container_id} already exists")

        image_name = f'orchestrator-ai/web-app-base-{image_type}:latest'
        
        try:
            container = self.client.containers.run(
                image_name,
                name=f'orchestrator-ai-{container_id}',
                detach=True,
                volumes=volumes or {},
                environment=environment or {},
                working_dir='/app',
                command='tail -f /dev/null'  # Keep container running
            )
            
            self.containers[container_id] = container
            logger.info(f"Created container: {container_id}")
            return container
            
        except Exception as e:
            logger.error(f"Error creating container {container_id}: {str(e)}")
            raise

    def remove_container(self, container_id: str) -> None:
        """Remove a container by ID."""
        if container_id not in self.containers:
            logger.warning(f"Container {container_id} not found")
            return

        try:
            container = self.containers[container_id]
            container.stop()
            container.remove()
            del self.containers[container_id]
            logger.info(f"Removed container: {container_id}")
        except Exception as e:
            logger.error(f"Error removing container {container_id}: {str(e)}")
            raise

    def execute_command(self, container_id: str, command: str) -> str:
        """Execute a command in a container."""
        if container_id not in self.containers:
            raise ValueError(f"Container {container_id} not found")

        try:
            container = self.containers[container_id]
            result = container.exec_run(command)
            return result.output.decode('utf-8')
        except Exception as e:
            logger.error(f"Error executing command in container {container_id}: {str(e)}")
            raise

    def get_container_logs(self, container_id: str) -> str:
        """Get logs from a container."""
        if container_id not in self.containers:
            raise ValueError(f"Container {container_id} not found")

        try:
            container = self.containers[container_id]
            return container.logs().decode('utf-8')
        except Exception as e:
            logger.error(f"Error getting logs from container {container_id}: {str(e)}")
            raise

    def list_containers(self) -> List[Dict[str, str]]:
        """List all managed containers."""
        return [
            {
                'id': container_id,
                'status': container.status,
                'name': container.name
            }
            for container_id, container in self.containers.items()
        ]

    def cleanup(self) -> None:
        """Remove all managed containers."""
        for container_id in list(self.containers.keys()):
            self.remove_container(container_id) 