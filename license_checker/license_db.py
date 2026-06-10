from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

import requests

from .models import LicenseInfo


class LicenseDatabase:
    def __init__(self, data_path: Optional[str] = None):
        self._licenses: Dict[str, LicenseInfo] = {}
        if data_path:
            self.load_from_json(data_path)
        else:
            default_path = os.path.join(
                os.path.dirname(__file__),
                "data",
                "spdx_licenses.json"
            )
            if os.path.exists(default_path):
                self.load_from_json(default_path)

    def load_from_json(self, path: str) -> None:
        if not os.path.exists(path):
            raise FileNotFoundError(f"License database file not found: {path}")
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in license database: {e}") from e

        licenses_data = data.get("licenses", [])
        self._licenses.clear()
        for lic_data in licenses_data:
            try:
                license_info = LicenseInfo(
                    spdx_id=lic_data["spdx_id"],
                    name=lic_data["name"],
                    is_osi_approved=lic_data.get("is_osi_approved", False),
                    is_fsf_libre=lic_data.get("is_fsf_libre", False),
                    is_copyleft=lic_data.get("is_copyleft", False),
                    is_permissive=lic_data.get("is_permissive", False),
                    category=lic_data.get("category", "other"),
                )
                self._licenses[license_info.spdx_id] = license_info
            except KeyError as e:
                raise ValueError(f"Missing required field in license data: {e}") from e

    def load_from_spdx_online(self) -> None:
        url = "https://spdx.org/licenses/licenses.json"
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to fetch SPDX license data: {e}") from e
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON from SPDX API: {e}") from e

        licenses_data = data.get("licenses", [])
        self._licenses.clear()
        for lic_data in licenses_data:
            try:
                license_info = LicenseInfo(
                    spdx_id=lic_data["licenseId"],
                    name=lic_data["name"],
                    is_osi_approved=lic_data.get("isOsiApproved", False),
                    is_fsf_libre=lic_data.get("isFsfLibre", False),
                    is_copyleft=False,
                    is_permissive=False,
                    category="other",
                )
                self._licenses[license_info.spdx_id] = license_info
            except KeyError as e:
                raise ValueError(f"Missing required field in SPDX license data: {e}") from e

    def get_license(self, spdx_id: str) -> Optional[LicenseInfo]:
        if not spdx_id:
            return None
        return self._licenses.get(spdx_id.strip())

    def search_license(self, name: str) -> List[LicenseInfo]:
        if not name:
            return []
        name_lower = name.strip().lower()
        results: List[LicenseInfo] = []
        for lic in self._licenses.values():
            if name_lower in lic.spdx_id.lower() or name_lower in lic.name.lower():
                results.append(lic)
        return results

    def get_all_licenses(self) -> List[LicenseInfo]:
        return list(self._licenses.values())

    def get_licenses_by_category(self, category: str) -> List[LicenseInfo]:
        if not category:
            return []
        category_lower = category.strip().lower()
        return [
            lic for lic in self._licenses.values()
            if lic.category.lower() == category_lower
        ]

    def __len__(self) -> int:
        return len(self._licenses)

    def __contains__(self, spdx_id: str) -> bool:
        return spdx_id in self._licenses
