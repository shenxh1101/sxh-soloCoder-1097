from __future__ import annotations

import os
import re
from typing import List, Optional

from .base import BaseParser
from ..models import Package


class PipParser(BaseParser):
    def detect(self, file_path: str) -> bool:
        filename = os.path.basename(file_path)
        if filename == "requirements.txt":
            return True
        return bool(re.match(r"^requirements-.+\.txt$", filename))

    def parse(self, file_path: str) -> List[Package]:
        content = self._read_file(file_path)
        lines = content.strip().split("\n")

        result: List[Package] = []

        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            parsed = self._parse_line(line)
            if not parsed:
                continue

            name, version = parsed
            pkg = Package(
                name=name,
                version=version,
                license=None,
                is_dev=False,
                dependencies=[],
                path=file_path,
                package_manager=self._get_package_manager(),
            )
            result.append(pkg)

        return result

    def _parse_line(self, line: str) -> Optional[tuple]:
        if "#" in line:
            line = line.split("#")[0].strip()

        if not line:
            return None

        match = re.match(r"^([a-zA-Z0-9_.-]+)\s*([<>=!~].*)?$", line)
        if not match:
            return None

        name = match.group(1)
        version_spec = match.group(2) or ""

        version = self._extract_version(version_spec)

        return name, version

    def _extract_version(self, version_spec: str) -> str:
        if not version_spec:
            return ""

        exact_match = re.search(r"==\s*([0-9][0-9a-zA-Z.*+!-]*)", version_spec)
        if exact_match:
            return exact_match.group(1)

        return version_spec.strip()
