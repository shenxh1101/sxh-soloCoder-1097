from __future__ import annotations

import os
import sys
from typing import Dict, List, Optional, Tuple

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .models import Package, ComplianceResult, LicenseInfo
from .dependency_tree import DependencyTree
from .compliance_engine import ComplianceEngine, CompliancePolicy
from .license_db import LicenseDatabase
from .license_fetcher import LicenseFetcher
from .license_compatibility import LicenseCompatibilityChecker
from .report_generator import ReportGenerator
from .parsers import BaseParser, NpmParser, PoetryParser, GoModParser, PipParser


console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="license-checker")
def cli() -> None:
    """License Checker - A tool for checking license compliance of dependencies."""
    pass


@cli.command()
@click.argument("project_path", type=click.Path(exists=True, file_okay=True, dir_okay=True))
@click.option("--config", type=click.Path(exists=True, dir_okay=False), help="Path to configuration file")
@click.option("--format", "output_format", type=click.Choice(["text", "json", "csv"]), default="text", help="Output format")
@click.option("--output", type=click.Path(dir_okay=False), help="Output file path")
@click.option("--include-dev/--no-include-dev", default=True, help="Include development dependencies")
@click.option("--show-tree/--no-show-tree", default=True, help="Show dependency tree")
@click.option("--check-compatibility/--no-check-compatibility", default=True, help="Check license compatibility")
@click.option("--fetch-online/--no-fetch-online", default=False, help="Fetch license information online")
def check(
    project_path: str,
    config: Optional[str],
    output_format: str,
    output: Optional[str],
    include_dev: bool,
    show_tree: bool,
    check_compatibility: bool,
    fetch_online: bool,
) -> None:
    """Check license compliance of dependencies in the project."""
    try:
        project_path = os.path.abspath(project_path)

        parser_info = _get_parser_for_project(project_path)
        if not parser_info:
            console.print("[red]Error:[/red] No supported project type found.")
            console.print("Supported formats: package.json (npm), pyproject.toml (poetry), go.mod (go), requirements.txt (pip)")
            sys.exit(1)

        parser, lock_file_path = parser_info
        packages = parser.parse(lock_file_path)
        if not packages:
            console.print("[yellow]Warning:[/yellow] No dependencies found.")
            sys.exit(0)

        dependency_tree = DependencyTree(packages)
        dependency_tree.build_tree()

        all_packages = dependency_tree.get_all_packages(include_dev=include_dev)

        license_db = LicenseDatabase()

        if fetch_online:
            with console.status("[bold green]Fetching license information online...[/bold green]"):
                license_fetcher = LicenseFetcher()
                for pkg in all_packages:
                    if not pkg.license or pkg.license == "UNKNOWN":
                        online_license = license_fetcher.fetch_license(
                            pkg.name, pkg.package_manager, version=pkg.version
                        )
                        if online_license:
                            pkg.license = online_license

        policy = CompliancePolicy()
        if config:
            try:
                engine = ComplianceEngine(policy, license_db)
                engine.load_policy_from_yaml(config)
                policy = engine._policy
            except Exception as e:
                console.print(f"[yellow]Warning:[/yellow] Failed to load policy file: {e}")
                console.print("Using default policy.")

        engine = ComplianceEngine(policy, license_db)
        results = engine.check_all_packages(all_packages)

        if check_compatibility:
            results = _check_compatibility(results, engine)

        report_generator = ReportGenerator(results, dependency_tree)

        if output_format == "json":
            json_report = report_generator.generate_json_report(include_dev=include_dev)
            if output:
                with open(output, "w", encoding="utf-8") as f:
                    f.write(json_report)
                console.print(f"[green]JSON report saved to:[/green] {output}")
            else:
                console.print(json_report)
        elif output_format == "csv":
            if not output:
                output = "license_report.csv"
            report_generator.export_to_csv(output, include_dev=include_dev)
            console.print(f"[green]CSV report saved to:[/green] {output}")
        else:
            text_report = report_generator.generate_text_report(
                show_tree=show_tree,
                include_dev=include_dev,
                check_compatibility=check_compatibility,
            )
            if output:
                with open(output, "w", encoding="utf-8") as f:
                    f.write(text_report)
                console.print(f"[green]Text report saved to:[/green] {output}")
            else:
                console.print(text_report)

        failing_statuses = {"denied", "error", "not_allowed", "needs_approval", "unknown"}
        has_issues = any(r.status in failing_statuses for r in results)
        if has_issues:
            sys.exit(1)

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command()
@click.option("--category", type=click.Choice(["permissive", "copyleft", "proprietary", "other"]), help="Filter by license category")
@click.option("--search", type=str, help="Search keyword in license name or SPDX ID")
def licenses(category: Optional[str], search: Optional[str]) -> None:
    """List supported licenses."""
    try:
        license_db = LicenseDatabase()

        if category:
            licenses_list = license_db.get_licenses_by_category(category)
        elif search:
            licenses_list = license_db.search_license(search)
        else:
            licenses_list = license_db.get_all_licenses()

        if not licenses_list:
            console.print("[yellow]No licenses found.[/yellow]")
            return

        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("SPDX ID", width=30)
        table.add_column("Name", width=40)
        table.add_column("Category", width=15)
        table.add_column("OSI Approved", justify="center")
        table.add_column("Copyleft", justify="center")
        table.add_column("Permissive", justify="center")

        category_styles = {
            "permissive": "green",
            "copyleft": "yellow",
            "proprietary": "red",
            "other": "gray",
        }

        for lic in sorted(licenses_list, key=lambda x: x.spdx_id):
            cat_style = category_styles.get(lic.category, "white")
            table.add_row(
                lic.spdx_id,
                lic.name,
                Text(lic.category, style=cat_style),
                "[green]✓[/green]" if lic.is_osi_approved else "[red]✗[/red]",
                "[green]✓[/green]" if lic.is_copyleft else "[red]✗[/red]",
                "[green]✓[/green]" if lic.is_permissive else "[red]✗[/red]",
            )

        console.print(Panel(table, title=f"[bold]Supported Licenses ({len(licenses_list)})[/bold]", border_style="blue"))

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.group()
def policy() -> None:
    """Manage compliance policies."""
    pass


