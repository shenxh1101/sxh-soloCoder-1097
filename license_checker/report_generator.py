from __future__ import annotations

import csv
import json
from typing import List, Optional, Dict, Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from .models import ComplianceResult
from .dependency_tree import DependencyTree


class ReportGenerator:
    def __init__(
        self,
        results: List[ComplianceResult],
        dependency_tree: Optional[DependencyTree] = None,
    ):
        self._results = results
        self._dependency_tree = dependency_tree
        self._console = Console()

    def generate_text_report(
        self,
        show_tree: bool = True,
        include_dev: bool = True,
        check_compatibility: bool = True,
    ) -> str:
        results = self._filter_results(include_dev)

        if not results:
            return "[yellow]No packages to report.[/yellow]"

        summary = self._generate_summary(results)
        grouped_packages = self._group_packages_by_status(results)

        with self._console.capture() as capture:
            self._console.print(summary)
            self._console.print()
            self._console.print(grouped_packages)

            if check_compatibility:
                compatibility_issues = self._get_compatibility_issues(results)
                if compatibility_issues:
                    self._console.print()
                    self._console.print(compatibility_issues)

            if show_tree and self._dependency_tree:
                tree_output = self._generate_rich_tree(include_dev=include_dev)
                self._console.print()
                self._console.print(tree_output)

        return capture.get()

    def generate_json_report(self, include_dev: bool = True) -> str:
        results = self._filter_results(include_dev)
        summary = {
            "total": len(results),
            "allowed": 0,
            "not_allowed": 0,
            "needs_approval": 0,
            "denied": 0,
            "unknown": 0,
            "error": 0,
        }
        for result in results:
            status = result.status
            if status in summary:
                summary[status] += 1
            else:
                summary["unknown"] += 1

        report_data: Dict[str, Any] = {
            "summary": summary,
            "results": [result.to_dict() for result in results],
        }
        if self._dependency_tree:
            report_data["dependency_tree"] = self._dependency_tree.to_dict(include_dev=include_dev)
        return json.dumps(report_data, indent=2, ensure_ascii=False)

    def export_to_csv(
        self,
        output_path: str,
        include_dev: bool = True,
    ) -> None:
        results = self._filter_results(include_dev)

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Package Name",
                "Version",
                "License",
                "SPDX ID",
                "Status",
                "Reason",
                "Is Dev",
                "Package Manager",
            ])

            for result in results:
                writer.writerow([
                    result.package.name,
                    result.package.version,
                    result.license_info.name,
                    result.license_info.spdx_id,
                    result.status,
                    result.reason,
                    str(result.package.is_dev),
                    result.package.package_manager,
                ])

    def export_to_html(self, output_path: str) -> None:
        summary = self._get_summary_dict()

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>License Checker Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        h1 {{ color: #333; }}
        .summary {{ display: flex; gap: 20px; margin: 20px 0; }}
        .stat {{ padding: 15px; border-radius: 5px; color: white; min-width: 100px; text-align: center; }}
        .stat-allowed {{ background-color: #28a745; }}
        .stat-needs-approval {{ background-color: #ffc107; color: #333; }}
        .stat-denied {{ background-color: #dc3545; }}
        .stat-unknown {{ background-color: #6c757d; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background-color: #f8f9fa; }}
        tr:hover {{ background-color: #f5f5f5; }}
        .status-allowed {{ color: #28a745; font-weight: bold; }}
        .status-not_allowed {{ color: #dc3545; font-weight: bold; }}
        .status-needs_approval {{ color: #ffc107; font-weight: bold; }}
        .status-denied {{ color: #dc3545; font-weight: bold; }}
        .status-unknown {{ color: #6c757d; font-weight: bold; }}
    </style>
</head>
<body>
    <h1>License Compliance Report</h1>

    <div class="summary">
        <div class="stat">
            <div>Total</div>
            <div style="font-size: 24px; font-weight: bold;">{summary['total']}</div>
        </div>
        <div class="stat stat-allowed">
            <div>Allowed</div>
            <div style="font-size: 24px; font-weight: bold;">{summary['allowed']}</div>
        </div>
        <div class="stat stat-needs-approval">
            <div>Needs Approval</div>
            <div style="font-size: 24px; font-weight: bold;">{summary['needs_approval']}</div>
        </div>
        <div class="stat stat-denied">
            <div>Denied</div>
            <div style="font-size: 24px; font-weight: bold;">{summary['denied']}</div>
        </div>
        <div class="stat stat-unknown">
            <div>Unknown</div>
            <div style="font-size: 24px; font-weight: bold;">{summary['unknown']}</div>
        </div>
    </div>

    <h2>Packages</h2>
    <table>
        <thead>
            <tr>
                <th>Package</th>
                <th>Version</th>
                <th>License</th>
                <th>SPDX ID</th>
                <th>Status</th>
                <th>Reason</th>
                <th>Dev</th>
                <th>Manager</th>
            </tr>
        </thead>
        <tbody>
"""

        for result in self._results:
            html_content += f"""            <tr>
                <td>{result.package.name}</td>
                <td>{result.package.version}</td>
                <td>{result.license_info.name}</td>
                <td>{result.license_info.spdx_id}</td>
                <td class="status-{result.status}">{result.status}</td>
                <td>{result.reason}</td>
                <td>{'Yes' if result.package.is_dev else 'No'}</td>
                <td>{result.package.package_manager}</td>
            </tr>
"""

        html_content += """        </tbody>
    </table>
</body>
</html>
"""

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def _filter_results(self, include_dev: bool) -> List[ComplianceResult]:
        if include_dev:
            return self._results
        return [r for r in self._results if not r.package.is_dev]

    def _get_summary_dict(self) -> Dict[str, int]:
        summary = {
            "total": len(self._results),
            "allowed": 0,
            "not_allowed": 0,
            "needs_approval": 0,
            "denied": 0,
            "unknown": 0,
            "error": 0,
        }
        for result in self._results:
            status = result.status
            if status in summary:
                summary[status] += 1
            else:
                summary["unknown"] += 1
        return summary

    def _generate_summary(self, results: List[ComplianceResult]) -> Panel:
        status_counts: Dict[str, int] = {}
        for result in results:
            status = result.status
            status_counts[status] = status_counts.get(status, 0) + 1

        total = len(results)
        allowed = status_counts.get("allowed", 0)
        not_allowed = status_counts.get("not_allowed", 0)
        needs_approval = status_counts.get("needs_approval", 0)
        denied = status_counts.get("denied", 0)
        unknown = status_counts.get("unknown", 0)
        error = status_counts.get("error", 0)

        summary_text = Text()
        summary_text.append(f"Total Packages: {total}\n", style="bold")
        summary_text.append("  Allowed: ", style="green")
        summary_text.append(f"{allowed}\n")
        if not_allowed > 0:
            summary_text.append("  Not Allowed: ", style="red")
            summary_text.append(f"{not_allowed}\n")
        if needs_approval > 0:
            summary_text.append("  Needs Approval: ", style="yellow")
            summary_text.append(f"{needs_approval}\n")
        if denied > 0:
            summary_text.append("  Denied: ", style="red")
            summary_text.append(f"{denied}\n")
        if unknown > 0:
            summary_text.append("  Unknown: ", style="gray")
            summary_text.append(f"{unknown}\n")
        if error > 0:
            summary_text.append("  Errors: ", style="red")
            summary_text.append(f"{error}\n")

        return Panel(summary_text, title="[bold]License Compliance Summary[/bold]", border_style="blue")

    def _group_packages_by_status(self, results: List[ComplianceResult]) -> Panel:
        status_groups: Dict[str, List[ComplianceResult]] = {}
        for result in results:
            status = result.status
            if status not in status_groups:
                status_groups[status] = []
            status_groups[status].append(result)

        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Package", style="dim", width=30)
        table.add_column("Version", width=15)
        table.add_column("License", width=20)
        table.add_column("Status")
        table.add_column("Reason")

        status_styles = {
            "allowed": "green",
            "not_allowed": "red",
            "needs_approval": "yellow",
            "denied": "red",
            "unknown": "gray",
            "error": "red",
        }

        for status in ["denied", "not_allowed", "needs_approval", "unknown", "error", "allowed"]:
            if status in status_groups:
                for result in status_groups[status]:
                    style = status_styles.get(status, "white")
                    dev_marker = " [dev]" if result.package.is_dev else ""
                    table.add_row(
                        f"{result.package.name}{dev_marker}",
                        result.package.version,
                        result.license_info.spdx_id,
                        Text(status, style=style),
                        result.reason,
                    )

        return Panel(table, title="[bold]Packages by Status[/bold]", border_style="blue")

    def _get_compatibility_issues(self, results: List[ComplianceResult]) -> Optional[Panel]:
        issues: List[ComplianceResult] = []
        for result in results:
            if not result.compatible_with_project and result.status != "skipped":
                issues.append(result)

        if not issues:
            return None

        table = Table(show_header=True, header_style="bold red")
        table.add_column("Package", style="dim", width=30)
        table.add_column("Version", width=15)
        table.add_column("License", width=20)
        table.add_column("Conflict Detail", width=60)

        for result in issues:
            conflict_detail = "License compatibility conflict"
            if "Conflicts:" in result.reason:
                conflict_detail = result.reason.split("Conflicts:")[-1].strip()
            elif "Conflict between" in result.reason:
                conflict_detail = result.reason
            table.add_row(
                result.package.name,
                result.package.version,
                result.license_info.spdx_id,
                conflict_detail,
            )

        return Panel(table, title="[bold red]License Compatibility Issues[/bold red]", border_style="red")

    def _generate_rich_tree(self, include_dev: bool = True) -> Panel:
        if not self._dependency_tree or not hasattr(self._dependency_tree, "_roots"):
            return Panel("[yellow]No dependency tree available[/yellow]", title="[bold]Dependency Tree[/bold]", border_style="blue")

        visible_roots = [r for r in self._dependency_tree._roots if include_dev or not r.is_dev]
        tree = Tree("[bold]Dependency Tree[/bold]")

        def add_node(parent: Tree, pkg, visited=None):
            if visited is None:
                visited = set()

            pkg_key = f"{pkg.name}@{pkg.version}"
            if pkg_key in visited:
                parent.add(Text(f"{pkg.name}@{pkg.version} (circular)", style="italic gray"))
                return
            visited.add(pkg_key)

            node_text = Text()
            node_text.append(f"{pkg.name}@{pkg.version}")
            if pkg.license:
                node_text.append(f" ({pkg.license})", style="cyan")
            if pkg.is_dev:
                node_text.append(" [dev]", style="yellow")

            node = parent.add(node_text)

            for dep in pkg.dependencies:
                if include_dev or not dep.is_dev:
                    add_node(node, dep, visited.copy())

        for root in visible_roots:
            add_node(tree, root)

        return Panel(tree, title="[bold]Dependency Tree[/bold]", border_style="blue")
