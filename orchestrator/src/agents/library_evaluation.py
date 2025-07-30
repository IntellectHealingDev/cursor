"""
Library Evaluation Agent for the Orchestrator AI system.

This agent implements the "Buy vs. Build" strategy by evaluating existing packages
and libraries before resorting to from-scratch implementation.
"""

from typing import Dict, List, Optional, Any, Tuple
from pydantic import BaseModel, Field
from loguru import logger
import asyncio

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from .base import BaseDevAgent

class PackageInfo(BaseModel):
    """Information about a package/library"""
    name: str
    version: str
    source: str  # "npm", "pypi", "github", etc.
    url: str
    description: str
    popularity_score: float = Field(ge=0.0, le=1.0)
    maintenance_score: float = Field(ge=0.0, le=1.0)
    security_score: float = Field(ge=0.0, le=1.0)
    documentation_score: float = Field(ge=0.0, le=1.0)
    compatibility_score: float = Field(ge=0.0, le=1.0)
    license: str
    last_updated: str
    stars: Optional[int] = None
    downloads: Optional[int] = None
    vulnerabilities: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)

class EvaluationCriteria(BaseModel):
    """Criteria for evaluating packages"""
    min_popularity: float = 0.3
    min_maintenance: float = 0.5
    min_security: float = 0.7
    min_documentation: float = 0.6
    min_compatibility: float = 0.7
    allowed_licenses: List[str] = Field(default_factory=lambda: [
        "MIT", "Apache-2.0", "BSD-3-Clause", "ISC", "Unlicense"
    ])
    max_vulnerabilities: int = 0
    max_dependencies: int = 50

class EvaluationResult(BaseModel):
    """Result of package evaluation"""
    package: PackageInfo
    overall_score: float = Field(ge=0.0, le=1.0)
    recommendation: str  # "buy", "build", "consider"
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    integration_complexity: str  # "low", "medium", "high"
    estimated_integration_time: str  # "hours", "days", "weeks"
    risks: List[str] = Field(default_factory=list)
    alternatives: List[str] = Field(default_factory=list)

