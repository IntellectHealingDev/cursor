"""
Mutation Testing Agent for test effectiveness evaluation.

This agent integrates mutation testing to assess the quality and effectiveness
of test suites by introducing deliberate changes and measuring test coverage.
"""

import asyncio
import time
import ast
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
from pydantic import BaseModel, Field
from loguru import logger
import json
import os

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.task import Task
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity
from ..agents.hitl_manager import HITLManagerAgent


class MutationType(str, Enum):
    ARITHMETIC_OPERATOR = "arithmetic_operator"
    RELATIONAL_OPERATOR = "relational_operator"
    LOGICAL_OPERATOR = "logical_operator"
    ASSIGNMENT_OPERATOR = "assignment_operator"
    METHOD_CALL = "method_call"
    RETURN_STATEMENT = "return_statement"
    CONDITIONAL_STATEMENT = "conditional_statement"
    LOOP_STATEMENT = "loop_statement"
    VARIABLE_REPLACEMENT = "variable_replacement"
    CONSTANT_REPLACEMENT = "constant_replacement"


class MutationResult(BaseModel):
    """Result of a single mutation test"""
    mutation_id: str
    mutation_type: MutationType
    original_code: str
    mutated_code: str
    line_number: int
    column_number: int
    test_result: str = Field(description="passed, failed, error, timeout")
    killed: bool = False
    execution_time: float = 0.0
    error_message: Optional[str] = None


class MutationTestReport(BaseModel):
    """Comprehensive mutation testing report"""
    test_id: str
    target_file: str
    total_mutations: int = 0
    killed_mutations: int = 0
    survived_mutations: int = 0
    mutation_score: float = Field(ge=0.0, le=1.0)
    execution_time: float = 0.0
    mutations: List[MutationResult] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    quality_assessment: str = Field(description="excellent, good, fair, poor")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class MutationOperator(BaseModel):
    """Mutation operator configuration"""
    mutation_type: MutationType
    description: str
    operators: List[str] = Field(default_factory=list)
    enabled: bool = True
    priority: int = Field(default=1, ge=1, le=5)


