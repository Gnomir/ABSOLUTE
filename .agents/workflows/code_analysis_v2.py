"""
Code Analysis Workflow v2 — Refined for A.B.S.O.L.U.T.E.
Focuses on real issues, reduces false positives.
"""

import ast
import re
from pathlib import Path
from typing import List, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import math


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
    code_snippet: str = ""


class RefinedCodeAnalyzer:
    """Refined code analysis with reduced false positives."""
    
    def __init__(self, project_root: str = "E:\\A.B.S.O.L.U.T.E"):
        self.project_root = Path(project_root)
        self.issues: List[Issue] = []
        self.checked_files: Set[str] = set()
        
    def analyze_file(self, file_path: Path) -> List[Issue]:
        """Analyze a single Python file for real issues."""
        issues = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.split('\n')
                
            # Parse AST for accurate analysis
            try:
                tree = ast.parse(content)
                issues.extend(self._analyze_ast(file_path, tree, lines))
            except SyntaxError:
                issues.append(Issue(
                    file=str(file_path),
                    line=1,
                    severity=Severity.CRITICAL,
                    category="Syntax",
                    description="Syntax error in file",
                    recommendation="Fix syntax error"
                ))
                
        except Exception as e:
            print(f"Error analyzing {file_path}: {e}")
            
        return issues
    
    def _analyze_ast(self, file_path: Path, tree: ast.AST, lines: List[str]) -> List[Issue]:
        """Analyze AST for real issues."""
        issues = []
        
        for node in ast.walk(tree):
            # Check for division by zero
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                issues.extend(self._check_division_by_zero(file_path, node, lines))
                
            # Check for missing error handling
            if isinstance(node, ast.Call):
                issues.extend(self._check_missing_error_handling(file_path, node, lines))
                
            # Check for unsafe operations
            if isinstance(node, ast.Attribute):
                issues.extend(self._check_unsafe_operations(file_path, node, lines))
                
        return issues
    
    def _check_division_by_zero(self, file_path: Path, node: ast.BinOp, lines: List[str]) -> List[Issue]:
        """Check for potential division by zero."""
        issues = []
        
        if isinstance(node.op, ast.Div):
            # Check if divisor could be zero
            if isinstance(node.right, ast.Constant) and node.right.value == 0:
                issues.append(Issue(
                    file=str(file_path),
                    line=node.lineno,
                    severity=Severity.CRITICAL,
                    category="Division by Zero",
                    description="Division by literal zero",
                    recommendation="Add zero check or use safe division",
                    code_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else ""
                ))
            elif isinstance(node.right, ast.Name):
                # Could be zero - check context
                issues.append(Issue(
                    file=str(file_path),
                    line=node.lineno,
                    severity=Severity.HIGH,
                    category="Division by Zero",
                    description=f"Potential division by zero (variable: {node.right.id})",
                    recommendation=f"Add check: if {node.right.id} != 0:",
                    code_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else ""
                ))
                
        return issues
    
    def _check_missing_error_handling(self, file_path: Path, node: ast.Call, lines: List[str]) -> List[Issue]:
        """Check for missing error handling."""
        issues = []
        
        # Check for file operations without try/except
        if isinstance(node.func, ast.Attribute):
            if node.func.attr in ['open', 'read', 'write']:
                issues.append(Issue(
                    file=str(file_path),
                    line=node.lineno,
                    severity=Severity.MEDIUM,
                    category="Error Handling",
                    description="File operation without error handling",
                    recommendation="Wrap in try/except block",
                    code_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else ""
                ))
                
        return issues
    
    def _check_unsafe_operations(self, file_path: Path, node: ast.Attribute, lines: List[str]) -> List[Issue]:
        """Check for unsafe operations."""
        issues = []
        
        # Check for potential attribute errors
        if node.attr.startswith('_'):
            issues.append(Issue(
                file=str(file_path),
                line=node.lineno,
                severity=Severity.LOW,
                category="Code Style",
                description=f"Access to private attribute: {node.attr}",
                recommendation="Consider using public API",
                code_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else ""
            ))
            
        return issues
    
    def analyze_directory(self, dir_path: Path) -> List[Issue]:
        """Analyze all Python files in a directory."""
        issues = []
        
        # Directories to exclude
        exclude_dirs = {
            "__pycache__",
            ".venv",
            "venv",
            "env",
            ".env",
            "node_modules",
            ".git",
            "native_extension",
            "build",
            "dist",
        }
        
        # Priority files - focus on critical modules
        priority_files = [
            "grover_attention.py",
            "amplitude_engine.py",
            "aqua_dialogue_agent.py",
            "holographic_aqua_model.py",
            "quantum_autograd.py",
        ]
        
        # First analyze priority files
        for file_name in priority_files:
            file_path = dir_path / file_name
            if file_path.exists():
                issues.extend(self.analyze_file(file_path))
                
        # Then analyze other files
        for file_path in dir_path.rglob("*.py"):
            # Skip excluded directories
            if any(excluded in str(file_path) for excluded in exclude_dirs):
                continue
                
            # Skip test files
            if file_path.name.startswith("test_"):
                continue
                
            # Skip priority files (already analyzed)
            if file_path.name in priority_files:
                continue
                
            issues.extend(self.analyze_file(file_path))
            
        return issues
    
    def generate_report(self, issues: List[Issue]) -> str:
        """Generate refined analysis report."""
        report = ["# Code Analysis Report v2\n"]
        
        # Summary
        critical = sum(1 for i in issues if i.severity == Severity.CRITICAL)
        high = sum(1 for i in issues if i.severity == Severity.HIGH)
        medium = sum(1 for i in issues if i.severity == Severity.MEDIUM)
        low = sum(1 for i in issues if i.severity == Severity.LOW)
        
        report.append("## Summary\n")
        report.append(f"- **Critical:** {critical}")
        report.append(f"- **High:** {high}")
        report.append(f"- **Medium:** {medium}")
        report.append(f"- **Low:** {low}")
        report.append(f"- **Total:** {len(issues)}\n")
        
        # Score
        score = max(0, 10 - (critical * 2) - (high * 0.5) - (medium * 0.1) - (low * 0.01))
        report.append(f"## Score: {score:.1f}/10\n")
        
        # Details by severity
        for severity in [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW]:
            severity_issues = [i for i in issues if i.severity == severity]
            if severity_issues:
                report.append(f"## {severity.value.upper()} Issues ({len(severity_issues)})\n")
                for issue in severity_issues[:20]:  # Limit to 20 per severity
                    report.append(f"### {issue.file}:{issue.line}")
                    report.append(f"- **Category:** {issue.category}")
                    report.append(f"- **Description:** {issue.description}")
                    report.append(f"- **Recommendation:** {issue.recommendation}")
                    if issue.code_snippet:
                        report.append(f"- **Code:** `{issue.code_snippet.strip()}`")
                    report.append("")
                    
        return "\n".join(report)


def main():
    """Main entry point."""
    analyzer = RefinedCodeAnalyzer()
    
    # Analyze core directory
    core_path = analyzer.project_root / "core"
    if core_path.exists():
        print(f"Analyzing {core_path}...")
        issues = analyzer.analyze_directory(core_path)
        
        # Generate report
        report = analyzer.generate_report(issues)
        
        # Save report
        report_path = analyzer.project_root / "CODE_ANALYSIS_REPORT_V2.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
            
        print(f"Report saved to {report_path}")
        print(f"Found {len(issues)} issues")
    else:
        print(f"Core directory not found: {core_path}")


if __name__ == "__main__":
    main()
