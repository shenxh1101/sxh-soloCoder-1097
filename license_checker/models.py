from __future__ import annotations

from typing import List, Optional, Dict, Any


class Package:
    def __init__(
        self,
        name: str,
        version: str,
        license: Optional[str] = None,
        is_dev: bool = False,
        dependencies: Optional[List[Package]] = None,
        path: str = "",
        package_manager: str = "",
    ):
        self.name = name
        self.version = version
        self.license = license
        self.is_dev = is_dev
        self.dependencies = dependencies or []
        self.path = path
        self.package_manager = package_manager

    def __repr__(self) -> str:
        return (
            f"Package(name={self.name!r}, version={self.version!r}, "
            f"license={self.license!r}, is_dev={self.is_dev!r}, "
            f"dependencies={self.dependencies!r}, path={self.path!r}, "
            f"package_manager={self.package_manager!r})"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "license": self.license,
            "is_dev": self.is_dev,
            "dependencies": [dep.to_dict() for dep in self.dependencies],
            "path": self.path,
            "package_manager": self.package_manager,
        }


class LicenseInfo:
    def __init__(
        self,
        spdx_id: str,
        name: str,
        is_osi_approved: bool = False,
        is_fsf_libre: bool = False,
        is_copyleft: bool = False,
        is_permissive: bool = False,
        category: str = "",
    ):
        self.spdx_id = spdx_id
        self.name = name
        self.is_osi_approved = is_osi_approved
        self.is_fsf_libre = is_fsf_libre
        self.is_copyleft = is_copyleft
        self.is_permissive = is_permissive
        self.category = category

    def __repr__(self) -> str:
        return (
            f"LicenseInfo(spdx_id={self.spdx_id!r}, name={self.name!r}, "
            f"is_osi_approved={self.is_osi_approved!r}, "
            f"is_fsf_libre={self.is_fsf_libre!r}, "
            f"is_copyleft={self.is_copyleft!r}, "
            f"is_permissive={self.is_permissive!r}, category={self.category!r})"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "spdx_id": self.spdx_id,
            "name": self.name,
            "is_osi_approved": self.is_osi_approved,
            "is_fsf_libre": self.is_fsf_libre,
            "is_copyleft": self.is_copyleft,
            "is_permissive": self.is_permissive,
            "category": self.category,
        }


class ComplianceResult:
    def __init__(
        self,
        package: Package,
        license_info: LicenseInfo,
        status: str,
        reason: str = "",
        compatible_with_project: bool = False,
    ):
        self.package = package
        self.license_info = license_info
        self.status = status
        self.reason = reason
        self.compatible_with_project = compatible_with_project

    def __repr__(self) -> str:
        return (
            f"ComplianceResult(package={self.package!r}, "
            f"license_info={self.license_info!r}, status={self.status!r}, "
            f"reason={self.reason!r}, "
            f"compatible_with_project={self.compatible_with_project!r})"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "package": self.package.to_dict(),
            "license_info": self.license_info.to_dict(),
            "status": self.status,
            "reason": self.reason,
            "compatible_with_project": self.compatible_with_project,
        }
