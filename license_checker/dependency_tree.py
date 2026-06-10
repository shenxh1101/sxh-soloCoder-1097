from __future__ import annotations

from typing import List, Optional, Set, Dict, Any

from .models import Package


def flatten_dependencies(package: Package, visited: Optional[Set[str]] = None) -> List[Package]:
    if visited is None:
        visited = set()

    package_key = f"{package.name}@{package.version}"
    if package_key in visited:
        return []

    visited.add(package_key)
    result = [package]

    for dep in package.dependencies:
        result.extend(flatten_dependencies(dep, visited))

    return result


class DependencyTree:
    def __init__(self, packages: List[Package]):
        if not packages:
            raise ValueError("Packages list cannot be empty")

        self._original_packages = packages
        self._roots: List[Package] = []
        self._all_packages: List[Package] = []
        self._package_index: Dict[str, Package] = {}

    def build_tree(self) -> List[Package]:
        try:
            self._package_index.clear()
            for pkg in self._original_packages:
                key = f"{pkg.name}@{pkg.version}"
                self._package_index[key] = pkg

            child_keys: Set[str] = set()
            for pkg in self._original_packages:
                for dep in pkg.dependencies:
                    dep_key = f"{dep.name}@{dep.version}"
                    child_keys.add(dep_key)

            self._roots = []
            for pkg in self._original_packages:
                pkg_key = f"{pkg.name}@{pkg.version}"
                if pkg_key not in child_keys:
                    self._roots.append(pkg)

            self._all_packages = self.get_all_packages(include_dev=True)
            return self._roots

        except Exception as e:
            raise RuntimeError(f"Failed to build dependency tree: {e}") from e

    def get_all_packages(self, include_dev: bool = True) -> List[Package]:
        try:
            result: List[Package] = []
            visited: Set[str] = set()

            for root in self._roots:
                for pkg in flatten_dependencies(root, visited):
                    if include_dev or not pkg.is_dev:
                        result.append(pkg)

            return result

        except Exception as e:
            raise RuntimeError(f"Failed to get all packages: {e}") from e

    def get_transitive_dependencies(self, package_name: str) -> List[Package]:
        try:
            target_package = self._find_package(package_name)
            if not target_package:
                raise ValueError(f"Package not found: {package_name}")

            return flatten_dependencies(target_package)[1:]

        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(
                f"Failed to get transitive dependencies for {package_name}: {e}"
            ) from e

    def get_dependency_chain(self, package_name: str) -> List[Package]:
        try:
            for root in self._roots:
                chain = self._find_chain(root, package_name, [])
                if chain:
                    return chain

            raise ValueError(f"Package not found in dependency tree: {package_name}")

        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(
                f"Failed to get dependency chain for {package_name}: {e}"
            ) from e

    def _find_chain(
        self, current: Package, target_name: str, path: List[Package]
    ) -> Optional[List[Package]]:
        current_path = path + [current]

        if current.name == target_name:
            return current_path

        for dep in current.dependencies:
            result = self._find_chain(dep, target_name, current_path)
            if result:
                return result

        return None

    def _find_package(self, package_name: str) -> Optional[Package]:
        for pkg in self._all_packages:
            if pkg.name == package_name:
                return pkg
        return None

    def print_tree(self, indent: int = 2) -> str:
        try:
            lines: List[str] = []

            def print_node(pkg: Package, level: int, is_last: bool, prefix: str = ""):
                connector = "└── " if is_last else "├── "
                dev_marker = " [dev]" if pkg.is_dev else ""
                license_info = f" ({pkg.license})" if pkg.license else ""
                lines.append(
                    f"{prefix}{connector}{pkg.name}@{pkg.version}{license_info}{dev_marker}"
                )

                new_prefix = prefix + ("    " if is_last else "│   ")
                deps = pkg.dependencies
                for i, dep in enumerate(deps):
                    print_node(dep, level + 1, i == len(deps) - 1, new_prefix)

            for i, root in enumerate(self._roots):
                print_node(root, 0, i == len(self._roots) - 1)

            return "\n".join(lines)

        except Exception as e:
            raise RuntimeError(f"Failed to print dependency tree: {e}") from e

    def to_dict(self) -> Dict[str, Any]:
        try:
            return {
                "roots": [root.to_dict() for root in self._roots],
                "all_packages": [pkg.to_dict() for pkg in self._all_packages],
                "total_count": len(self._all_packages),
                "root_count": len(self._roots),
            }

        except Exception as e:
            raise RuntimeError(f"Failed to convert dependency tree to dict: {e}") from e
