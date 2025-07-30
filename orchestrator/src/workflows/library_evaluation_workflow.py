"""
Library Evaluation Workflow for the Orchestrator AI system.

This workflow manages the library evaluation process, including package research,
security scanning, and "Buy vs. Build" decision making.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..agents.library_evaluation import (
    LibraryEvaluationAgent, EvaluationCriteria, EvaluationResult,
    PackageInfo
)
from .communication_system import AgentWorkflow, SignalType, WorkflowSignal, WorkflowState


@activity.defn
async def create_library_evaluation_agent(agent_config: Dict[str, Any]) -> LibraryEvaluationAgent:
    """Activity to create a library evaluation agent instance"""
    try:
        agent = LibraryEvaluationAgent(**agent_config)
        return agent
    except Exception as e:
        logger.error(f"Error creating library evaluation agent: {e}")
        raise


@activity.defn
async def evaluate_requirement_activity(
    agent: LibraryEvaluationAgent,
    requirement: str,
    tech_stack: Dict[str, str],
    criteria: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Activity to evaluate a requirement using the library evaluation agent"""
    try:
        eval_criteria = None
        if criteria:
            eval_criteria = EvaluationCriteria(**criteria)
        
        result = await agent.evaluate_requirement(requirement, tech_stack, eval_criteria)
        return result.dict()
    except Exception as e:
        logger.error(f"Error evaluating requirement: {e}")
        raise


