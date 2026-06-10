from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional

import yaml

from .models import Package, LicenseInfo, ComplianceResult
from .license_db import LicenseDatabase


@dataclass
class CompliancePolicy:
    allowed_licenses: List[str] = field(default_factory=list)
    require_approval: List[str] = field(default_factory=list)
    denied_licenses: List[str] = field(default_factory=list)
    check_dev_dependencies: bool = True
    license_compatibility_rules: Dict[str, List[str]] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict) -> "CompliancePolicy":
        try:
            return cls(
                allowed_licenses=data.get("allowed_licenses", []),
                require_approval=data.get("require_approval", []),
                denied_licenses=data.get("denied_licenses", []),
                check_dev_dependencies=data.get("check_dev_dependencies", True),
                license_compatibility_rules=data.get(
                    "license_compatibility_rules", {}
                ),
            )
        except KeyError as e:
            raise ValueError(f"Missing required field in policy data: {e}") from e
        except TypeError as e:
            raise ValueError(f"Invalid type in policy data: {e}") from e


class ComplianceEngine:
    def __init__(self, policy: CompliancePolicy, license_db: LicenseDatabase):
        if not policy:
            raise ValueError("Compliance policy cannot be None")
        if not license_db:
            raise ValueError("License database cannot be None")

        self._policy = policy
        self._license_db = license_db

    def load_policy_from_yaml(self, yaml_path: str) -> None:
        if not yaml_path:
            raise ValueError("YAML path cannot be empty")

        if not os.path.exists(yaml_path):
            raise FileNotFoundError(f"Policy file not found: {yaml_path}")

        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)

            if not data:
                raise ValueError("Policy file is empty")

            if not isinstance(data, dict):
                raise ValueError(
                    "Invalid policy format: root element must be a dictionary"
                )

            self._policy = CompliancePolicy.from_dict(data)

        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in policy file: {e}") from e
        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(f"Failed to load policy from YAML: {e}") from e

    def check_package(self, package: Package) -> ComplianceResult:
        if not package:
            raise ValueError("Package cannot be None")

        try:
            if package.is_dev and not self._policy.check_dev_dependencies:
                license_info = self._get_license_info(package)
                return ComplianceResult(
                    package=package,
                    license_info=license_info,
                    status="skipped",
                    reason="Development dependencies are not checked per policy",
                    compatible_with_project=True,
                )

            license_info = self._get_license_info(package)
            status, reason = self.get_license_status(license_info.spdx_id)

            compatible = self._check_compatibility_with_project(license_info)

            return ComplianceResult(
                package=package,
                license_info=license_info,
                status=status,
                reason=reason,
                compatible_with_project=compatible,
            )

        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(
                f"Failed to check compliance for package {package.name}: {e}"
            ) from e

    def check_all_packages(
        self, packages: List[Package]
    ) -> List[ComplianceResult]:
        if not packages:
            return []

        try:
            results: List[ComplianceResult] = []
            for package in packages:
                try:
                    result = self.check_package(package)
                    results.append(result)
                except Exception as e:
                    license_info = LicenseInfo(
                        spdx_id="UNKNOWN",
                        name="Unknown License",
                        category="error",
                    )
                    results.append(
                        ComplianceResult(
                            package=package,
                            license_info=license_info,
                            status="error",
                            reason=f"Error checking package: {str(e)}",
                            compatible_with_project=False,
                        )
                    )
            return results

        except Exception as e:
            raise RuntimeError(
                f"Failed to check compliance for packages: {e}"
            ) from e

    def get_license_status(self, spdx_id: str) -> Tuple[str, str]:
        if not spdx_id:
            return ("unknown", "No SPDX license ID provided")

        try:
            spdx_id = spdx_id.strip()

            if spdx_id in self._policy.denied_licenses:
                return ("denied", f"License {spdx_id} is in the denied list")

            if spdx_id in self._policy.require_approval:
                return ("needs_approval", f"License {spdx_id} requires explicit approval")

            if self._policy.allowed_licenses:
                if spdx_id in self._policy.allowed_licenses:
                    return ("allowed", f"License {spdx_id} is in the allowed list")
                else:
                    return (
                        "not_allowed",
                        f"License {spdx_id} is not in the allowed list",
                    )

            if spdx_id not in self._license_db:
                return ("unknown", f"License {spdx_id} not found in license database")

            license_info = self._license_db.get_license(spdx_id)
            if license_info and license_info.is_osi_approved:
                return ("allowed", f"License {spdx_id} is OSI approved")

            return ("allowed", f"License {spdx_id} is not restricted by policy")

        except Exception as e:
            raise RuntimeError(
                f"Failed to get license status for {spdx_id}: {e}"
            ) from e

    def is_compatible(self, license1: str, license2: str) -> bool:
        if not license1 or not license2:
            return False

        try:
            license1 = license1.strip()
            license2 = license2.strip()

            if license1 == license2:
                return True

            rules = self._policy.license_compatibility_rules
            if license1 in rules and license2 in rules[license1]:
                return True

            if license2 in rules and license1 in rules[license2]:
                return True

            lic1_info = self._license_db.get_license(license1)
            lic2_info = self._license_db.get_license(license2)

            if lic1_info and lic2_info:
                if lic1_info.is_permissive and lic2_info.is_permissive:
                    return True

                if lic1_info.is_copyleft and lic2_info.is_copyleft:
                    return self._are_copyleft_compatible(license1, license2)

            return False

        except Exception as e:
            raise RuntimeError(
                f"Failed to check compatibility between {license1} and {license2}: {e}"
            ) from e

    def _get_license_info(self, package: Package) -> LicenseInfo:
        if package.license:
            license_info = self._license_db.get_license(package.license)
            if license_info:
                return license_info

        return LicenseInfo(
            spdx_id=package.license or "UNKNOWN",
            name=package.license or "Unknown License",
            category="unknown",
        )

    def _check_compatibility_with_project(self, license_info: LicenseInfo) -> bool:
        if not self._policy.allowed_licenses:
            return True
        return license_info.spdx_id in self._policy.allowed_licenses

    def _are_copyleft_compatible(self, lic1: str, lic2: str) -> bool:
        gpl_family = ["GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only", "GPL-3.0-or-later"]
        lgpl_family = ["LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later"]
        agpl_family = ["AGPL-3.0-only", "AGPL-3.0-or-later"]

        def get_family(lic: str) -> Optional[str]:
            if lic in gpl_family:
                return "gpl"
            if lic in lgpl_family:
                return "lgpl"
            if lic in agpl_family:
                return "agpl"
            return None

        family1 = get_family(lic1)
        family2 = get_family(lic2)

        if family1 and family2:
            if family1 == family2:
                return True
            if (family1 == "gpl" and family2 == "lgpl") or (
                family1 == "lgpl" and family2 == "gpl"
            ):
                return True

        return False
