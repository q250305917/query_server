#!/usr/bin/env python3
"""
Development Environment Verification Script for Universal Query API

This script verifies that the development environment is properly configured
for Epic 1 development work.
"""

import sys
import subprocess
import importlib
from pathlib import Path
from typing import List, Tuple

def run_command(command: str) -> Tuple[bool, str]:
    """Run a shell command and return success status and output."""
    try:
        result = subprocess.run(
            command.split(), 
            capture_output=True, 
            text=True, 
            timeout=30
        )
        return result.returncode == 0, result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return False, "Command timed out"
    except Exception as e:
        return False, str(e)

def check_python_version() -> bool:
    """Check if Python version is 3.9 or higher."""
    version_info = sys.version_info
    if version_info.major == 3 and version_info.minor >= 9:
        print(f"✅ Python {version_info.major}.{version_info.minor}.{version_info.micro} - OK")
        return True
    else:
        print(f"❌ Python {version_info.major}.{version_info.minor}.{version_info.micro} - Need Python 3.9+")
        return False

def check_required_packages() -> bool:
    """Check if required packages are installed."""
    required_packages = [
        "fastapi",
        "uvicorn",
        "pydantic", 
        "sqlglot",
        "pytest",
        "black",
        "isort",
        "flake8",
        "mypy",
        "pre_commit"
    ]
    
    all_good = True
    print("\n📦 Checking required packages:")
    
    for package in required_packages:
        try:
            importlib.import_module(package.replace("-", "_"))
            print(f"✅ {package} - Installed")
        except ImportError:
            print(f"❌ {package} - Not installed")
            all_good = False
    
    return all_good

def check_project_structure() -> bool:
    """Check if project structure is correct."""
    required_paths = [
        "src/query_api/__init__.py",
        "tests/__init__.py",
        "config/__init__.py",
        "pyproject.toml",
        "pytest.ini",
        ".pre-commit-config.yaml",
        ".env.example",
        "README.md",
        "docs/epics/epic-1-development-setup-guide.md",
        "docs/project-structure.md"
    ]
    
    all_good = True
    print("\n📁 Checking project structure:")
    
    for path in required_paths:
        file_path = Path(path)
        if file_path.exists():
            print(f"✅ {path} - Exists")
        else:
            print(f"❌ {path} - Missing")
            all_good = False
    
    return all_good

def check_git_config() -> bool:
    """Check git configuration."""
    print("\n🔧 Checking git configuration:")
    
    success, output = run_command("git --version")
    if not success:
        print("❌ Git - Not installed")
        return False
    print(f"✅ Git - {output.strip()}")
    
    # Check if we're in a git repository
    success, _ = run_command("git rev-parse --git-dir")
    if not success:
        print("❌ Git repository - Not initialized")
        return False
    print("✅ Git repository - Initialized")
    
    return True

def check_pre_commit() -> bool:
    """Check pre-commit installation."""
    print("\n🪝 Checking pre-commit hooks:")
    
    success, output = run_command("pre-commit --version")
    if not success:
        print("❌ pre-commit - Not installed")
        return False
    print(f"✅ pre-commit - {output.strip()}")
    
    # Check if hooks are installed
    hooks_path = Path(".git/hooks/pre-commit")
    if hooks_path.exists():
        print("✅ pre-commit hooks - Installed")
        return True
    else:
        print("⚠️  pre-commit hooks - Not installed (run: pre-commit install)")
        return False

def check_code_quality_tools() -> bool:
    """Check code quality tools."""
    print("\n🛠️  Checking code quality tools:")
    
    tools = ["black", "isort", "flake8", "mypy"]
    all_good = True
    
    for tool in tools:
        success, output = run_command(f"{tool} --version")
        if success:
            version = output.strip().split('\n')[0]
            print(f"✅ {tool} - {version}")
        else:
            print(f"❌ {tool} - Not available")
            all_good = False
    
    return all_good

def test_pytest_configuration() -> bool:
    """Test pytest configuration."""
    print("\n🧪 Testing pytest configuration:")
    
    # Create a simple test file
    test_content = '''
def test_environment_setup():
    """Simple test to verify pytest is working."""
    assert True

def test_imports():
    """Test that basic imports work."""
    import fastapi
    import pydantic
    import sqlglot
    assert True
'''
    
    test_file = Path("tests/test_env_verification.py")
    test_file.write_text(test_content)
    
    try:
        success, output = run_command("pytest tests/test_env_verification.py -v")
        if success and "PASSED" in output:
            print("✅ pytest - Configuration working")
            return True
        else:
            print(f"❌ pytest - Configuration issues: {output}")
            return False
    finally:
        # Clean up test file
        if test_file.exists():
            test_file.unlink()

def main():
    """Main verification function."""
    print("🔍 Universal Query API - Development Environment Verification")
    print("=" * 60)
    
    checks = [
        ("Python Version", check_python_version),
        ("Required Packages", check_required_packages),
        ("Project Structure", check_project_structure),
        ("Git Configuration", check_git_config),
        ("Pre-commit Setup", check_pre_commit),
        ("Code Quality Tools", check_code_quality_tools),
        ("Pytest Configuration", test_pytest_configuration),
    ]
    
    results = []
    for check_name, check_func in checks:
        try:
            result = check_func()
            results.append((check_name, result))
        except Exception as e:
            print(f"❌ {check_name} - Error: {e}")
            results.append((check_name, False))
    
    print("\n" + "=" * 60)
    print("📊 Verification Summary:")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for check_name, result in results:
        if result:
            print(f"✅ {check_name}")
            passed += 1
        else:
            print(f"❌ {check_name}")
    
    print(f"\nResult: {passed}/{total} checks passed")
    
    if passed == total:
        print("\n🎉 All checks passed! Your development environment is ready for Epic 1.")
        print("\nNext steps:")
        print("1. Review the development guide: docs/epics/epic-1-development-setup-guide.md")
        print("2. Start with Epic 1 Story 1.1: docs/stories/epic-1-story-1.1-project-initialization.md")
        return True
    else:
        print(f"\n⚠️  {total - passed} issues found. Please fix them before starting development.")
        print("\nFor help, see:")
        print("- docs/epics/epic-1-development-setup-guide.md")
        print("- README.md")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)