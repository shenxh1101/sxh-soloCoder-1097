from __future__ import annotations

import json
import os
from typing import Dict, List, Any

from .base import BaseParser
from ..models import Package


class NpmParser(BaseParser):
    def detect(self, file_path: str) -> bool:
        filename = os.path.basename(file_path)
        return filename == "package-lock.json"

    def parse(self, file_path: str) -> List[Package]:
        content = self._read_file(file_path)
        data = json.loads(content)

        lockfile_version = data.get("lockfileVersion", 1)

        if lockfile_version >= 2:
            return self._parse_v2_v3(data, file_path)
        else:
            return self._parse_v1(data, file_path)

    def _parse_v2_v3(self, data: Dict[str, Any], file_path: str) -> List[Package]:
        packages = data.get("packages", {})
        result: List[Package] = []
        package_map: Dict[str, Package] = {}

        for path, pkg_info in packages.items():
            if not path:
                continue

            name = pkg_info.get("name") or os.path.basename(path)
            version = pkg_info.get("version", "")
            is_dev = pkg_info.get("dev", False)
            license = pkg_info.get("license")

            deps_info = pkg_info.get("dependencies", {})
            dependencies: List[Package] = []

            pkg = Package(
                name=name,
                version=version,
                license=license,
                is_dev=is_dev,
                dependencies=dependencies,
                path=path,
                package_manager=self._get_package_manager(),
            )

            package_map[path] = pkg
            result.append(pkg)

        for path, pkg_info in packages.items():
            if not path or path not in package_map:
                continue

            deps_info = pkg_info.get("dependencies", {})
            pkg = package_map[path]

            for dep_name, dep_version in deps_info.items():
                dep_key = f"node_modules/{dep_name}"
                if dep_key in package_map:
                    pkg.dependencies.append(package_map[dep_key])

        return result

    def _parse_v1(self, data: Dict[str, Any], file_path: str) -> List[Package]:
        deps = data.get("dependencies", {})
        result: List[Package] = []

        def parse_dep(name: str, dep_info: Dict[str, Any]) -> Package:
            version = dep_info.get("version", "")
            is_dev = dep_info.get("dev", False)
            license = dep_info.get("license")
            nested_deps = dep_info.get("dependencies", {})

            dependencies: List[Package] = []
            for nested_name, nested_info in nested_deps.items():
                dependencies.append(parse_dep(nested_name, nested_info))

            return Package(
                name=name,
                version=version,
                license=license,
                is_dev=is_dev,
                dependencies=dependencies,
                path=f"node_modules/{name}",
                package_manager=self._get_package_manager(),
            )

        for name, dep_info in deps.items():
            result.append(parse_dep(name, dep_info))

        return result
