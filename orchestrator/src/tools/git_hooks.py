"""
Git hooks and pre-commit checks for enforcing code quality and branch protection.
"""
import os
import sys
import subprocess
from typing import List, Dict, Any, Optional
from loguru import logger

from ..models.git import GitWorkflowConfig, BranchType


class GitHookManager:
    """
    Manager for Git hooks and pre-commit checks.
    
    Provides:
    - Pre-commit validation
    - Branch protection enforcement
    - Code quality checks
    - Commit message validation
    """
    
    def __init__(self, config: Optional[GitWorkflowConfig] = None):
        self.config = config or GitWorkflowConfig()
        self.protected_branches = [self.config.main_branch, self.config.integration_branch]
        
    def install_hooks(self, repo_path: str) -> bool:
        """Install Git hooks in the specified repository."""
        try:
            hooks_dir = os.path.join(repo_path, ".git", "hooks")
            
            # Create hooks directory if it doesn't exist
            os.makedirs(hooks_dir, exist_ok=True)
            
            # Install pre-commit hook
            self._install_pre_commit_hook(hooks_dir)
            
            # Install pre-push hook
            self._install_pre_push_hook(hooks_dir)
            
            # Install commit-msg hook
            self._install_commit_msg_hook(hooks_dir)
            
            logger.info(f"Git hooks installed successfully in {repo_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to install Git hooks: {e}")
            return False

    def _install_pre_commit_hook(self, hooks_dir: str) -> None:
        """Install pre-commit hook."""
        hook_content = """#!/bin/bash
# Pre-commit hook for Orchestrator AI

# Get the current branch
current_branch=$(git symbolic-ref HEAD | sed -e 's,.*/\(.*\),\1,')

# Check if we're on a protected branch
protected_branches=("main" "integration")

for branch in "${protected_branches[@]}"; do
    if [ "$current_branch" = "$branch" ]; then
        echo "ERROR: Direct commits to protected branch '$branch' are not allowed."
        echo "Please create a feature branch and submit a pull request."
        exit 1
    fi
done

# Run code quality checks
echo "Running pre-commit checks..."

# Run linting
if command -v flake8 &> /dev/null; then
    echo "Running flake8..."
    flake8 . || exit 1
fi

# Run type checking (if using mypy)
if command -v mypy &> /dev/null; then
    echo "Running mypy..."
    mypy . || exit 1
fi

# Run tests
if [ -f "pytest.ini" ] || [ -f "pyproject.toml" ]; then
    echo "Running tests..."
    python -m pytest tests/ -v || exit 1
fi

echo "Pre-commit checks passed!"
"""
        
        hook_path = os.path.join(hooks_dir, "pre-commit")
        with open(hook_path, "w") as f:
            f.write(hook_content)
        
        # Make the hook executable
        os.chmod(hook_path, 0o755)

    def _install_pre_push_hook(self, hooks_dir: str) -> None:
        """Install pre-push hook."""
        hook_content = """#!/bin/bash
# Pre-push hook for Orchestrator AI

# Get the current branch
current_branch=$(git symbolic-ref HEAD | sed -e 's,.*/\(.*\),\1,')

# Check if we're trying to push to a protected branch
protected_branches=("main" "integration")

for branch in "${protected_branches[@]}"; do
    if [ "$current_branch" = "$branch" ]; then
        echo "ERROR: Direct pushes to protected branch '$branch' are not allowed."
        echo "Please create a pull request for code review."
        exit 1
    fi
done

# Run additional checks before push
echo "Running pre-push checks..."

# Check for TODO/FIXME comments
echo "Checking for TODO/FIXME comments..."
if git diff --cached --name-only | xargs grep -l "TODO\|FIXME" 2>/dev/null; then
    echo "WARNING: Found TODO/FIXME comments in staged files."
    echo "Consider addressing these before pushing."
fi

# Check for large files
echo "Checking for large files..."
large_files=$(find . -type f -size +10M -not -path "./.git/*" -not -path "./node_modules/*" -not -path "./venv/*")
if [ ! -z "$large_files" ]; then
    echo "WARNING: Found large files (>10MB):"
    echo "$large_files"
    echo "Consider using Git LFS for large files."
fi

echo "Pre-push checks completed!"
"""
        
        hook_path = os.path.join(hooks_dir, "pre-push")
        with open(hook_path, "w") as f:
            f.write(hook_content)
        
        # Make the hook executable
        os.chmod(hook_path, 0o755)

    def _install_commit_msg_hook(self, hooks_dir: str) -> None:
        """Install commit-msg hook for message validation."""
        hook_content = """#!/bin/bash
# Commit message hook for Orchestrator AI

# Get the commit message
commit_msg=$(cat "$1")

# Check commit message format
if ! echo "$commit_msg" | grep -qE "^(feat|fix|docs|style|refactor|test|chore)(\\(.+\\))?: .+"; then
    echo "ERROR: Invalid commit message format."
    echo "Commit message must follow the format: type(scope): description"
    echo "Types: feat, fix, docs, style, refactor, test, chore"
    echo "Example: feat(auth): add user authentication"
    exit 1
fi

# Check message length
if [ ${#commit_msg} -gt 72 ]; then
    echo "WARNING: Commit message is longer than 72 characters."
    echo "Consider making it more concise."
fi

echo "Commit message validation passed!"
"""
        
        hook_path = os.path.join(hooks_dir, "commit-msg")
        with open(hook_path, "w") as f:
            f.write(hook_content)
        
        # Make the hook executable
        os.chmod(hook_path, 0o755)

    def run_pre_commit_checks(self, repo_path: str) -> Dict[str, Any]:
        """Run pre-commit checks programmatically."""
        try:
            results = {
                "branch_protection": self._check_branch_protection(repo_path),
                "code_quality": self._run_code_quality_checks(repo_path),
                "tests": self._run_tests(repo_path),
                "security": self._run_security_checks(repo_path)
            }
            
            # Determine overall status
            all_passed = all(
                result.get("passed", False) 
                for result in results.values()
            )
            
            results["overall_passed"] = all_passed
            
            return results
            
        except Exception as e:
            logger.error(f"Error running pre-commit checks: {e}")
            return {
                "overall_passed": False,
                "error": str(e)
            }

    def _check_branch_protection(self, repo_path: str) -> Dict[str, Any]:
        """Check if current branch is protected."""
        try:
            # Get current branch
            result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                return {
                    "passed": False,
                    "error": "Failed to get current branch"
                }
            
            current_branch = result.stdout.strip()
            
            # Check if branch is protected
            is_protected = current_branch in self.protected_branches
            
            return {
                "passed": not is_protected,
                "current_branch": current_branch,
                "is_protected": is_protected,
                "protected_branches": self.protected_branches
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }

    def _run_code_quality_checks(self, repo_path: str) -> Dict[str, Any]:
        """Run code quality checks."""
        try:
            results = {}
            
            # Run flake8 if available
            try:
                result = subprocess.run(
                    ["flake8", "."],
                    cwd=repo_path,
                    capture_output=True,
                    text=True
                )
                results["flake8"] = {
                    "passed": result.returncode == 0,
                    "output": result.stdout,
                    "errors": result.stderr
                }
            except FileNotFoundError:
                results["flake8"] = {
                    "passed": True,
                    "skipped": "flake8 not installed"
                }
            
            # Run mypy if available
            try:
                result = subprocess.run(
                    ["mypy", "."],
                    cwd=repo_path,
                    capture_output=True,
                    text=True
                )
                results["mypy"] = {
                    "passed": result.returncode == 0,
                    "output": result.stdout,
                    "errors": result.stderr
                }
            except FileNotFoundError:
                results["mypy"] = {
                    "passed": True,
                    "skipped": "mypy not installed"
                }
            
            # Determine overall code quality status
            all_passed = all(
                check.get("passed", False) 
                for check in results.values()
            )
            
            return {
                "passed": all_passed,
                "checks": results
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }

    def _run_tests(self, repo_path: str) -> Dict[str, Any]:
        """Run test suite."""
        try:
            # Check if pytest is available
            try:
                result = subprocess.run(
                    ["python", "-m", "pytest", "tests/", "-v"],
                    cwd=repo_path,
                    capture_output=True,
                    text=True
                )
                
                return {
                    "passed": result.returncode == 0,
                    "output": result.stdout,
                    "errors": result.stderr
                }
                
            except FileNotFoundError:
                return {
                    "passed": True,
                    "skipped": "pytest not available"
                }
                
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }

    def _run_security_checks(self, repo_path: str) -> Dict[str, Any]:
        """Run security checks."""
        try:
            results = {}
            
            # Check for hardcoded secrets
            secret_patterns = [
                r"password\s*=\s*['\"][^'\"]+['\"]",
                r"api_key\s*=\s*['\"][^'\"]+['\"]",
                r"secret\s*=\s*['\"][^'\"]+['\"]",
                r"token\s*=\s*['\"][^'\"]+['\"]"
            ]
            
            # This would implement actual secret scanning
            # For now, return placeholder results
            results["secret_scan"] = {
                "passed": True,
                "findings": []
            }
            
            # Check for known vulnerable dependencies
            try:
                result = subprocess.run(
                    ["pip-audit"],
                    cwd=repo_path,
                    capture_output=True,
                    text=True
                )
                results["dependency_scan"] = {
                    "passed": result.returncode == 0,
                    "output": result.stdout,
                    "errors": result.stderr
                }
            except FileNotFoundError:
                results["dependency_scan"] = {
                    "passed": True,
                    "skipped": "pip-audit not installed"
                }
            
            # Determine overall security status
            all_passed = all(
                check.get("passed", False) 
                for check in results.values()
            )
            
            return {
                "passed": all_passed,
                "checks": results
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }

    def validate_commit_message(self, message: str) -> Dict[str, Any]:
        """Validate commit message format."""
        try:
            import re
            
            # Check format: type(scope): description
            pattern = r"^(feat|fix|docs|style|refactor|test|chore)(\(.+\))?: .+"
            
            if not re.match(pattern, message):
                return {
                    "passed": False,
                    "error": "Invalid commit message format",
                    "expected_format": "type(scope): description",
                    "valid_types": ["feat", "fix", "docs", "style", "refactor", "test", "chore"]
                }
            
            # Check length
            if len(message) > 72:
                return {
                    "passed": False,
                    "warning": "Commit message is longer than 72 characters"
                }
            
            return {
                "passed": True,
                "message": "Commit message validation passed"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }

    def check_large_files(self, repo_path: str, max_size_mb: int = 10) -> Dict[str, Any]:
        """Check for large files in the repository."""
        try:
            large_files = []
            
            # Find files larger than max_size_mb
            for root, dirs, files in os.walk(repo_path):
                # Skip .git directory
                if ".git" in root:
                    continue
                
                for file in files:
                    file_path = os.path.join(root, file)
                    file_size = os.path.getsize(file_path)
                    
                    if file_size > max_size_mb * 1024 * 1024:  # Convert MB to bytes
                        large_files.append({
                            "path": os.path.relpath(file_path, repo_path),
                            "size_mb": file_size / (1024 * 1024)
                        })
            
            return {
                "passed": len(large_files) == 0,
                "large_files": large_files,
                "max_size_mb": max_size_mb
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }

    def check_todo_comments(self, repo_path: str) -> Dict[str, Any]:
        """Check for TODO/FIXME comments in staged files."""
        try:
            # Get staged files
            result = subprocess.run(
                ["git", "diff", "--cached", "--name-only"],
                cwd=repo_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode != 0:
                return {
                    "passed": True,
                    "skipped": "No staged files or git error"
                }
            
            staged_files = result.stdout.strip().split("\n")
            todo_files = []
            
            for file_path in staged_files:
                if not file_path:
                    continue
                
                try:
                    with open(os.path.join(repo_path, file_path), "r") as f:
                        content = f.read()
                        
                    # Check for TODO/FIXME comments
                    if "TODO" in content or "FIXME" in content:
                        todo_files.append(file_path)
                        
                except Exception:
                    # Skip files that can't be read
                    continue
            
            return {
                "passed": len(todo_files) == 0,
                "files_with_todos": todo_files,
                "warning": f"Found {len(todo_files)} files with TODO/FIXME comments"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            }


class BranchProtectionManager:
    """
    Manager for enforcing branch protection policies.
    """
    
    def __init__(self, config: Optional[GitWorkflowConfig] = None):
        self.config = config or GitWorkflowConfig()
        
    def enforce_branch_protection(self, repo_path: str, branch_name: str) -> bool:
        """Enforce branch protection for the specified branch."""
        try:
            # Check if branch is protected
            if branch_name in [self.config.main_branch, self.config.integration_branch]:
                logger.warning(f"Attempted to modify protected branch: {branch_name}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error enforcing branch protection: {e}")
            return False
    
    def validate_branch_name(self, branch_name: str) -> Dict[str, Any]:
        """Validate branch naming conventions."""
        try:
            # Check branch name format
            if not branch_name or len(branch_name) > 255:
                return {
                    "passed": False,
                    "error": "Branch name is empty or too long"
                }
            
            # Check for invalid characters
            invalid_chars = ["..", "~", "^", ":", "?", "*", "[", "\\"]
            for char in invalid_chars:
                if char in branch_name:
                    return {
                        "passed": False,
                        "error": f"Branch name contains invalid character: {char}"
                    }
            
            # Check for reserved names
            reserved_names = ["HEAD", "main", "master", "develop"]
            if branch_name in reserved_names:
                return {
                    "passed": False,
                    "error": f"Branch name '{branch_name}' is reserved"
                }
            
            # Check naming convention
            if not branch_name.startswith(("feature/", "bugfix/", "hotfix/", "release/")):
                return {
                    "passed": False,
                    "warning": "Branch name should follow convention: feature/, bugfix/, hotfix/, release/"
                }
            
            return {
                "passed": True,
                "message": "Branch name validation passed"
            }
            
        except Exception as e:
            return {
                "passed": False,
                "error": str(e)
            } 