@activity.defn
async def batch_evaluate_requirements_activity(
    agent: LibraryEvaluationAgent,
    requirements: List[str],
    tech_stack: Dict[str, str],
    criteria: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """Activity to evaluate multiple requirements in batch"""
    try:
        eval_criteria = None
        if criteria:
            eval_criteria = EvaluationCriteria(**criteria)
        
        results = []
        for requirement in requirements:
            result = await agent.evaluate_requirement(requirement, tech_stack, eval_criteria)
            results.append(result.dict())
        
        return results
    except Exception as e:
        logger.error(f"Error in batch evaluation: {e}")
        raise


@activity.defn
async def security_scan_activity(
    agent: LibraryEvaluationAgent,
    package: Dict[str, Any]
) -> List[str]:
    """Activity to perform security scanning on a package"""
    try:
        package_info = PackageInfo(**package)
        vulnerabilities = await agent._security_scan(package_info)
        return vulnerabilities
    except Exception as e:
        logger.error(f"Error in security scan: {e}")
        raise


@activity.defn
async def integration_test_activity(
    agent: LibraryEvaluationAgent,
    package: Dict[str, Any],
    tech_stack: Dict[str, str]
) -> Dict[str, str]:
    """Activity to test package integration"""
    try:
        package_info = PackageInfo(**package)
        test_result = await agent._test_integration(package_info, tech_stack)
        return test_result
    except Exception as e:
        logger.error(f"Error in integration test: {e}")
        raise


@workflow.defn
class LibraryEvaluationWorkflow(AgentWorkflow):
    """Workflow for library evaluation and "Buy vs. Build" decision making"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_config: Dict[str, Any],
        requirements: List[str],
        tech_stack: Dict[str, str],
        evaluation_criteria: Optional[Dict[str, Any]] = None
    ) -> Task:
        """Main library evaluation workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Update task status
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
            logger.info(f"Created library evaluation agent: {agent.name}")
            
            # Evaluate requirements
            evaluation_results = await workflow.execute_activity(
                batch_evaluate_requirements_activity,
                agent,
                requirements,
                tech_stack,
                evaluation_criteria,
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=RetryPolicy(maximum_attempts=3)
            )
            
            # Process evaluation results
            recommendations = await self._process_evaluation_results(
                evaluation_results, requirements, tech_stack
            )
            
            # Generate final report
            report = await self._generate_evaluation_report(
                requirements, evaluation_results, recommendations
            )
            
            # Update task with results
            task.result = {
                "evaluation_results": evaluation_results,
                "recommendations": recommendations,
                "report": report
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            logger.info(f"Library evaluation completed for {len(requirements)} requirements")
            return task
            
        except Exception as e:
            logger.exception(f"Error in library evaluation workflow: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise
    
    async def _process_evaluation_results(
        self,
        evaluation_results: List[Dict[str, Any]],
        requirements: List[str],
        tech_stack: Dict[str, str]
    ) -> Dict[str, Any]:
        """Process evaluation results and generate recommendations"""
        recommendations = {
            "buy": [],
            "build": [],
            "consider": [],
            "summary": {
                "total_requirements": len(requirements),
                "buy_count": 0,
                "build_count": 0,
                "consider_count": 0,
                "estimated_savings": 0,
                "risk_assessment": "low"
            }
        }
        
        total_savings = 0
        
        for i, result in enumerate(evaluation_results):
            requirement = requirements[i]
            recommendation = result.get("recommendation", "build")
            
            # Categorize recommendation
            if recommendation == "buy":
                recommendations["buy"].append({
                    "requirement": requirement,
                    "package": result["package"],
                    "reasoning": result["reasoning"],
                    "integration_complexity": result["integration_complexity"],
                    "estimated_time": result["estimated_integration_time"]
                })
                recommendations["summary"]["buy_count"] += 1
                
                # Estimate savings (simplified calculation)
                if result["estimated_integration_time"] == "hours":
                    total_savings += 8  # 1 day
                elif result["estimated_integration_time"] == "days":
                    total_savings += 40  # 1 week
                else:
                    total_savings += 160  # 1 month
                    
            elif recommendation == "consider":
                recommendations["consider"].append({
                    "requirement": requirement,
                    "package": result["package"],
                    "reasoning": result["reasoning"],
                    "risks": result.get("risks", [])
                })
                recommendations["summary"]["consider_count"] += 1
                
            else:  # build
                recommendations["build"].append({
                    "requirement": requirement,
                    "reasoning": result["reasoning"],
                    "complexity": "high"
                })
                recommendations["summary"]["build_count"] += 1
        
        # Update summary
        recommendations["summary"]["estimated_savings"] = total_savings
        
        # Assess overall risk
        if len(recommendations["consider"]) > len(recommendations["buy"]):
            recommendations["summary"]["risk_assessment"] = "medium"
        if len(recommendations["build"]) > len(recommendations["buy"]):
            recommendations["summary"]["risk_assessment"] = "high"
        
        return recommendations
    
    async def _generate_evaluation_report(
        self,
        requirements: List[str],
        evaluation_results: List[Dict[str, Any]],
        recommendations: Dict[str, Any]
    ) -> str:
        """Generate a comprehensive evaluation report"""
        report = f"""
# Library Evaluation Report

## Executive Summary
- **Total Requirements Evaluated**: {len(requirements)}
- **Buy Recommendations**: {recommendations['summary']['buy_count']}
- **Build Recommendations**: {recommendations['summary']['build_count']}
- **Consider Recommendations**: {recommendations['summary']['consider_count']}
- **Estimated Time Savings**: {recommendations['summary']['estimated_savings']} hours
- **Risk Assessment**: {recommendations['summary']['risk_assessment'].upper()}

## Detailed Recommendations

### Buy (Recommended)
"""
        
        for item in recommendations["buy"]:
            report += f"""
**{item['requirement']}**
- Package: {item['package']['name']} v{item['package']['version']}
- Source: {item['package']['source']}
- Integration Complexity: {item['integration_complexity']}
- Estimated Time: {item['estimated_time']}
- Reasoning: {item['reasoning']}

"""
        
        if recommendations["consider"]:
            report += "### Consider (Review Required)\n"
            for item in recommendations["consider"]:
                report += f"""
**{item['requirement']}**
- Package: {item['package']['name']} v{item['package']['version']}
- Risks: {', '.join(item['risks'])}
- Reasoning: {item['reasoning']}

"""
        
        if recommendations["build"]:
            report += "### Build (Custom Implementation)\n"
            for item in recommendations["build"]:
                report += f"""
**{item['requirement']}**
- Complexity: {item['complexity']}
- Reasoning: {item['reasoning']}

"""
        
        report += """
## Next Steps
1. Review "Consider" recommendations with stakeholders
2. Proceed with "Buy" recommendations
3. Plan custom implementation for "Build" requirements
4. Schedule integration work based on complexity assessments
"""
        
        return report


@workflow.defn
class SecurityScanWorkflow(AgentWorkflow):
    """Workflow for performing security scans on packages"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_config: Dict[str, Any],
        packages: List[Dict[str, Any]]
    ) -> Task:
        """Security scan workflow execution"""
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        self._register_handlers()
        
        try:
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = datetime.utcnow()
            
            # Create agent
            agent = await workflow.execute_activity(
                create_library_evaluation_agent,
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Perform security scans
            scan_results = []
            for package in packages:
                vulnerabilities = await workflow.execute_activity(
                    security_scan_activity,
                    agent,
                    package,
                    start_to_close_timeout=timedelta(minutes=10),
                    retry_policy=RetryPolicy(maximum_attempts=2)
                )
                scan_results.append({
                    "package": package,
                    "vulnerabilities": vulnerabilities
                })
            
            # Generate security report
            security_report = await self._generate_security_report(scan_results)
            
            task.result = {
                "scan_results": scan_results,
                "security_report": security_report
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            return task
            
        except Exception as e:
            logger.exception(f"Error in security scan workflow: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise
    
    async def _generate_security_report(self, scan_results: List[Dict[str, Any]]) -> str:
        """Generate a security scan report"""
        report = "# Security Scan Report\n\n"
        
        total_packages = len(scan_results)
        packages_with_vulnerabilities = sum(
            1 for result in scan_results if result["vulnerabilities"]
        )
        
        report += f"""
## Summary
- **Total Packages Scanned**: {total_packages}
- **Packages with Vulnerabilities**: {packages_with_vulnerabilities}
- **Risk Level**: {'HIGH' if packages_with_vulnerabilities > total_packages // 2 else 'MEDIUM' if packages_with_vulnerabilities > 0 else 'LOW'}

## Detailed Results
"""
        
        for result in scan_results:
            package = result["package"]
            vulnerabilities = result["vulnerabilities"]
            
            report += f"""
### {package['name']} v{package['version']}
- **Source**: {package['source']}
- **Vulnerabilities**: {len(vulnerabilities)}
"""
            
            if vulnerabilities:
                for vuln in vulnerabilities:
                    report += f"  - {vuln}\n"
            else:
                report += "  - No vulnerabilities detected\n"
        
        return report


@workflow.defn
class IntegrationTestWorkflow(AgentWorkflow):
    """Workflow for testing package integration"""
    
    @workflow.run
    async def run(
        self,
        task: Task,
        agent_config: Dict[str, Any],
        packages: List[Dict[str, Any]],
        tech_stack: Dict[str, str]
    ) -> Task:
        """Integration test workflow execution"""
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        self._register_handlers()
        
        try:
            task.status = TaskStatus.IN_PROGRESS
            task.started_at = datetime.utcnow()
            
            # Create agent
            agent = await workflow.execute_activity(
                create_library_evaluation_agent,
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            # Perform integration tests
            test_results = []
            for package in packages:
                test_result = await workflow.execute_activity(
                    integration_test_activity,
                    agent,
                    package,
                    tech_stack,
                    start_to_close_timeout=timedelta(minutes=15),
                    retry_policy=RetryPolicy(maximum_attempts=2)
                )
                test_results.append({
                    "package": package,
                    "test_result": test_result
                })
            
            # Generate integration report
            integration_report = await self._generate_integration_report(test_results)
            
            task.result = {
                "test_results": test_results,
                "integration_report": integration_report
            }
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            
            return task
            
        except Exception as e:
            logger.exception(f"Error in integration test workflow: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            raise
    
    async def _generate_integration_report(self, test_results: List[Dict[str, Any]]) -> str:
        """Generate an integration test report"""
        report = "# Integration Test Report\n\n"
        
        total_packages = len(test_results)
        low_complexity = sum(
            1 for result in test_results 
            if result["test_result"]["complexity"] == "low"
        )
        high_complexity = sum(
            1 for result in test_results 
            if result["test_result"]["complexity"] == "high"
        )
        
        report += f"""
## Summary
- **Total Packages Tested**: {total_packages}
- **Low Complexity**: {low_complexity}
- **High Complexity**: {high_complexity}
- **Overall Assessment**: {'FAVORABLE' if low_complexity > high_complexity else 'CHALLENGING' if high_complexity > low_complexity else 'MIXED'}

## Detailed Results
"""
        
        for result in test_results:
            package = result["package"]
            test_result = result["test_result"]
            
            report += f"""
### {package['name']} v{package['version']}
- **Integration Complexity**: {test_result['complexity'].upper()}
- **Estimated Time**: {test_result['time']}
- **Source**: {package['source']}
"""
        
        return report


class LibraryEvaluationWorkflowFactory:
    """Factory for creating library evaluation workflows"""
    
    @staticmethod
    def create_workflow(workflow_type: str):
        """Create a workflow based on type"""
        if workflow_type == "evaluation":
            return LibraryEvaluationWorkflow
        elif workflow_type == "security_scan":
            return SecurityScanWorkflow
        elif workflow_type == "integration_test":
            return IntegrationTestWorkflow
        else:
            raise ValueError(f"Unknown workflow type: {workflow_type}") 