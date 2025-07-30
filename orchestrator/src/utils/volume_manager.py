from typing import Dict, List, Optional
import os
from pathlib import Path


class VolumeManager:
    """Manages volume mounting and access control for Docker containers."""

    @staticmethod
    def create_volume_config(
        source_paths: List[str],
        read_only: bool = True,
        workspace_root: Optional[str] = None
    ) -> Dict[str, Dict[str, str]]:
        """
        Create Docker volume configuration for the given paths.
        
        Args:
            source_paths: List of paths to mount
            read_only: Whether to mount volumes as read-only
            workspace_root: Root directory of the workspace
            
        Returns:
            Docker volume configuration dictionary
        """
        if not workspace_root:
            workspace_root = os.getcwd()

        volumes = {}
        for path in source_paths:
            abs_path = os.path.abspath(os.path.join(workspace_root, path))
            
            # Ensure the source path exists
            if not os.path.exists(abs_path):
                raise ValueError(f"Source path does not exist: {abs_path}")
            
            # Create container path that mirrors the workspace structure
            rel_path = os.path.relpath(abs_path, workspace_root)
            container_path = f"/app/{rel_path}"
            
            # Create volume configuration
            volumes[abs_path] = {
                'bind': container_path,
                'mode': 'ro' if read_only else 'rw'
            }
        
        return volumes

    @staticmethod
    def create_development_mounts(
        project_root: str,
        read_write_paths: Optional[List[str]] = None,
        read_only_paths: Optional[List[str]] = None
    ) -> Dict[str, Dict[str, str]]:
        """
        Create standard development environment mounts with appropriate permissions.
        
        Args:
            project_root: Root directory of the project
            read_write_paths: List of paths that need write access
            read_only_paths: List of paths that only need read access
            
        Returns:
            Docker volume configuration dictionary
        """
        volumes = {}
        
        # Handle read-write paths
        if read_write_paths:
            rw_volumes = VolumeManager.create_volume_config(
                read_write_paths,
                read_only=False,
                workspace_root=project_root
            )
            volumes.update(rw_volumes)
        
        # Handle read-only paths
        if read_only_paths:
            ro_volumes = VolumeManager.create_volume_config(
                read_only_paths,
                read_only=True,
                workspace_root=project_root
            )
            volumes.update(ro_volumes)
        
        return volumes

    @staticmethod
    def validate_paths(paths: List[str], workspace_root: str) -> List[str]:
        """
        Validate that paths are within the workspace and exist.
        
        Args:
            paths: List of paths to validate
            workspace_root: Root directory of the workspace
            
        Returns:
            List of validated absolute paths
        """
        workspace_root = Path(workspace_root).resolve()
        validated_paths = []
        
        for path in paths:
            abs_path = Path(os.path.join(workspace_root, path)).resolve()
            
            # Check if path exists
            if not abs_path.exists():
                raise ValueError(f"Path does not exist: {abs_path}")
            
            # Check if path is within workspace
            try:
                abs_path.relative_to(workspace_root)
            except ValueError:
                raise ValueError(f"Path must be within workspace: {abs_path}")
            
            validated_paths.append(str(abs_path))
        
        return validated_paths

    @staticmethod
    def create_secure_mounts(
        workspace_root: str,
        required_paths: List[str],
        allow_write: bool = False
    ) -> Dict[str, Dict[str, str]]:
        """
        Create secure volume mounts with strict path validation.
        
        Args:
            workspace_root: Root directory of the workspace
            required_paths: List of paths that need to be mounted
            allow_write: Whether to allow write access
            
        Returns:
            Docker volume configuration dictionary
        """
        # Validate all paths
        validated_paths = VolumeManager.validate_paths(required_paths, workspace_root)
        
        # Create volume configuration
        return VolumeManager.create_volume_config(
            validated_paths,
            read_only=not allow_write,
            workspace_root=workspace_root
        ) 