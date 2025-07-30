"""
Package Analysis System for the Orchestrator AI system.

This system provides comprehensive analysis capabilities for packages and libraries,
including dependency analysis, security scanning, and compatibility assessment.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from pydantic import BaseModel, Field
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..agents.library_evaluation import (
    LibraryEvaluationAgent, PackageInfo, EvaluationCriteria
)
from .communication_system import AgentWorkflow, SignalType, WorkflowSignal, WorkflowState


class DependencyNode(BaseModel):
    """Represents a dependency in the dependency tree"""
    name: str
    version: str
    source: str
    direct: bool = True
    vulnerabilities: List[str] = Field(default_factory=list)
    license: Optional[str] = None
    size: Optional[int] = None  # in bytes
    dependencies: List[str] = Field(default_factory=list)


class DependencyTree(BaseModel):
    """Complete dependency tree for a package"""
    root_package: PackageInfo
    nodes: Dict[str, DependencyNode] = Field(default_factory=dict)
    total_dependencies: int = 0
    direct_dependencies: int = 0
    vulnerabilities_count: int = 0
    licenses: Set[str] = Field(default_factory=set)
    total_size: int = 0


class SecurityVulnerability(BaseModel):
    """Security vulnerability information"""
    id: str
    severity: str  # "low", "medium", "high", "critical"
    description: str
    affected_versions: List[str]
    fixed_versions: List[str]
    cve_id: Optional[str] = None
    published_date: Optional[str] = None
    references: List[str] = Field(default_factory=list)


class CompatibilityReport(BaseModel):
    """Compatibility analysis report"""
    package: PackageInfo
    tech_stack: Dict[str, str]
    compatibility_score: float = Field(ge=0.0, le=1.0)
    issues: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    integration_notes: str = ""


@activity.defn
async def analyze_package_dependencies(
    agent: LibraryEvaluationAgent,
    package: Dict[str, Any]
) -> Dict[str, Any]:
    """Activity to analyze package dependencies"""
    try:
        package_info = PackageInfo(**package)
        
        # Use DockaShell to analyze dependencies
        if package_info.source == "npm":
            # Analyze npm package dependencies
            result = await agent.call_tool(
                "dockashell",
                "run_command",
                {"command": f"npm view {package_info.name} dependencies --json"}
            )
        elif package_info.source == "pypi":
            # Analyze Python package dependencies
            result = await agent.call_tool(
                "dockashell",
                "run_command",
                {"command": f"pip show {package_info.name}"}
            )
        else:
            # Generic analysis using available tools
            result = await agent.execute(
                f"Analyze dependencies for package {package_info.name} from {package_info.source}",
                task_id=f"dependency_analysis_{package_info.name}"
            )
        
        # Parse dependency information
        dependency_tree = await _parse_dependency_analysis(result, package_info)
        return dependency_tree.dict()
        
    except Exception as e:
        logger.error(f"Error analyzing dependencies for {package.get('name', 'unknown')}: {e}")
        raise


@activity.defn
async def scan_package_security(
    agent: LibraryEvaluationAgent,
    package: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """Activity to perform comprehensive security scanning"""
    try:
        package_info = PackageInfo(**package)
        vulnerabilities = []
        
        # Use multiple security scanning approaches
        if package_info.source == "npm":
            # npm audit
            audit_result = await agent.call_tool(
                "dockashell",
                "run_command",
                {"command": f"npm audit {package_info.name} --audit-level=moderate --json"}
            )
            vulnerabilities.extend(await _parse_npm_audit(audit_result))
            
        elif package_info.source == "pypi":
            # pip-audit
            audit_result = await agent.call_tool(
                "dockashell",
                "run_command",
                {"command": f"pip-audit {package_info.name} --format=json"}
            )
            vulnerabilities.extend(await _parse_pip_audit(audit_result))
        
        # Use Zen's secaudit tool for additional analysis
        zen_result = await agent.call_tool(
            "zen",
            "secaudit",
            {"target": package_info.url}
        )
        vulnerabilities.extend(await _parse_zen_secaudit(zen_result))
        
        return vulnerabilities
        
    except Exception as e:
        logger.error(f"Error in security scan for {package.get('name', 'unknown')}: {e}")
        raise


@activity.defn
async def assess_package_compatibility(
    agent: LibraryEvaluationAgent,
    package: Dict[str, Any],
    tech_stack: Dict[str, str]
) -> Dict[str, Any]:
    """Activity to assess package compatibility with tech stack"""
    try:
        package_info = PackageInfo(**package)
        
        compatibility_prompt = f"""
        Assess compatibility of package {package_info.name} (v{package_info.version}) 
        with the following tech stack:
        {tech_stack}
        
        Consider:
        1. Version compatibility
        2. API compatibility
        3. Performance implications
        4. Integration complexity
        5. Potential conflicts
        6. Migration requirements
        
        Provide a detailed compatibility assessment with scores and recommendations.
        """
        
        result = await agent.execute(
            compatibility_prompt,
            task_id=f"compatibility_assessment_{package_info.name}"
        )
        
        # Parse compatibility assessment
        compatibility_report = await _parse_compatibility_assessment(
            result, package_info, tech_stack
        )
        
        return compatibility_report.dict()
        
    except Exception as e:
        logger.error(f"Error assessing compatibility for {package.get('name', 'unknown')}: {e}")
        raise


@activity.defn
async def analyze_package_metrics(
    agent: LibraryEvaluationAgent,
    package: Dict[str, Any]
) -> Dict[str, Any]:
    """Activity to analyze package metrics and statistics"""
    try:
        package_info = PackageInfo(**package)
        
        metrics = {
            "package": package_info.dict(),
            "popularity": {},
            "maintenance": {},
            "community": {},
            "performance": {}
        }
        
        # Analyze popularity metrics
        if package_info.source == "npm":
            # npm package metrics
            npm_metrics = await agent.call_tool(
                "dockashell",
                "run_command",
                {"command": f"npm view {package_info.name} --json"}
            )
            metrics["popularity"] = await _parse_npm_metrics(npm_metrics)
            
        elif package_info.source == "pypi":
            # PyPI package metrics
            pypi_metrics = await agent.call_tool(
                "dockashell",
                "run_command",
                {"command": f"pip index versions {package_info.name} --json"}
            )
            metrics["popularity"] = await _parse_pypi_metrics(pypi_metrics)
        
        # Analyze GitHub metrics if available
        if "github.com" in package_info.url:
            github_metrics = await agent.call_tool(
                "github",
                "get_repository",
                {"owner": package_info.url.split("/")[-2], "repo": package_info.url.split("/")[-1]}
            )
            metrics["community"] = await _parse_github_metrics(github_metrics)
        
        # Analyze maintenance metrics
        maintenance_prompt = f"""
        Analyze maintenance metrics for package {package_info.name}:
        - Recent activity
        - Issue resolution time
        - Release frequency
        - Documentation quality
        - Community engagement
        """
        
        maintenance_result = await agent.execute(
            maintenance_prompt,
            task_id=f"maintenance_analysis_{package_info.name}"
        )
        
        metrics["maintenance"] = await _parse_maintenance_analysis(maintenance_result)
        
        return metrics
        
    except Exception as e:
        logger.error(f"Error analyzing metrics for {package.get('name', 'unknown')}: {e}")
        raise


@workflow.defn
class PackageAnalysisWorkflow(AgentWorkflow):
    """Workflow for comprehensive package analysis"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_config: Dict[str, Any],
        packages: List[Dict[str, Any]],
        tech_stack: Dict[str, str],
        analysis_types: List[str] = None
    ) -> Task:
        """Main package analysis workflow execution"""
        if analysis_types is None:
            analysis_types = ["dependencies", "security", "compatibility", "metrics"]
        
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        self._register_handlers()
        
        try:
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = datetime.utcnow()
            
            # Create library evaluation agent
            agent = await workflow.execute_activity(
                create_library_evaluation_agent,
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = agent.name
            
            # Perform analysis for each package
            analysis_results = []
            for package in packages:
                package_analysis = {
                    "package": package,
                    "dependencies": None,
                    "security": None,
                    "compatibility": None,
                    "metrics": None
                }
                
                # Dependency analysis
                if "dependencies" in analysis_types:
                    package_analysis["dependencies"] = await workflow.execute_activity(
                        analyze_package_dependencies,
                        agent,
                        package,
                        start_to_close_timeout=timedelta(minutes=10),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                
                # Security analysis
                if "security" in analysis_types:
                    package_analysis["security"] = await workflow.execute_activity(
                        scan_package_security,
                        agent,
                        package,
                        start_to_close_timeout=timedelta(minutes=15),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                
                # Compatibility analysis
                if "compatibility" in analysis_types:
                    package_analysis["compatibility"] = await workflow.execute_activity(
                        assess_package_compatibility,
                        agent,
                        package,
                        tech_stack,
                        start_to_close_timeout=timedelta(minutes=10),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                
                # Metrics analysis
                if "metrics" in analysis_types:
                    package_analysis["metrics"] = await workflow.execute_activity(
                        analyze_package_metrics,
                        agent,
                        package,
                        start_to_close_timeout=timedelta(minutes=10),
                        retry_policy=RetryPolicy(maximum_attempts=2)
                    )
                
                analysis_results.append(package_analysis)
            
            # Generate comprehensive report
            report = await self._generate_analysis_report(analysis_results, tech_stack)
            
            # Update task with results
            task.result = {
                "analysis_results": analysis_results,
                "report": report,
                "summary": await self._generate_analysis_summary(analysis_results)
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            return task
            
        except Exception as e:
            logger.exception(f"Error in package analysis workflow: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise
    
    async def _generate_analysis_report(
        self,
        analysis_results: List[Dict[str, Any]],
        tech_stack: Dict[str, str]
    ) -> str:
        """Generate a comprehensive analysis report"""
        report = f"""
# Package Analysis Report

## Tech Stack
{tech_stack}

## Analysis Summary
- **Total Packages Analyzed**: {len(analysis_results)}
- **Analysis Types**: {', '.join(analysis_results[0].keys() - {'package'})}

## Detailed Analysis
"""
        
        for result in analysis_results:
            package = result["package"]
            report += f"""
### {package['name']} v{package['version']}
- **Source**: {package['source']}
- **Description**: {package['description']}

"""
            
            # Dependencies
            if result["dependencies"]:
                deps = result["dependencies"]
                report += f"""
#### Dependencies
- **Total Dependencies**: {deps.get('total_dependencies', 0)}
- **Direct Dependencies**: {deps.get('direct_dependencies', 0)}
- **Vulnerabilities**: {deps.get('vulnerabilities_count', 0)}
- **Licenses**: {', '.join(deps.get('licenses', []))}

"""
            
            # Security
            if result["security"]:
                vulns = result["security"]
                report += f"""
#### Security Analysis
- **Vulnerabilities Found**: {len(vulns)}
"""
                for vuln in vulns[:5]:  # Show first 5 vulnerabilities
                    report += f"- **{vuln.get('severity', 'unknown').upper()}**: {vuln.get('description', 'No description')}\n"
                if len(vulns) > 5:
                    report += f"- ... and {len(vulns) - 5} more vulnerabilities\n"
                report += "\n"
            
            # Compatibility
            if result["compatibility"]:
                compat = result["compatibility"]
                report += f"""
#### Compatibility Assessment
- **Compatibility Score**: {compat.get('compatibility_score', 0):.2f}
- **Issues**: {len(compat.get('issues', []))}
- **Recommendations**: {len(compat.get('recommendations', []))}

"""
                if compat.get('issues'):
                    report += "**Issues:**\n"
                    for issue in compat['issues'][:3]:
                        report += f"- {issue}\n"
                    report += "\n"
            
            # Metrics
            if result["metrics"]:
                metrics = result["metrics"]
                report += f"""
#### Metrics
- **Popularity**: {metrics.get('popularity', {})}
- **Maintenance**: {metrics.get('maintenance', {})}
- **Community**: {metrics.get('community', {})}

"""
        
        return report
    
    async def _generate_analysis_summary(
        self,
        analysis_results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate a summary of analysis results"""
        summary = {
            "total_packages": len(analysis_results),
            "security_issues": 0,
            "compatibility_issues": 0,
            "high_risk_packages": 0,
            "recommendations": []
        }
        
        for result in analysis_results:
            # Count security issues
            if result["security"]:
                summary["security_issues"] += len(result["security"])
            
            # Count compatibility issues
            if result["compatibility"]:
                compat_score = result["compatibility"].get("compatibility_score", 1.0)
                if compat_score < 0.7:
                    summary["compatibility_issues"] += 1
            
            # Identify high-risk packages
            risk_score = 0
            if result["security"]:
                risk_score += len([v for v in result["security"] if v.get("severity") in ["high", "critical"]])
            if result["compatibility"]:
                if result["compatibility"].get("compatibility_score", 1.0) < 0.5:
                    risk_score += 2
            
            if risk_score >= 2:
                summary["high_risk_packages"] += 1
                summary["recommendations"].append(
                    f"Review {result['package']['name']} - high risk score ({risk_score})"
                )
        
        return summary


# Helper functions for parsing analysis results

async def _parse_dependency_analysis(result: str, package_info: PackageInfo) -> DependencyTree:
    """Parse dependency analysis results"""
    # Simplified parsing - in practice, you'd want more robust parsing
    tree = DependencyTree(root_package=package_info)
    
    # Parse the result to extract dependency information
    # This is a simplified implementation
    lines = result.split('\n')
    for line in lines:
        if 'dependency' in line.lower() or 'requires' in line.lower():
            # Extract dependency information
            tree.total_dependencies += 1
            tree.direct_dependencies += 1
    
    return tree


async def _parse_npm_audit(audit_result: str) -> List[Dict[str, Any]]:
    """Parse npm audit results"""
    vulnerabilities = []
    
    # Parse npm audit JSON output
    try:
        import json
        audit_data = json.loads(audit_result)
        
        for vuln in audit_data.get("vulnerabilities", {}).values():
            vulnerabilities.append({
                "id": vuln.get("id", "unknown"),
                "severity": vuln.get("severity", "medium"),
                "description": vuln.get("title", "No description"),
                "affected_versions": vuln.get("vulnerable_versions", []),
                "fixed_versions": vuln.get("fixed_versions", []),
                "cve_id": vuln.get("cve", None)
            })
    except:
        # Fallback parsing
        if "vulnerability" in audit_result.lower():
            vulnerabilities.append({
                "id": "unknown",
                "severity": "medium",
                "description": "Vulnerability detected",
                "affected_versions": [],
                "fixed_versions": []
            })
    
    return vulnerabilities


async def _parse_pip_audit(audit_result: str) -> List[Dict[str, Any]]:
    """Parse pip-audit results"""
    vulnerabilities = []
    
    # Parse pip-audit JSON output
    try:
        import json
        audit_data = json.loads(audit_result)
        
        for vuln in audit_data.get("vulnerabilities", []):
            vulnerabilities.append({
                "id": vuln.get("id", "unknown"),
                "severity": vuln.get("severity", "medium"),
                "description": vuln.get("description", "No description"),
                "affected_versions": vuln.get("affected_versions", []),
                "fixed_versions": vuln.get("fixed_versions", []),
                "cve_id": vuln.get("cve_id", None)
            })
    except:
        # Fallback parsing
        if "vulnerability" in audit_result.lower():
            vulnerabilities.append({
                "id": "unknown",
                "severity": "medium",
                "description": "Vulnerability detected",
                "affected_versions": [],
                "fixed_versions": []
            })
    
    return vulnerabilities


async def _parse_zen_secaudit(secaudit_result: str) -> List[Dict[str, Any]]:
    """Parse Zen secaudit results"""
    vulnerabilities = []
    
    # Parse Zen secaudit output
    if "vulnerability" in secaudit_result.lower() or "CVE" in secaudit_result:
        vulnerabilities.append({
            "id": "zen_scan",
            "severity": "medium",
            "description": "Security issue detected by Zen analysis",
            "affected_versions": [],
            "fixed_versions": []
        })
    
    return vulnerabilities


async def _parse_compatibility_assessment(
    result: str,
    package_info: PackageInfo,
    tech_stack: Dict[str, str]
) -> CompatibilityReport:
    """Parse compatibility assessment results"""
    # Extract compatibility score from result
    compatibility_score = 0.7  # Default score
    
    if "compatible" in result.lower() and "high" in result.lower():
        compatibility_score = 0.9
    elif "incompatible" in result.lower() or "conflict" in result.lower():
        compatibility_score = 0.3
    
    # Extract issues and recommendations
    issues = []
    recommendations = []
    
    lines = result.split('\n')
    for line in lines:
        if "issue" in line.lower() or "problem" in line.lower():
            issues.append(line.strip())
        elif "recommend" in line.lower() or "suggest" in line.lower():
            recommendations.append(line.strip())
    
    return CompatibilityReport(
        package=package_info,
        tech_stack=tech_stack,
        compatibility_score=compatibility_score,
        issues=issues[:5],  # Limit to 5 issues
        recommendations=recommendations[:5],  # Limit to 5 recommendations
        integration_notes=result[:500]  # First 500 characters as notes
    )


async def _parse_npm_metrics(metrics_result: str) -> Dict[str, Any]:
    """Parse npm package metrics"""
    metrics = {}
    
    try:
        import json
        npm_data = json.loads(metrics_result)
        
        metrics = {
            "downloads": npm_data.get("downloads", 0),
            "stars": npm_data.get("stars", 0),
            "version": npm_data.get("version", "unknown"),
            "license": npm_data.get("license", "unknown"),
            "maintainers": len(npm_data.get("maintainers", [])),
            "dependencies": len(npm_data.get("dependencies", {}))
        }
    except:
        metrics = {"error": "Failed to parse npm metrics"}
    
    return metrics


async def _parse_pypi_metrics(metrics_result: str) -> Dict[str, Any]:
    """Parse PyPI package metrics"""
    metrics = {}
    
    try:
        import json
        pypi_data = json.loads(metrics_result)
        
        metrics = {
            "downloads": pypi_data.get("downloads", 0),
            "version": pypi_data.get("version", "unknown"),
            "license": pypi_data.get("license", "unknown"),
            "author": pypi_data.get("author", "unknown")
        }
    except:
        metrics = {"error": "Failed to parse PyPI metrics"}
    
    return metrics


async def _parse_github_metrics(github_result: str) -> Dict[str, Any]:
    """Parse GitHub repository metrics"""
    metrics = {}
    
    try:
        import json
        github_data = json.loads(github_result)
        
        metrics = {
            "stars": github_data.get("stargazers_count", 0),
            "forks": github_data.get("forks_count", 0),
            "issues": github_data.get("open_issues_count", 0),
            "language": github_data.get("language", "unknown"),
            "last_updated": github_data.get("updated_at", "unknown")
        }
    except:
        metrics = {"error": "Failed to parse GitHub metrics"}
    
    return metrics


async def _parse_maintenance_analysis(maintenance_result: str) -> Dict[str, Any]:
    """Parse maintenance analysis results"""
    metrics = {
        "activity_level": "medium",
        "issue_resolution": "medium",
        "release_frequency": "medium",
        "documentation_quality": "medium"
    }
    
    # Analyze the maintenance result text
    if "active" in maintenance_result.lower() and "high" in maintenance_result.lower():
        metrics["activity_level"] = "high"
    elif "inactive" in maintenance_result.lower() or "abandoned" in maintenance_result.lower():
        metrics["activity_level"] = "low"
    
    if "good" in maintenance_result.lower() and "documentation" in maintenance_result.lower():
        metrics["documentation_quality"] = "high"
    elif "poor" in maintenance_result.lower() and "documentation" in maintenance_result.lower():
        metrics["documentation_quality"] = "low"
    
    return metrics 