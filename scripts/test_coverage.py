#!/usr/bin/env python
"""
测试覆盖率检查脚本

用于验证代码测试覆盖率是否达到80%的KPI要求
生成详细的覆盖率报告
"""

import os
import sys
import subprocess
import json
from pathlib import Path
from typing import Dict, Any, List


class CoverageChecker:
    """测试覆盖率检查器"""
    
    def __init__(self, target_coverage: float = 80.0):
        self.target_coverage = target_coverage
        self.project_root = Path(__file__).parent.parent
        self.src_dir = self.project_root / "src"
        self.tests_dir = self.project_root / "tests"
        self.coverage_dir = self.project_root / "coverage_reports"
        
    def run_coverage_analysis(self) -> Dict[str, Any]:
        """运行覆盖率分析"""
        print("🔍 运行测试覆盖率分析...")
        
        # 确保覆盖率报告目录存在
        self.coverage_dir.mkdir(exist_ok=True)
        
        # 运行pytest with coverage
        cmd = [
            "python", "-m", "pytest",
            str(self.tests_dir),
            f"--cov={self.src_dir / 'query_api'}",
            "--cov-report=term-missing",
            "--cov-report=html:coverage_reports/html",
            "--cov-report=xml:coverage_reports/coverage.xml",
            "--cov-report=json:coverage_reports/coverage.json",
            "--cov-branch",  # 分支覆盖率
            "-v"
        ]
        
        try:
            result = subprocess.run(
                cmd,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode != 0:
                print(f"❌ 测试执行失败:")
                print(result.stdout)
                print(result.stderr)
                return None
                
            print("✅ 测试执行完成")
            print(result.stdout)
            
            # 解析覆盖率结果
            return self._parse_coverage_results()
            
        except subprocess.TimeoutExpired:
            print("❌ 测试执行超时")
            return None
        except Exception as e:
            print(f"❌ 执行测试时发生错误: {e}")
            return None
    
    def _parse_coverage_results(self) -> Dict[str, Any]:
        """解析覆盖率结果"""
        coverage_json_path = self.coverage_dir / "coverage.json"
        
        if not coverage_json_path.exists():
            print("❌ 找不到覆盖率JSON报告")
            return None
        
        try:
            with open(coverage_json_path, 'r') as f:
                coverage_data = json.load(f)
            
            return {
                "total_coverage": coverage_data["totals"]["percent_covered"],
                "line_coverage": coverage_data["totals"]["percent_covered_display"],
                "branch_coverage": coverage_data["totals"].get("percent_covered_branch", 0),
                "files": coverage_data["files"],
                "summary": coverage_data["totals"]
            }
        except Exception as e:
            print(f"❌ 解析覆盖率数据失败: {e}")
            return None
    
    def analyze_coverage_by_module(self, coverage_data: Dict[str, Any]) -> Dict[str, float]:
        """按模块分析覆盖率"""
        module_coverage = {}
        
        for file_path, file_data in coverage_data["files"].items():
            # 提取模块名
            relative_path = file_path.replace(str(self.src_dir) + "/", "")
            module_parts = relative_path.replace("/", ".").replace(".py", "").split(".")
            
            if len(module_parts) >= 2:
                module = f"{module_parts[0]}.{module_parts[1]}"
            else:
                module = module_parts[0]
            
            coverage_percent = (file_data["summary"]["covered_lines"] / 
                             max(file_data["summary"]["num_statements"], 1)) * 100
            
            if module not in module_coverage:
                module_coverage[module] = []
            module_coverage[module].append(coverage_percent)
        
        # 计算每个模块的平均覆盖率
        avg_module_coverage = {}
        for module, coverages in module_coverage.items():
            avg_module_coverage[module] = sum(coverages) / len(coverages)
        
        return avg_module_coverage
    
    def find_uncovered_lines(self, coverage_data: Dict[str, Any]) -> Dict[str, List[int]]:
        """找到未覆盖的代码行"""
        uncovered_lines = {}
        
        for file_path, file_data in coverage_data["files"].items():
            missing_lines = file_data["summary"]["missing_lines"]
            if missing_lines:
                relative_path = file_path.replace(str(self.project_root) + "/", "")
                uncovered_lines[relative_path] = missing_lines
        
        return uncovered_lines
    
    def generate_coverage_report(self, coverage_data: Dict[str, Any]) -> str:
        """生成详细的覆盖率报告"""
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("📊 测试覆盖率报告")
        report_lines.append("=" * 80)
        
        # 总体覆盖率
        total_coverage = coverage_data["total_coverage"]
        status_emoji = "✅" if total_coverage >= self.target_coverage else "❌"
        report_lines.append(f"\n{status_emoji} 总体覆盖率: {total_coverage:.2f}%")
        report_lines.append(f"🎯 目标覆盖率: {self.target_coverage}%")
        
        if total_coverage >= self.target_coverage:
            report_lines.append("🎉 恭喜！覆盖率达标")
        else:
            gap = self.target_coverage - total_coverage
            report_lines.append(f"⚠️  需要提高 {gap:.2f}% 才能达标")
        
        # 详细统计
        summary = coverage_data["summary"]
        report_lines.append(f"\n📈 详细统计:")
        report_lines.append(f"  总代码行数: {summary['num_statements']}")
        report_lines.append(f"  已覆盖行数: {summary['covered_lines']}")
        report_lines.append(f"  未覆盖行数: {summary['missing_lines']}")
        
        if "num_branches" in summary:
            branch_coverage = (summary.get("covered_branches", 0) / 
                             max(summary.get("num_branches", 1), 1)) * 100
            report_lines.append(f"  分支覆盖率: {branch_coverage:.2f}%")
        
        # 按模块分析
        module_coverage = self.analyze_coverage_by_module(coverage_data)
        report_lines.append(f"\n📦 模块覆盖率:")
        
        for module, coverage in sorted(module_coverage.items(), key=lambda x: x[1], reverse=True):
            status = "✅" if coverage >= self.target_coverage else "⚠️"
            report_lines.append(f"  {status} {module}: {coverage:.2f}%")
        
        # 最需要改进的文件
        low_coverage_files = []
        for file_path, file_data in coverage_data["files"].items():
            file_coverage = (file_data["summary"]["covered_lines"] / 
                           max(file_data["summary"]["num_statements"], 1)) * 100
            if file_coverage < self.target_coverage:
                relative_path = file_path.replace(str(self.project_root) + "/", "")
                low_coverage_files.append((relative_path, file_coverage))
        
        if low_coverage_files:
            report_lines.append(f"\n🔧 需要改进的文件 (覆盖率 < {self.target_coverage}%):")
            for file_path, coverage in sorted(low_coverage_files, key=lambda x: x[1]):
                report_lines.append(f"  ❌ {file_path}: {coverage:.2f}%")
        
        # 未覆盖的代码行
        uncovered_lines = self.find_uncovered_lines(coverage_data)
        if uncovered_lines:
            report_lines.append(f"\n🎯 未覆盖的代码行 (Top 5):")
            sorted_files = sorted(uncovered_lines.items(), key=lambda x: len(x[1]), reverse=True)
            
            for file_path, lines in sorted_files[:5]:
                lines_str = ", ".join(map(str, lines[:10]))  # 显示前10行
                if len(lines) > 10:
                    lines_str += f" ... (还有 {len(lines)-10} 行)"
                report_lines.append(f"  📄 {file_path}: 行 {lines_str}")
        
        return "\n".join(report_lines)
    
    def save_report_to_file(self, report: str, filename: str = "coverage_report.txt"):
        """保存报告到文件"""
        report_path = self.coverage_dir / filename
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        
        print(f"📄 详细报告已保存到: {report_path}")
    
    def check_coverage_gate(self, coverage_data: Dict[str, Any]) -> bool:
        """检查覆盖率门禁"""
        total_coverage = coverage_data["total_coverage"]
        
        if total_coverage >= self.target_coverage:
            print(f"✅ 覆盖率门禁通过: {total_coverage:.2f}% >= {self.target_coverage}%")
            return True
        else:
            print(f"❌ 覆盖率门禁失败: {total_coverage:.2f}% < {self.target_coverage}%")
            return False
    
    def suggest_improvements(self, coverage_data: Dict[str, Any]) -> List[str]:
        """提供改进建议"""
        suggestions = []
        
        # 找到覆盖率最低的文件
        low_coverage_files = []
        for file_path, file_data in coverage_data["files"].items():
            file_coverage = (file_data["summary"]["covered_lines"] / 
                           max(file_data["summary"]["num_statements"], 1)) * 100
            if file_coverage < self.target_coverage:
                relative_path = file_path.replace(str(self.project_root) + "/", "")
                low_coverage_files.append((relative_path, file_coverage, file_data))
        
        if low_coverage_files:
            suggestions.append("📝 优先改进以下文件的测试覆盖率:")
            
            # 按覆盖率排序，优先处理最低的
            low_coverage_files.sort(key=lambda x: x[1])
            
            for file_path, coverage, file_data in low_coverage_files[:5]:
                missing_lines = len(file_data["summary"]["missing_lines"])
                suggestions.append(f"   • {file_path} ({coverage:.1f}%) - 需要覆盖 {missing_lines} 行代码")
        
        # 按模块分析
        module_coverage = self.analyze_coverage_by_module(coverage_data)
        low_modules = [(mod, cov) for mod, cov in module_coverage.items() if cov < self.target_coverage]
        
        if low_modules:
            suggestions.append("\n🎯 建议重点关注以下模块:")
            for module, coverage in sorted(low_modules, key=lambda x: x[1]):
                suggestions.append(f"   • {module}: {coverage:.1f}%")
        
        # 通用建议
        suggestions.append("\n💡 提高覆盖率的建议:")
        suggestions.append("   • 为核心业务逻辑添加更多单元测试")
        suggestions.append("   • 增加异常情况和边界条件测试")
        suggestions.append("   • 添加集成测试覆盖端到端场景")
        suggestions.append("   • 使用参数化测试提高测试效率")
        
        return suggestions


def main():
    """主函数"""
    print("🧪 启动测试覆盖率检查...")
    
    # 解析命令行参数
    target_coverage = 80.0
    if len(sys.argv) > 1:
        try:
            target_coverage = float(sys.argv[1])
        except ValueError:
            print("⚠️  无效的目标覆盖率，使用默认值80%")
    
    checker = CoverageChecker(target_coverage)
    
    # 运行覆盖率分析
    coverage_data = checker.run_coverage_analysis()
    if not coverage_data:
        sys.exit(1)
    
    # 生成报告
    report = checker.generate_coverage_report(coverage_data)
    print(report)
    
    # 保存报告
    checker.save_report_to_file(report)
    
    # 提供改进建议
    suggestions = checker.suggest_improvements(coverage_data)
    if suggestions:
        print("\n" + "\n".join(suggestions))
    
    # 检查门禁
    gate_passed = checker.check_coverage_gate(coverage_data)
    
    print(f"\n📊 HTML报告: {checker.coverage_dir}/html/index.html")
    print(f"📊 XML报告: {checker.coverage_dir}/coverage.xml")
    
    # 根据门禁结果退出
    sys.exit(0 if gate_passed else 1)


if __name__ == "__main__":
    main()