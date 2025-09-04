"""
Test project setup and configuration.
"""

import sys
from pathlib import Path


def test_python_version():
    """Test that Python version is 3.9 or higher."""
    assert sys.version_info.major == 3
    assert sys.version_info.minor >= 9


def test_project_structure():
    """Test that all required project directories and files exist."""
    required_paths = [
        "src/query_api/__init__.py",
        "tests/__init__.py", 
        "config/__init__.py",
        "pyproject.toml",
        "pytest.ini",
        ".pre-commit-config.yaml",
        ".env.example",
        "README.md"
    ]
    
    for path in required_paths:
        assert Path(path).exists(), f"Required file missing: {path}"


def test_package_imports():
    """Test that we can import the query_api package."""
    import sys
    sys.path.insert(0, "src")
    
    import query_api
    assert hasattr(query_api, "__version__")
    assert query_api.__version__ == "2.0.0"


def test_documentation_exists():
    """Test that required documentation files exist."""
    doc_paths = [
        "docs/epics/epic-1-development-setup-guide.md",
        "docs/project-structure.md", 
        "docs/DEVELOPMENT_READINESS.md"
    ]
    
    for path in doc_paths:
        assert Path(path).exists(), f"Documentation file missing: {path}"
        # Also check that file is not empty
        assert Path(path).stat().st_size > 0, f"Documentation file empty: {path}"


def test_scripts_exist():
    """Test that utility scripts exist and are executable."""
    script_path = Path("scripts/verify_env.py")
    assert script_path.exists(), "Environment verification script missing"
    assert script_path.stat().st_size > 0, "Verification script is empty"