from __future__ import annotations

import re
import urllib.parse
from typing import Dict, Optional

import requests

from .license_db import LicenseDatabase


def normalize_license_name(name: str) -> str:
    if not name:
        return ""
    normalized = name.strip().lower()
    normalized = re.sub(r'[^\w\s-]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized)
    normalized = normalized.strip()
    return normalized


class LicenseFetcher:
    def __init__(self, db: Optional[LicenseDatabase] = None):
        self._db = db or LicenseDatabase()

    def fetch_from_npm(self, package_name: str, version: Optional[str] = None) -> Optional[str]:
        if not package_name:
            raise ValueError("Package name is required")

        encoded_package = urllib.parse.quote(package_name)
        if version:
            encoded_version = urllib.parse.quote(version)
            url = f"https://registry.npmjs.org/{encoded_package}/{encoded_version}"
        else:
            url = f"https://registry.npmjs.org/{encoded_package}"

        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to fetch npm package info: {e}") from e
        except ValueError as e:
            raise ValueError(f"Invalid JSON from npm registry: {e}") from e

        license_field = data.get("license")
        if not license_field:
            return None

        if isinstance(license_field, str):
            return self.guess_license_from_name(license_field)
        elif isinstance(license_field, dict):
            license_type = license_field.get("type", "")
            return self.guess_license_from_name(license_type)

        return None

    def fetch_from_pypi(self, package_name: str, version: Optional[str] = None) -> Optional[str]:
        if not package_name:
            raise ValueError("Package name is required")

        encoded_package = urllib.parse.quote(package_name)
        if version:
            encoded_version = urllib.parse.quote(version)
            url = f"https://pypi.org/pypi/{encoded_package}/{encoded_version}/json"
        else:
            url = f"https://pypi.org/pypi/{encoded_package}/json"

        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to fetch PyPI package info: {e}") from e
        except ValueError as e:
            raise ValueError(f"Invalid JSON from PyPI: {e}") from e

        info = data.get("info", {})
        license_field = info.get("license")

        if not license_field:
            classifiers = info.get("classifiers", [])
            for classifier in classifiers:
                if classifier.startswith("License ::"):
                    parts = classifier.split(" :: ")
                    if len(parts) >= 3:
                        license_name = parts[-1]
                        return self.guess_license_from_name(license_name)
            return None

        return self.guess_license_from_name(license_field)

    def fetch_from_github(self, repo_url: str) -> Optional[str]:
        if not repo_url:
            raise ValueError("Repository URL is required")

        repo_path = self._parse_github_url(repo_url)
        if not repo_path:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")

        api_url = f"https://api.github.com/repos/{repo_path}/license"

        try:
            response = requests.get(api_url, timeout=30)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to fetch GitHub license info: {e}") from e
        except ValueError as e:
            raise ValueError(f"Invalid JSON from GitHub API: {e}") from e

        license_data = data.get("license", {})
        spdx_id = license_data.get("spdx_id")
        if spdx_id:
            return spdx_id

        license_name = license_data.get("name", "")
        return self.guess_license_from_name(license_name)

    def guess_license_from_name(self, license_name: str) -> Optional[str]:
        if not license_name:
            return None

        direct_match = self._db.get_license(license_name.strip())
        if direct_match:
            return direct_match.spdx_id

        normalized = normalize_license_name(license_name)
        if not normalized:
            return None

        alias_map = self._get_alias_map()
        if normalized in alias_map:
            return alias_map[normalized]

        search_results = self._db.search_license(license_name)
        if search_results:
            return search_results[0].spdx_id

        for lic in self._db.get_all_licenses():
            if normalized in normalize_license_name(lic.name):
                return lic.spdx_id
            if normalized in normalize_license_name(lic.spdx_id):
                return lic.spdx_id

        return None

    def _parse_github_url(self, url: str) -> Optional[str]:
        patterns = [
            r'^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$',
            r'^git@github\.com:([^/]+)/([^/]+?)(?:\.git)?/?$',
            r'^github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$',
        ]

        for pattern in patterns:
            match = re.match(pattern, url.strip())
            if match:
                owner = match.group(1)
                repo = match.group(2)
                return f"{owner}/{repo}"

        return None

    def fetch_license(self, package_name: str, package_manager: str, version: Optional[str] = None) -> Optional[str]:
        if package_manager == "npm":
            return self.fetch_from_npm(package_name, version)
        elif package_manager == "pip" or package_manager == "poetry":
            return self.fetch_from_pypi(package_name, version)
        return None

    def _get_alias_map(self) -> Dict[str, str]:
        return {
            "mit license": "MIT",
            "mit": "MIT",
            "the mit license": "MIT",
            "apache license 20": "Apache-2.0",
            "apache 20": "Apache-2.0",
            "apache license version 20": "Apache-2.0",
            "apache software license 20": "Apache-2.0",
            "gnu general public license v20": "GPL-2.0",
            "gnu general public license v2": "GPL-2.0",
            "gpl 20": "GPL-2.0",
            "gplv2": "GPL-2.0",
            "gnu general public license v30": "GPL-3.0",
            "gnu general public license v3": "GPL-3.0",
            "gpl 30": "GPL-3.0",
            "gplv3": "GPL-3.0",
            "gnu lesser general public license v21": "LGPL-2.1",
            "gnu lesser general public license v21 only": "LGPL-2.1-only",
            "lgpl 21": "LGPL-2.1",
            "lgplv21": "LGPL-2.1",
            "gnu lesser general public license v30": "LGPL-3.0",
            "lgpl 30": "LGPL-3.0",
            "lgplv3": "LGPL-3.0",
            "gnu affero general public license v30": "AGPL-3.0",
            "agpl 30": "AGPL-3.0",
            "agplv3": "AGPL-3.0",
            "mozilla public license 20": "MPL-2.0",
            "mpl 20": "MPL-2.0",
            "eclipse public license 20": "EPL-2.0",
            "epl 20": "EPL-2.0",
            "bsd 2clause license": "BSD-2-Clause",
            "bsd 2 clause": "BSD-2-Clause",
            "bsd2": "BSD-2-Clause",
            "bsd 3clause license": "BSD-3-Clause",
            "bsd 3 clause": "BSD-3-Clause",
            "bsd3": "BSD-3-Clause",
            "bsd license": "BSD-3-Clause",
            "isc license": "ISC",
            "python software foundation license": "Python-2.0",
            "python license 20": "Python-2.0",
            "zlib libpng license": "Zlib",
            "boost software license": "BSL-1.0",
            "the unlicense": "Unlicense",
            "unlicense": "Unlicense",
            "creative commons zero v10 universal": "CC0-1.0",
            "cc0 10": "CC0-1.0",
            "cc0": "CC0-1.0",
            "creative commons attribution 40": "CC-BY-4.0",
            "cc by 40": "CC-BY-4.0",
            "creative commons attribution share alike 40": "CC-BY-SA-4.0",
            "cc by sa 40": "CC-BY-SA-4.0",
            "sil open font license 11": "OFL-1.1",
            "ofl 11": "OFL-1.1",
            "proprietary": "PROPRIETARY",
            "commercial": "COMMERCIAL",
            "all rights reserved": "UNLICENSED",
            "unlicensed": "UNLICENSED",
            "do what the fck you want to public license": "WTFPL",
            "wtfpl": "WTFPL",
            "beerware license": "Beerware",
            "postgresql license": "PostgreSQL",
            "x11 license": "X11",
            "ncsa license": "NCSA",
            "openssl license": "OpenSSL",
            "artistic license 20": "Artistic-2.0",
            "php license 301": "PHP-3.01",
            "ruby license": "Ruby",
            "lua license": "Lua",
            "json license": "JSON",
            "common development and distribution license 10": "CDDL-1.0",
            "cddl 10": "CDDL-1.0",
            "common development and distribution license 11": "CDDL-1.1",
            "cddl 11": "CDDL-1.1",
            "common public license 10": "CPL-1.0",
            "cpl 10": "CPL-1.0",
            "eclipse public license 10": "EPL-1.0",
            "epl 10": "EPL-1.0",
            "mozilla public license 11": "MPL-1.1",
            "mpl 11": "MPL-1.1",
        }
