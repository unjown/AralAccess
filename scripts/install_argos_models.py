"""Install Argos Translate language packages (en<->tl) and record sizes per the download policy.

Requires internet access. Usage: backend\\.venv\\Scripts\\python.exe scripts\\install_argos_models.py
"""
import os
import time

import argostranslate.package
from argostranslate import package

WANTED_PAIRS = [("en", "tl"), ("tl", "en")]


def describe(pkg) -> str:
    return f"{getattr(pkg, 'name', '?')} v{getattr(pkg, 'version', '?')}"


def main() -> None:
    package.update_package_index()
    available = package.get_available_packages()
    related = [p for p in available if "tl" in (p.from_code, p.to_code) or "fil" in (p.from_code, p.to_code)]
    print(f"tagalog_related_packages={len(related)}")
    for pkg in related:
        print(f"  {pkg.from_code}->{pkg.to_code} {describe(pkg)}")
    for from_code, to_code in WANTED_PAIRS:
        matches = [p for p in available if p.from_code == from_code and p.to_code == to_code]
        if not matches:
            print(f"{from_code}->{to_code}: NO PACKAGE FOUND")
            continue
        pkg = matches[0]
        start = time.perf_counter()
        path = pkg.download()
        size_mb = os.path.getsize(path) / 1e6
        package.install_from_path(path)
        elapsed = time.perf_counter() - start
        print(f"{from_code}->{to_code}: installed {describe(pkg)} size={size_mb:.1f}MB download_install_seconds={elapsed:.1f}")


if __name__ == "__main__":
    main()