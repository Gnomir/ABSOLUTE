"""
Code Analysis Workflow for A.B.S.O.L.U.T.E.
Automates code quality analysis, bug detection, and recommendations.
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import List, Dict, Tuple
from dataclasses import dataclass
from enum import Enum


class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class Issue:
    file: str
    line: int
    severity: Severity
    category: str
    description: str
    recommendation: str


class CodeAnalyzer:
    """Main code analysis workflow."""
    
    def __init__(self, project_root: str = "D:\\A.B.S.O.L.U.T.E"):
        self.project_root = Path(project_root)
        self.issues: List[Issue] = []
        
    def analyze_file(self, file_path: Path) -> List[Issue]:
        """Analyze a single Python file for issues."""
        issues = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.split('\n')
                
            # Check for common issues
            issues.extend(self._check_pep8(file_path, lines))
            issues.extend(self._check_type_hints(file_path, lines))
            issues.extend(self._check_docstrings(file_path, lines))
            issues.extend(self._check_edge_cases(file_path, lines))
            
        except Exception as e:
            print(f"Error analyzing {file_path}: {e}")
            
        return issues
    
    def _check_pep8(self, file_path: Path, lines: List[str]) -> List[Issue]:
        """Check PEP 8 compliance."""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # Check line length
            if len(line) > 79:
                issues.append(Issue(
                    file=str(file_path),
                    line=i,
                    severity=Severity.LOW,
                    category="PEP8",
                    description=f"Line too long ({len(line)} > 79)",
                    recommendation="Break line into multiple lines"
                ))
                
            # Check trailing whitespace
            if line.rstrip() != line:
                issues.append(Issue(
                    file=str(file_path),
                    line=i,
                    severity=Severity.LOW,
                    category="PEP8",
                    description="Trailing whitespace",
                    recommendation="Remove trailing whitespace"
                ))
                
        return issues
    
    def _check_type_hints(self, file_path: Path, lines: List[str]) -> List[Issue]:
        """Check for missing type hints."""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # Check function definitions without type hints
            if line.strip().startswith('def ') and '->' not in line and ':' in line:
                if '(' in line and ')' in line:
                    issues.append(Issue(
                        file=str(file_path),
                        line=i,
                        severity=Severity.MEDIUM,
                        category="Type Hints",
                        description="Function missing return type hint",
                        recommendation="Add return type annotation"
                    ))
                    
        return issues
    
    def _check_docstrings(self, file_path: Path, lines: List[str]) -> List[Issue]:
        """Check for missing docstrings."""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # Check class definitions without docstrings
            if line.strip().startswith('class '):
                # Check if next non-empty line is a docstring
                for j in range(i, min(i+3, len(lines))):
                    if lines[j].strip():
                        if not lines[j].strip().startswith('"""') and not lines[j].strip().startswith("'''"):
                            issues.append(Issue(
                                file=str(file_path),
                                line=i,
                                severity=Severity.MEDIUM,
                                category="Documentation",
                                description="Class missing docstring",
                                recommendation="Add class docstring"
                            ))
                        break
                        
        return issues
    
    def _check_edge_cases(self, file_path: Path, lines: List[str]) -> List[Issue]:
        """Check for potential edge case issues."""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # Check for division by zero
            if '/' in line and '0' in line:
                if 'clamp' not in line and 'min=' not in line:
                    issues.append(Issue(
                        file=str(file_path),
                        line=i,
                        severity=Severity.HIGH,
                        category="Edge Case",
                        description="Potential division by zero",
                        recommendation="Add zero check or clamp"
                    ))
                    
            # Check for index access without length check
            if '[0]' in line or '[-1]' in line:
                if 'if' not in line and 'assert' not in line:
                    issues.append(Issue(
                        file=str(file_path),
                        line=i,
                        severity=Severity.MEDIUM,
                        category="Edge Case",
                        description="Index access without length check",
                        recommendation="Add length check before access"
                    ))
                    
        return issues
    
    def analyze_directory(self, dir_path: Path) -> List[Issue]:
        """Analyze all Python files in a directory."""
        issues = []
        
        for file_path in dir_path.rglob("*.py"):
            # Skip test files and __pycache__
            if "test" in file_path.name or "__pycache__" in str(file_path):
                continue
                
            issues.extend(self.analyze_file(file_path))
            
        return issues
    
    def generate_report(self, issues: List[Issue]) -> str:
        """Generate analysis report."""
        report = ["# Code Analysis Report\n"]
        
        # Summary
        critical = sum(1 for i in issues if i.severity == Severity.CRITICAL)
        high = sum(1 for i in issues if i.severity == Severity.HIGH)
        medium = sum(1 for i in issues if i.severity == Severity.MEDIUM)
        low = sum(1 for i in issues if i.severity == Severity.LOW)
        
        report.append(f"## Summary\n")
        report.append(f"- Critical: {critical}")
        report.append(f"- High: {high}")
        report.append(f"- Medium: {medium}")
        report.append(f"- Low: {low}")
        report.append(f"- Total: {len(issues)}\n")
        
        # Details by severity
        for severity in [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW]:
            severity_issues = [i for i in issues if i.severity == severity]
            if severity_issues:
                report.append(f"## {severity.value.upper()} Issues\n")
                for issue in severity_issues:
                    report.append(f"### {issue.file}:{issue.line}")
                    report.append(f"- **Category:** {issue.category}")
                    report.append(f"- **Description:** {issue.description}")
                    report.append(f"- **Recommendation:** {issue.recommendation}\n")
                    
        return "\n".join(report)


def main():
    """Main entry point."""
    analyzer = CodeAnalyzer()
    
    # Analyze core directory
    core_path = analyzer.project_root / "core"
    if core_path.exists():
        print(f"Analyzing {core_path}...")
        issues = analyzer.analyze_directory(core_path)
        
        # Generate report
        report = analyzer.generate_report(issues)
        
        # Save report
        report_path = analyzer.project_root / "CODE_ANALYSIS_REPORT.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
            
        print(f"Report saved to {report_path}")
        print(f"Found {len(issues)} issues")
    else:
        print(f"Core directory not found: {core_path}")


if __name__ == "__main__":
    main()
