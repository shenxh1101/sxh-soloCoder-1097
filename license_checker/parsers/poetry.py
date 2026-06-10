from __future__ import annotations

import os
import toml
from typing import Dict, List, Any

from .base import BaseParser
from ..models import Package


class PoetryParser(BaseParser):
    def detect(self, file_path: str) -> bool:
        filename = os.path.basename(file_path)
        return filename == "poetry.lock"

    def parse(self, file_path: str) -> List[Package]:
        content = self._read_file(file_path)
        data = toml.loads(content)

        packages_data = data.get("package", [])
        package_map: Dict[str, Package] = {}
        result: List[Package] = []

        for pkg_info in packages_data:
            name = pkg_info.get("name", "")
            version = pkg_info.get("version", "")
            is_dev = pkg_info.get("category", "") == "dev"
            license = pkg_info.get("license")

            dependencies_info = pkg_info.get("dependencies", {})
            dependencies: List[Package] = []

            pkg = Package(
                name=name,
                version=version,
                license=license,
                is_dev=is_dev,
                dependencies=dependencies,
                path=file_path,
                package_manager=self._get_package_manager(),
            )

            package_map[name.lower()] = pkg
            result.append(pkg)

        for pkg_info in packages_data:
            name = pkg_info.get("name", "").lower()
            if name not in package_map:
                continue

            pkg = package_map[name]
            dependencies_info = pkg_info.get("dependencies", {})

            for dep_name, dep_info in dependencies_info.items():
                dep_name_lower = dep_name.lower()
                if dep_name_lower in package_map:
                    pkg.dependencies.append(package_map[dep_name_lower])

        return result