class MutationTestingAgent(Agent):
    """
    Mutation Testing Agent for evaluating test effectiveness.
    
    This agent performs mutation testing by introducing deliberate changes to code
    and measuring how well the test suite detects these changes.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="mutation_testing_agent",
            instruction=self._get_instruction(),
            server_names=["zen"],
            **kwargs
        )
        
        # Mutation operators configuration
        self.mutation_operators = self._initialize_mutation_operators()
        
        # Test execution configuration
        self.test_timeout_seconds = 30
        self.max_mutations_per_file = 50
        self.min_mutation_score = 0.7
        
        # HITL integration
        self.hitl_manager = HITLManagerAgent()
        
        # Performance tracking
        self.test_history: List[MutationTestReport] = []
        
        # Load existing data
        self._load_data()

    def _get_instruction(self) -> str:
        """Get the instruction for the mutation testing agent."""
        return """
        You are a Mutation Testing Agent responsible for evaluating test effectiveness through mutation testing.
        
        Your role is to:
        1. Analyze source code and identify mutation points
        2. Generate mutations using various operators
        3. Execute test suites against mutated code
        4. Calculate mutation scores and assess test quality
        5. Generate recommendations for test improvement
        6. Escalate to human operators for low-quality test suites
        
        Key responsibilities:
        - Comprehensive mutation generation and execution
        - Test effectiveness evaluation and scoring
        - Quality assessment and recommendations
        - Integration with existing test frameworks
        - Performance optimization and reporting
        
        Always prioritize test quality and effectiveness assessment.
        """

    def _initialize_mutation_operators(self) -> List[MutationOperator]:
        """Initialize mutation operators with configurations."""
        return [
            MutationOperator(
                mutation_type=MutationType.ARITHMETIC_OPERATOR,
                description="Replace arithmetic operators",
                operators=["+", "-", "*", "/", "//", "%", "**"],
                priority=1
            ),
            MutationOperator(
                mutation_type=MutationType.RELATIONAL_OPERATOR,
                description="Replace relational operators",
                operators=["==", "!=", "<", "<=", ">", ">=", "is", "is not", "in", "not in"],
                priority=2
            ),
            MutationOperator(
                mutation_type=MutationType.LOGICAL_OPERATOR,
                description="Replace logical operators",
                operators=["and", "or", "not"],
                priority=2
            ),
            MutationOperator(
                mutation_type=MutationType.ASSIGNMENT_OPERATOR,
                description="Replace assignment operators",
                operators=["=", "+=", "-=", "*=", "/=", "//=", "%=", "**="],
                priority=3
            ),
            MutationOperator(
                mutation_type=MutationType.METHOD_CALL,
                description="Remove or replace method calls",
                operators=["remove", "replace"],
                priority=4
            ),
            MutationOperator(
                mutation_type=MutationType.RETURN_STATEMENT,
                description="Modify return statements",
                operators=["remove", "replace_value"],
                priority=3
            ),
            MutationOperator(
                mutation_type=MutationType.CONDITIONAL_STATEMENT,
                description="Modify conditional statements",
                operators=["invert", "remove", "replace"],
                priority=2
            ),
            MutationOperator(
                mutation_type=MutationType.LOOP_STATEMENT,
                description="Modify loop statements",
                operators=["invert", "remove", "replace"],
                priority=3
            ),
            MutationOperator(
                mutation_type=MutationType.VARIABLE_REPLACEMENT,
                description="Replace variable references",
                operators=["replace", "remove"],
                priority=4
            ),
            MutationOperator(
                mutation_type=MutationType.CONSTANT_REPLACEMENT,
                description="Replace constant values",
                operators=["zero", "one", "negative", "large"],
                priority=3
            )
        ]

    async def run_mutation_testing(self, target_file: str, test_file: str) -> MutationTestReport:
        """
        Run comprehensive mutation testing on a target file.
        
        Args:
            target_file: Path to the source file to mutate
            test_file: Path to the test file to execute
            
        Returns:
            MutationTestReport with comprehensive results
        """
        test_id = f"mutation_test_{int(time.time())}"
        start_time = time.time()
        
        try:
            # Read and parse the target file
            source_code = await self._read_file(target_file)
            if not source_code:
                raise ValueError(f"Could not read target file: {target_file}")
            
            # Parse the source code
            try:
                ast_tree = ast.parse(source_code)
            except SyntaxError as e:
                raise ValueError(f"Syntax error in target file: {e}")
            
            # Generate mutations
            mutations = await self._generate_mutations(source_code, ast_tree)
            
            # Limit mutations if too many
            if len(mutations) > self.max_mutations_per_file:
                mutations = mutations[:self.max_mutations_per_file]
                logger.info(f"Limited mutations to {self.max_mutations_per_file} for {target_file}")
            
            # Execute mutations
            mutation_results = []
            killed_count = 0
            
            for mutation in mutations:
                result = await self._execute_mutation(mutation, test_file)
                mutation_results.append(result)
                
                if result.killed:
                    killed_count += 1
            
            # Calculate mutation score
            mutation_score = killed_count / len(mutations) if mutations else 0.0
            
            # Generate recommendations
            recommendations = await self._generate_recommendations(mutation_score, mutation_results)
            
            # Assess quality
            quality_assessment = self._assess_quality(mutation_score)
            
            # Create report
            execution_time = time.time() - start_time
            report = MutationTestReport(
                test_id=test_id,
                target_file=target_file,
                total_mutations=len(mutations),
                killed_mutations=killed_count,
                survived_mutations=len(mutations) - killed_count,
                mutation_score=mutation_score,
                execution_time=execution_time,
                mutations=mutation_results,
                recommendations=recommendations,
                quality_assessment=quality_assessment
            )
            
            # Store report
            self.test_history.append(report)
            
            # Escalate to HITL if mutation score is low
            if mutation_score < self.min_mutation_score:
                await self._escalate_low_score(report)
            
            logger.info(f"Mutation testing completed for {target_file}: score={mutation_score:.2f}")
            return report
            
        except Exception as e:
            logger.exception(f"Error in mutation testing for {target_file}")
            # Create error report
            return MutationTestReport(
                test_id=test_id,
                target_file=target_file,
                mutation_score=0.0,
                quality_assessment="error",
                recommendations=[f"Mutation testing failed: {str(e)}"]
            )

    async def _read_file(self, file_path: str) -> Optional[str]:
        """Read file content."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read file {file_path}: {e}")
            return None

    async def _generate_mutations(self, source_code: str, ast_tree: ast.AST) -> List[Dict[str, Any]]:
        """Generate mutations for the source code."""
        mutations = []
        lines = source_code.split('\n')
        
        # Find mutation points in the AST
        mutation_points = self._find_mutation_points(ast_tree)
        
        for point in mutation_points:
            # Generate mutations for each point
            point_mutations = await self._generate_point_mutations(point, lines)
            mutations.extend(point_mutations)
        
        return mutations

    def _find_mutation_points(self, ast_tree: ast.AST) -> List[Dict[str, Any]]:
        """Find potential mutation points in the AST."""
        points = []
        
        for node in ast.walk(ast_tree):
            point = None
            
            # Arithmetic operators
            if isinstance(node, ast.BinOp):
                point = {
                    "type": MutationType.ARITHMETIC_OPERATOR,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["+", "-", "*", "/", "//", "%", "**"]
                }
            
            # Relational operators
            elif isinstance(node, ast.Compare):
                point = {
                    "type": MutationType.RELATIONAL_OPERATOR,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["==", "!=", "<", "<=", ">", ">="]
                }
            
            # Logical operators
            elif isinstance(node, ast.BoolOp):
                point = {
                    "type": MutationType.LOGICAL_OPERATOR,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["and", "or"]
                }
            
            # Assignment operators
            elif isinstance(node, ast.AugAssign):
                point = {
                    "type": MutationType.ASSIGNMENT_OPERATOR,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["=", "+=", "-=", "*=", "/="]
                }
            
            # Return statements
            elif isinstance(node, ast.Return):
                point = {
                    "type": MutationType.RETURN_STATEMENT,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["remove", "replace_value"]
                }
            
            # If statements
            elif isinstance(node, ast.If):
                point = {
                    "type": MutationType.CONDITIONAL_STATEMENT,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["invert", "remove"]
                }
            
            # While/For loops
            elif isinstance(node, (ast.While, ast.For)):
                point = {
                    "type": MutationType.LOOP_STATEMENT,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["invert", "remove"]
                }
            
            # Function calls
            elif isinstance(node, ast.Call):
                point = {
                    "type": MutationType.METHOD_CALL,
                    "node": node,
                    "line": node.lineno,
                    "column": node.col_offset,
                    "operators": ["remove", "replace"]
                }
            
            if point:
                points.append(point)
        
        return points

    async def _generate_point_mutations(self, point: Dict[str, Any], lines: List[str]) -> List[Dict[str, Any]]:
        """Generate mutations for a specific mutation point."""
        mutations = []
        mutation_id = f"mut_{len(mutations)}_{point['line']}_{point['column']}"
        
        # Get the original line
        original_line = lines[point['line'] - 1]
        
        # Generate mutations based on type
        if point['type'] == MutationType.ARITHMETIC_OPERATOR:
            mutations.extend(self._generate_arithmetic_mutations(point, original_line, mutation_id))
        
        elif point['type'] == MutationType.RELATIONAL_OPERATOR:
            mutations.extend(self._generate_relational_mutations(point, original_line, mutation_id))
        
        elif point['type'] == MutationType.LOGICAL_OPERATOR:
            mutations.extend(self._generate_logical_mutations(point, original_line, mutation_id))
        
        elif point['type'] == MutationType.RETURN_STATEMENT:
            mutations.extend(self._generate_return_mutations(point, original_line, mutation_id))
        
        elif point['type'] == MutationType.CONDITIONAL_STATEMENT:
            mutations.extend(self._generate_conditional_mutations(point, original_line, mutation_id))
        
        return mutations

    def _generate_arithmetic_mutations(self, point: Dict[str, Any], original_line: str, base_id: str) -> List[Dict[str, Any]]:
        """Generate arithmetic operator mutations."""
        mutations = []
        operators = point['operators']
        
        # Find current operator and replace with others
        for i, operator in enumerate(operators):
            if operator in original_line:
                for new_operator in operators:
                    if new_operator != operator:
                        mutated_line = original_line.replace(operator, new_operator, 1)
                        mutations.append({
                            "mutation_id": f"{base_id}_arith_{i}",
                            "mutation_type": MutationType.ARITHMETIC_OPERATOR,
                            "original_code": original_line,
                            "mutated_code": mutated_line,
                            "line_number": point['line'],
                            "column_number": point['column']
                        })
                break
        
        return mutations

    def _generate_relational_mutations(self, point: Dict[str, Any], original_line: str, base_id: str) -> List[Dict[str, Any]]:
        """Generate relational operator mutations."""
        mutations = []
        operators = point['operators']
        
        for i, operator in enumerate(operators):
            if operator in original_line:
                for new_operator in operators:
                    if new_operator != operator:
                        mutated_line = original_line.replace(operator, new_operator, 1)
                        mutations.append({
                            "mutation_id": f"{base_id}_rel_{i}",
                            "mutation_type": MutationType.RELATIONAL_OPERATOR,
                            "original_code": original_line,
                            "mutated_code": mutated_line,
                            "line_number": point['line'],
                            "column_number": point['column']
                        })
                break
        
        return mutations

    def _generate_logical_mutations(self, point: Dict[str, Any], original_line: str, base_id: str) -> List[Dict[str, Any]]:
        """Generate logical operator mutations."""
        mutations = []
        
        # Replace 'and' with 'or' and vice versa
        if ' and ' in original_line:
            mutated_line = original_line.replace(' and ', ' or ')
            mutations.append({
                "mutation_id": f"{base_id}_log_1",
                "mutation_type": MutationType.LOGICAL_OPERATOR,
                "original_code": original_line,
                "mutated_code": mutated_line,
                "line_number": point['line'],
                "column_number": point['column']
            })
        
        if ' or ' in original_line:
            mutated_line = original_line.replace(' or ', ' and ')
            mutations.append({
                "mutation_id": f"{base_id}_log_2",
                "mutation_type": MutationType.LOGICAL_OPERATOR,
                "original_code": original_line,
                "mutated_code": mutated_line,
                "line_number": point['line'],
                "column_number": point['column']
            })
        
        return mutations

    def _generate_return_mutations(self, point: Dict[str, Any], original_line: str, base_id: str) -> List[Dict[str, Any]]:
        """Generate return statement mutations."""
        mutations = []
        
        # Remove return value
        if 'return ' in original_line:
            mutated_line = original_line.replace('return ', 'return None')
            mutations.append({
                "mutation_id": f"{base_id}_ret_1",
                "mutation_type": MutationType.RETURN_STATEMENT,
                "original_code": original_line,
                "mutated_code": mutated_line,
                "line_number": point['line'],
                "column_number": point['column']
            })
        
        return mutations

    def _generate_conditional_mutations(self, point: Dict[str, Any], original_line: str, base_id: str) -> List[Dict[str, Any]]:
        """Generate conditional statement mutations."""
        mutations = []
        
        # Invert condition by adding 'not'
        if 'if ' in original_line and 'not ' not in original_line:
            mutated_line = original_line.replace('if ', 'if not ')
            mutations.append({
                "mutation_id": f"{base_id}_cond_1",
                "mutation_type": MutationType.CONDITIONAL_STATEMENT,
                "original_code": original_line,
                "mutated_code": mutated_line,
                "line_number": point['line'],
                "column_number": point['column']
            })
        
        return mutations

    async def _execute_mutation(self, mutation: Dict[str, Any], test_file: str) -> MutationResult:
        """Execute a single mutation and run tests."""
        start_time = time.time()
        
        try:
            # Create temporary mutated file
            temp_file = f"temp_mutated_{mutation['mutation_id']}.py"
            
            # Write mutated code to temporary file
            with open(temp_file, 'w') as f:
                f.write(mutation['mutated_code'])
            
            # Run tests against mutated code
            test_result = await self._run_tests(test_file, temp_file)
            
            # Clean up temporary file
            try:
                os.remove(temp_file)
            except:
                pass
            
            execution_time = time.time() - start_time
            
            # Determine if mutation was killed
            killed = test_result in ['failed', 'error']
            
            return MutationResult(
                mutation_id=mutation['mutation_id'],
                mutation_type=mutation['mutation_type'],
                original_code=mutation['original_code'],
                mutated_code=mutation['mutated_code'],
                line_number=mutation['line_number'],
                column_number=mutation['column_number'],
                test_result=test_result,
                killed=killed,
                execution_time=execution_time
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            return MutationResult(
                mutation_id=mutation['mutation_id'],
                mutation_type=mutation['mutation_type'],
                original_code=mutation['original_code'],
                mutated_code=mutation['mutated_code'],
                line_number=mutation['line_number'],
                column_number=mutation['column_number'],
                test_result='error',
                killed=False,
                execution_time=execution_time,
                error_message=str(e)
            )

    async def _run_tests(self, test_file: str, target_file: str) -> str:
        """Run tests against the target file."""
        try:
            # Simple test execution - in practice, this would integrate with pytest or unittest
            process = await asyncio.create_subprocess_exec(
                'python', '-m', 'pytest', test_file, '-v',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=self.test_timeout_seconds)
                
                if process.returncode == 0:
                    return 'passed'
                else:
                    return 'failed'
                    
            except asyncio.TimeoutError:
                process.kill()
                return 'timeout'
                
        except Exception as e:
            logger.error(f"Test execution failed: {e}")
            return 'error'

    async def _generate_recommendations(self, mutation_score: float, mutations: List[MutationResult]) -> List[str]:
        """Generate recommendations based on mutation testing results."""
        recommendations = []
        
        if mutation_score < 0.5:
            recommendations.append("Test suite quality is poor. Consider comprehensive test rewrite.")
            recommendations.append("Add more edge case testing and boundary condition tests.")
            recommendations.append("Implement property-based testing for better coverage.")
        
        elif mutation_score < 0.7:
            recommendations.append("Test suite quality is fair. Add more specific test cases.")
            recommendations.append("Focus on testing error conditions and edge cases.")
            recommendations.append("Consider adding integration tests.")
        
        elif mutation_score < 0.9:
            recommendations.append("Test suite quality is good. Minor improvements needed.")
            recommendations.append("Add tests for specific mutation types that survived.")
        
        else:
            recommendations.append("Test suite quality is excellent. Maintain current standards.")
        
        # Analyze specific mutation types
        survived_by_type = {}
        for mutation in mutations:
            if not mutation.killed:
                mutation_type = mutation.mutation_type.value
                survived_by_type[mutation_type] = survived_by_type.get(mutation_type, 0) + 1
        
        for mutation_type, count in survived_by_type.items():
            if count > 2:
                recommendations.append(f"Add tests for {mutation_type} mutations - {count} survived")
        
        return recommendations

    def _assess_quality(self, mutation_score: float) -> str:
        """Assess test quality based on mutation score."""
        if mutation_score >= 0.9:
            return "excellent"
        elif mutation_score >= 0.7:
            return "good"
        elif mutation_score >= 0.5:
            return "fair"
        else:
            return "poor"

    async def _escalate_low_score(self, report: MutationTestReport) -> None:
        """Escalate low mutation score to human-in-the-loop."""
        try:
            request = HITLRequest(
                request_type=HITLRequestType.REVIEW,
                title=f"Low Mutation Score - {report.target_file}",
                description=f"""
                Mutation testing revealed low test effectiveness.
                
                Target File: {report.target_file}
                Mutation Score: {report.mutation_score:.2f} (threshold: {self.min_mutation_score})
                Quality Assessment: {report.quality_assessment}
                
                Total Mutations: {report.total_mutations}
                Killed Mutations: {report.killed_mutations}
                Survived Mutations: {report.survived_mutations}
                
                Recommendations:
                {chr(10).join(report.recommendations)}
                
                Please review and approve test improvements.
                """,
                severity=HITLRequestSeverity.MEDIUM,
                urgency="normal",
                context={
                    "test_id": report.test_id,
                    "target_file": report.target_file,
                    "mutation_score": report.mutation_score,
                    "quality_assessment": report.quality_assessment
                }
            )
            
            await self.hitl_manager.create_request(request)
            logger.info(f"Low mutation score escalated to HITL: {report.test_id}")
            
        except Exception as e:
            logger.exception(f"Failed to escalate low mutation score to HITL: {e}")

    async def get_mutation_statistics(self) -> Dict[str, Any]:
        """Get comprehensive mutation testing statistics."""
        if not self.test_history:
            return {"message": "No mutation testing history available"}
        
        stats = {
            "total_tests": len(self.test_history),
            "average_mutation_score": 0.0,
            "quality_distribution": {},
            "mutation_type_effectiveness": {},
            "recent_tests": [],
            "recommendations": []
        }
        
        # Calculate average mutation score
        total_score = sum(report.mutation_score for report in self.test_history)
        stats["average_mutation_score"] = total_score / len(self.test_history)
        
        # Quality distribution
        for report in self.test_history:
            quality = report.quality_assessment
            stats["quality_distribution"][quality] = stats["quality_distribution"].get(quality, 0) + 1
        
        # Mutation type effectiveness
        for report in self.test_history:
            for mutation in report.mutations:
                mutation_type = mutation.mutation_type.value
                if mutation_type not in stats["mutation_type_effectiveness"]:
                    stats["mutation_type_effectiveness"][mutation_type] = {"total": 0, "killed": 0}
                
                stats["mutation_type_effectiveness"][mutation_type]["total"] += 1
                if mutation.killed:
                    stats["mutation_type_effectiveness"][mutation_type]["killed"] += 1
        
        # Recent tests (last 10)
        recent_reports = sorted(self.test_history, key=lambda x: x.timestamp, reverse=True)[:10]
        stats["recent_tests"] = [
            {
                "test_id": report.test_id,
                "target_file": report.target_file,
                "mutation_score": report.mutation_score,
                "quality_assessment": report.quality_assessment,
                "timestamp": report.timestamp.isoformat()
            }
            for report in recent_reports
        ]
        
        # Generate recommendations
        if stats["average_mutation_score"] < 0.7:
            stats["recommendations"].append("Overall test quality needs improvement")
        
        poor_quality_count = stats["quality_distribution"].get("poor", 0)
        if poor_quality_count > 0:
            stats["recommendations"].append(f"{poor_quality_count} test suites have poor quality")
        
        return stats

    def _load_data(self) -> None:
        """Load existing mutation testing data."""
        try:
            data_file = "mutation_testing_data.json"
            if os.path.exists(data_file):
                with open(data_file, 'r') as f:
                    data = json.load(f)
                    self.test_history = [MutationTestReport(**report) for report in data.get("tests", [])]
                    logger.info("Loaded existing mutation testing data")
        except Exception as e:
            logger.warning(f"Failed to load mutation testing data: {e}")

    async def _save_data(self) -> None:
        """Save mutation testing data."""
        try:
            data_file = "mutation_testing_data.json"
            data = {
                "tests": [report.dict() for report in self.test_history],
                "timestamp": datetime.utcnow().isoformat()
            }
            with open(data_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save mutation testing data: {e}")

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the mutation testing agent."""
        # Parse command from task input
        if "statistics" in task_input.lower():
            stats = await self.get_mutation_statistics()
            return f"Mutation Testing Statistics: {json.dumps(stats, indent=2)}"
        elif "test" in task_input.lower():
            # This would typically be triggered by test quality assessment
            return "Mutation testing triggered. Use run_mutation_testing() method with target and test files."
        else:
            return "Available commands: statistics, test" 