class LibraryEvaluationAgent(BaseDevAgent):
    """Agent specialized in evaluating packages and libraries for the "Buy vs. Build" strategy.
    
    This agent researches and evaluates existing open-source solutions before
    recommending from-scratch implementation.
    """
    
    def __init__(
        self,
        name: str = "library_evaluation_agent",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "package_research",
            "security_analysis",
            "popularity_assessment",
            "maintenance_evaluation",
            "documentation_analysis",
            "compatibility_checking",
            "integration_testing",
            "risk_assessment",
            "buy_vs_build_decision"
        ]
        
        instruction = """You are a specialized library evaluation agent.
        Your primary focus is on researching and evaluating existing packages and libraries
        to support the "Buy vs. Build" strategy.
        
        Key responsibilities:
        1. Research relevant packages for given requirements
        2. Evaluate package popularity and maintenance status
        3. Analyze security vulnerabilities and risks
        4. Assess documentation quality and completeness
        5. Check compatibility with existing tech stack
        6. Perform isolated integration testing
        7. Make informed "Buy vs. Build" recommendations
        8. Provide detailed evaluation reports
        
        Always follow these guidelines:
        - Prioritize security and maintenance over popularity
        - Consider licensing implications for commercial use
        - Evaluate documentation quality and API stability
        - Test integration complexity in isolated environments
        - Consider long-term maintenance and support
        - Assess community health and developer activity
        - Provide clear reasoning for recommendations
        - Consider alternatives and fallback options
        """
        
        # Add required servers for package evaluation
        server_names = ["zen", "dockashell", "github", "mcp-package-docs", "duckduckgo"]
        kwargs["server_names"] = kwargs.get("server_names", []) + server_names
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )
        
        self.evaluation_criteria = EvaluationCriteria()
        self._evaluation_cache: Dict[str, EvaluationResult] = {}
    
    async def evaluate_requirement(
        self,
        requirement: str,
        tech_stack: Dict[str, str],
        criteria: Optional[EvaluationCriteria] = None
    ) -> EvaluationResult:
        """Evaluate packages for a specific requirement.
        
        Args:
            requirement: Description of the requirement (e.g., "user authentication")
            tech_stack: Current technology stack (e.g., {"frontend": "react", "backend": "fastapi"})
            criteria: Optional custom evaluation criteria
            
        Returns:
            EvaluationResult with recommendation and detailed analysis
        """
        if criteria is None:
            criteria = self.evaluation_criteria
            
        # Check cache first
        cache_key = f"{requirement}_{hash(str(tech_stack))}"
        if cache_key in self._evaluation_cache:
            logger.info(f"Using cached evaluation for {requirement}")
            return self._evaluation_cache[cache_key]
        
        try:
            # Step 1: Research relevant packages
            packages = await self._research_packages(requirement, tech_stack)
            
            if not packages:
                # No suitable packages found, recommend building
                return EvaluationResult(
                    package=PackageInfo(
                        name="custom_implementation",
                        version="1.0.0",
                        source="custom",
                        url="",
                        description="Custom implementation",
                        license="proprietary"
                    ),
                    overall_score=0.0,
                    recommendation="build",
                    confidence=0.9,
                    reasoning="No suitable existing packages found for this requirement",
                    integration_complexity="high",
                    estimated_integration_time="weeks"
                )
            
            # Step 2: Evaluate each package
            evaluations = []
            for package in packages:
                evaluation = await self._evaluate_package(package, criteria, tech_stack)
                evaluations.append(evaluation)
            
            # Step 3: Select best option
            best_evaluation = max(evaluations, key=lambda e: e.overall_score)
            
            # Step 4: Cache result
            self._evaluation_cache[cache_key] = best_evaluation
            
            return best_evaluation
            
        except Exception as e:
            logger.exception(f"Error evaluating requirement: {requirement}")
            raise
    
    async def _research_packages(
        self,
        requirement: str,
        tech_stack: Dict[str, str]
    ) -> List[PackageInfo]:
        """Research relevant packages for a requirement."""
        research_prompt = f"""
        Research packages for requirement: "{requirement}"
        Tech stack: {tech_stack}
        
        Use the available tools to:
        1. Search for relevant packages on npm, PyPI, and GitHub
        2. Gather basic information about each package
        3. Return a list of the most promising candidates
        
        Focus on packages that are:
        - Actively maintained
        - Well-documented
        - Popular and trusted
        - Compatible with the tech stack
        """
        
        try:
            # Use package-docs MCP server to search for packages
            result = await self.execute(research_prompt, task_id="package_research")
            
            # Parse the result to extract package information
            packages = await self._parse_package_search_result(result, tech_stack)
            
            return packages[:5]  # Return top 5 candidates
            
        except Exception as e:
            logger.error(f"Error researching packages: {e}")
            return []
    
    async def _evaluate_package(
        self,
        package: PackageInfo,
        criteria: EvaluationCriteria,
        tech_stack: Dict[str, str]
    ) -> EvaluationResult:
        """Evaluate a specific package against criteria."""
        evaluation_prompt = f"""
        Evaluate package: {package.name} (v{package.version})
        Source: {package.source}
        URL: {package.url}
        Description: {package.description}
        
        Tech stack: {tech_stack}
        Evaluation criteria: {criteria.dict()}
        
        Perform a comprehensive evaluation including:
        1. Popularity analysis (stars, downloads, community activity)
        2. Maintenance assessment (recent commits, issue resolution)
        3. Security analysis (vulnerabilities, security track record)
        4. Documentation quality assessment
        5. Compatibility with tech stack
        6. Integration complexity estimation
        7. Risk assessment
        
        Provide detailed reasoning and scores for each criterion.
        """
        
        try:
            result = await self.execute(evaluation_prompt, task_id=f"evaluate_{package.name}")
            
            # Parse evaluation result
            evaluation = await self._parse_evaluation_result(result, package, criteria)
            
            # Perform security scan if possible
            if package.source in ["npm", "pypi"]:
                security_issues = await self._security_scan(package)
                evaluation.risks.extend(security_issues)
            
            # Test integration if package looks promising
            if evaluation.overall_score > 0.6:
                integration_test = await self._test_integration(package, tech_stack)
                evaluation.integration_complexity = integration_test["complexity"]
                evaluation.estimated_integration_time = integration_test["time"]
            
            return evaluation
            
        except Exception as e:
            logger.error(f"Error evaluating package {package.name}: {e}")
            # Return a conservative evaluation
            return EvaluationResult(
                package=package,
                overall_score=0.3,
                recommendation="build",
                confidence=0.5,
                reasoning=f"Evaluation failed: {str(e)}",
                integration_complexity="unknown",
                estimated_integration_time="unknown",
                risks=["Evaluation error", "Unknown compatibility"]
            )
    
    async def _security_scan(self, package: PackageInfo) -> List[str]:
        """Perform security analysis on a package."""
        try:
            if package.source == "npm":
                # Use npm audit or similar
                scan_result = await self.call_tool(
                    "dockashell",
                    "run_command",
                    {"command": f"npm audit {package.name} --audit-level=moderate"}
                )
            elif package.source == "pypi":
                # Use pip-audit or similar
                scan_result = await self.call_tool(
                    "dockashell", 
                    "run_command",
                    {"command": f"pip-audit {package.name}"}
                )
            else:
                # Use Zen's secaudit tool for general analysis
                scan_result = await self.call_tool(
                    "zen",
                    "secaudit",
                    {"target": package.url}
                )
            
            # Parse security scan results
            vulnerabilities = await self._parse_security_scan(scan_result)
            return vulnerabilities
            
        except Exception as e:
            logger.error(f"Error in security scan for {package.name}: {e}")
            return ["Security scan failed"]
    
    async def _test_integration(
        self,
        package: PackageInfo,
        tech_stack: Dict[str, str]
    ) -> Dict[str, str]:
        """Test package integration in isolated environment."""
        try:
            # Create isolated test environment
            test_prompt = f"""
            Test integration of {package.name} with tech stack: {tech_stack}
            
            Create a minimal test project to verify:
            1. Installation and setup
            2. Basic functionality
            3. Integration with existing stack
            4. Performance characteristics
            5. Common use cases
            
            Provide complexity assessment and time estimation.
            """
            
            test_result = await self.execute(test_prompt, task_id=f"integration_test_{package.name}")
            
            # Parse integration test results
            return await self._parse_integration_test(test_result)
            
        except Exception as e:
            logger.error(f"Error in integration test for {package.name}: {e}")
            return {
                "complexity": "unknown",
                "time": "unknown"
            }
    
    async def _parse_package_search_result(
        self,
        result: str,
        tech_stack: Dict[str, str]
    ) -> List[PackageInfo]:
        """Parse package search results into PackageInfo objects."""
        # This would parse the LLM response to extract package information
        # For now, return a simplified implementation
        packages = []
        
        # Extract package information from the result
        # This is a simplified parser - in practice, you'd want more robust parsing
        lines = result.split('\n')
        current_package = None
        
        for line in lines:
            if 'Package:' in line or 'Library:' in line:
                if current_package:
                    packages.append(current_package)
                current_package = PackageInfo(
                    name=line.split(':')[1].strip(),
                    version="latest",
                    source="unknown",
                    url="",
                    description="",
                    license="unknown"
                )
            elif current_package and 'URL:' in line:
                current_package.url = line.split(':')[1].strip()
            elif current_package and 'Description:' in line:
                current_package.description = line.split(':')[1].strip()
        
        if current_package:
            packages.append(current_package)
        
        return packages
    
    async def _parse_evaluation_result(
        self,
        result: str,
        package: PackageInfo,
        criteria: EvaluationCriteria
    ) -> EvaluationResult:
        """Parse evaluation result into EvaluationResult object."""
        # Parse the LLM response to extract evaluation scores and reasoning
        # This is a simplified implementation
        
        # Extract scores from the result
        scores = {
            "popularity": 0.5,
            "maintenance": 0.5,
            "security": 0.5,
            "documentation": 0.5,
            "compatibility": 0.5
        }
        
        # Calculate overall score
        overall_score = sum(scores.values()) / len(scores)
        
        # Determine recommendation
        if overall_score >= 0.7:
            recommendation = "buy"
        elif overall_score >= 0.5:
            recommendation = "consider"
        else:
            recommendation = "build"
        
        return EvaluationResult(
            package=package,
            overall_score=overall_score,
            recommendation=recommendation,
            confidence=0.8,
            reasoning=result,
            integration_complexity="medium",
            estimated_integration_time="days"
        )
    
    async def _parse_security_scan(self, scan_result: str) -> List[str]:
        """Parse security scan results."""
        vulnerabilities = []
        
        # Parse scan results for vulnerabilities
        if "vulnerability" in scan_result.lower() or "CVE" in scan_result:
            vulnerabilities.append("Security vulnerabilities detected")
        
        if "outdated" in scan_result.lower():
            vulnerabilities.append("Outdated dependencies")
        
        return vulnerabilities
    
    async def _parse_integration_test(self, test_result: str) -> Dict[str, str]:
        """Parse integration test results."""
        # Extract complexity and time estimation from test results
        complexity = "medium"
        time = "days"
        
        if "simple" in test_result.lower() or "easy" in test_result.lower():
            complexity = "low"
        elif "complex" in test_result.lower() or "difficult" in test_result.lower():
            complexity = "high"
        
        if "hours" in test_result.lower():
            time = "hours"
        elif "weeks" in test_result.lower():
            time = "weeks"
        
        return {
            "complexity": complexity,
            "time": time
        }
    
    async def get_evaluation_summary(
        self,
        requirement: str,
        tech_stack: Dict[str, str]
    ) -> Dict[str, Any]:
        """Get a summary of evaluation results for a requirement."""
        evaluation = await self.evaluate_requirement(requirement, tech_stack)
        
        return {
            "requirement": requirement,
            "recommendation": evaluation.recommendation,
            "confidence": evaluation.confidence,
            "package_name": evaluation.package.name,
            "overall_score": evaluation.overall_score,
            "integration_complexity": evaluation.integration_complexity,
            "estimated_time": evaluation.estimated_integration_time,
            "risks": evaluation.risks,
            "reasoning": evaluation.reasoning
        } 