@policy.command("init")
@click.argument("path", type=click.Path(dir_okay=False), default="license_policy.yaml", required=False)
def policy_init(path: str) -> None:
    """Generate an example policy configuration file."""
    try:
        example_policy = """# License Compliance Policy Configuration
# This is an example configuration file. Modify it according to your needs.

# List of allowed licenses (SPDX IDs)
# If this list is not empty, only these licenses will be allowed
allowed_licenses:
  - MIT
  - Apache-2.0
  - BSD-3-Clause
  - BSD-2-Clause
  - Python-2.0

# List of licenses that require explicit approval
require_approval:
  - GPL-2.0-only
  - GPL-3.0-only
  - AGPL-3.0-only

# List of denied licenses
denied_licenses:
  - GPL-1.0-only

# Whether to check development dependencies
check_dev_dependencies: true

# License compatibility rules
# Defines which licenses are compatible with others
license_compatibility_rules:
  MIT:
    - Apache-2.0
    - BSD-3-Clause
    - BSD-2-Clause
  Apache-2.0:
    - MIT
    - BSD-3-Clause
    - BSD-2-Clause
"""

        if os.path.exists(path):
            if not click.confirm(f"File {path} already exists. Overwrite?"):
                console.print("[yellow]Operation cancelled.[/yellow]")
                return

        with open(path, "w", encoding="utf-8") as f:
            f.write(example_policy)

        console.print(f"[green]Example policy file created at:[/green] {path}")
        console.print("[yellow]Please review and modify according to your requirements.[/yellow]")

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


@cli.command()
@click.argument("project_path", type=click.Path(exists=True, file_okay=True, dir_okay=True))
@click.option("--include-dev/--no-include-dev", default=True, help="Include development dependencies")
def tree(project_path: str, include_dev: bool) -> None:
    """Display the dependency tree without checking compliance."""
    try:
        project_path = os.path.abspath(project_path)

        parser_info = _get_parser_for_project(project_path)
        if not parser_info:
            console.print("[red]Error:[/red] No supported project type found.")
            console.print("Supported formats: package.json (npm), pyproject.toml (poetry), go.mod (go), requirements.txt (pip)")
            sys.exit(1)

        parser, lock_file_path = parser_info
        packages = parser.parse(lock_file_path)
        if not packages:
            console.print("[yellow]Warning:[/yellow] No dependencies found.")
            sys.exit(0)

        dependency_tree = DependencyTree(packages)
        dependency_tree.build_tree()

        all_packages = dependency_tree.get_all_packages(include_dev=include_dev)

        console.print(f"[bold]Dependency Tree[/bold] - {len(all_packages)} packages")
        console.print()
        console.print(dependency_tree.print_tree(include_dev=include_dev))

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)


def _get_parser_for_project(project_path: str) -> Optional[Tuple[BaseParser, str]]:
    if os.path.isdir(project_path):
        candidates = [
            os.path.join(project_path, "package-lock.json"),
            os.path.join(project_path, "package.json"),
            os.path.join(project_path, "poetry.lock"),
            os.path.join(project_path, "pyproject.toml"),
            os.path.join(project_path, "go.sum"),
            os.path.join(project_path, "go.mod"),
            os.path.join(project_path, "requirements.txt"),
        ]
        for candidate in candidates:
            if os.path.exists(candidate):
                parser = BaseParser.get_parser_for_file(candidate)
                if parser:
                    return (parser, candidate)
    else:
        parser = BaseParser.get_parser_for_file(project_path)
        if parser:
            return (parser, project_path)

    return None


def _check_compatibility(
    results: List[ComplianceResult],
    engine: ComplianceEngine,
) -> List[ComplianceResult]:
    active_results = [r for r in results if r.status != "skipped" and r.license_info.spdx_id != "UNKNOWN"]
    if len(active_results) < 2:
        return results

    license_db = LicenseDatabase()
    compat_checker = LicenseCompatibilityChecker(license_db)

    unique_licenses = sorted(set(
        r.license_info.spdx_id for r in active_results
    ))

    conflict_map: Dict[str, List[str]] = {}
    for i, lic1 in enumerate(unique_licenses):
        for lic2 in unique_licenses[i + 1:]:
            if not compat_checker.can_combine(lic1, lic2):
                reason = compat_checker.explain_incompatibility(lic1, lic2)
                conflict_map.setdefault(lic1, []).append(f"{lic2}: {reason}")
                conflict_map.setdefault(lic2, []).append(f"{lic1}: {reason}")

    for result in results:
        if result.status == "skipped":
            continue
        spdx_id = result.license_info.spdx_id
        if spdx_id in conflict_map:
            result.compatible_with_project = False
            result.reason += f" | Conflicts: {'; '.join(conflict_map[spdx_id])}"
        else:
            result.compatible_with_project = True

    return results


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
