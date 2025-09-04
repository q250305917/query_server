#!/usr/bin/env python3
"""
Development utility scripts for Universal Query API.
"""

import subprocess
import sys
from pathlib import Path
from typing import List, Optional

import click


def run_command(cmd: List[str], cwd: Optional[Path] = None) -> bool:
    """
    Run a command and return success status.
    
    Args:
        cmd: Command to run as list of strings
        cwd: Working directory for command
    
    Returns:
        True if command succeeded, False otherwise
    """
    try:
        result = subprocess.run(
            cmd, 
            cwd=cwd, 
            check=True, 
            capture_output=True, 
            text=True
        )
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Command failed: {' '.join(cmd)}")
        print(f"Error: {e.stderr}")
        return False


@click.group()
def cli():
    """Universal Query API development tools."""
    pass


@cli.command()
def install():
    """Install development dependencies."""
    commands = [
        ["pip", "install", "-e", ".[dev]"],
        ["pre-commit", "install"]
    ]
    
    for cmd in commands:
        if not run_command(cmd):
            sys.exit(1)
    
    print("✅ Development dependencies installed successfully!")


@cli.command()
def format():
    """Format code using black and isort."""
    commands = [
        ["black", "src", "tests", "scripts"],
        ["isort", "src", "tests", "scripts"]
    ]
    
    for cmd in commands:
        if not run_command(cmd):
            sys.exit(1)
    
    print("✅ Code formatted successfully!")


@cli.command()
def lint():
    """Run code quality checks."""
    commands = [
        ["flake8", "src", "tests"],
        ["mypy", "src"]
    ]
    
    success = True
    for cmd in commands:
        if not run_command(cmd):
            success = False
    
    if success:
        print("✅ All linting checks passed!")
    else:
        print("❌ Some linting checks failed!")
        sys.exit(1)


@cli.command()
def test():
    """Run all tests."""
    cmd = ["pytest", "tests/", "-v", "--cov=src/query_api", "--cov-report=term-missing"]
    
    if run_command(cmd):
        print("✅ All tests passed!")
    else:
        print("❌ Some tests failed!")
        sys.exit(1)


@cli.command()
def serve():
    """Start development server."""
    cmd = ["uvicorn", "query_api.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n👋 Development server stopped")
    except subprocess.CalledProcessError:
        print("❌ Failed to start development server")
        sys.exit(1)


@cli.command()
def check():
    """Run all quality checks (format, lint, test)."""
    print("🔍 Running code formatting...")
    if not run_command(["black", "src", "tests", "scripts"]):
        sys.exit(1)
    
    if not run_command(["isort", "src", "tests", "scripts"]):
        sys.exit(1)
    
    print("🔍 Running linting checks...")
    if not run_command(["flake8", "src", "tests"]):
        sys.exit(1)
    
    if not run_command(["mypy", "src"]):
        sys.exit(1)
    
    print("🔍 Running tests...")
    if not run_command(["pytest", "tests/", "-v"]):
        sys.exit(1)
    
    print("✅ All checks passed! Ready for commit.")


@cli.command()
def clean():
    """Clean up build artifacts and cache files."""
    import shutil
    
    patterns = [
        "__pycache__",
        "*.pyc",
        ".pytest_cache",
        ".coverage",
        "htmlcov",
        "build",
        "dist",
        "*.egg-info"
    ]
    
    root = Path(".")
    for pattern in patterns:
        for path in root.rglob(pattern):
            if path.is_file():
                path.unlink()
                print(f"Removed file: {path}")
            elif path.is_dir():
                shutil.rmtree(path)
                print(f"Removed directory: {path}")
    
    print("✅ Cleanup completed!")


if __name__ == "__main__":
    cli()