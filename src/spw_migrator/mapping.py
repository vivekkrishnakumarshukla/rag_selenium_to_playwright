from __future__ import annotations

import csv
from pathlib import Path

from .models import MappingRow, SourceFile


def _strip_main_package(rel: str) -> str:
    for marker in ("/com/rentacenter/racpad/", "/com.rentacenter.racpad/"):
        if marker in rel:
            return rel.split(marker, 1)[1]
    return rel.replace("src/main/java/", "")


def _strip_test_package(rel: str) -> str:
    for marker in ("/com/rentacenter/racpad/tests/", "/com.rentacenter.racpad.tests/"):
        if marker in rel:
            return rel.split(marker, 1)[1]
    return rel.replace("src/test/java/", "")


def target_for_source(source: SourceFile) -> MappingRow:
    rel = source.relative_path.replace("\\", "/")
    target = rel
    target_kind = "other"

    if source.kind == "page":
        target = f"src/{_strip_main_package(rel)}".replace(".java", ".ts")
        # src/pages/LoginPage.ts
        target_kind = "page"
    elif source.kind == "api":
        target = f"src/{_strip_main_package(rel)}".replace(".java", ".ts")
        target_kind = "api"
    elif source.kind == "ui_base":
        target = f"src/{_strip_main_package(rel)}".replace(".java", ".ts")
        target_kind = "ui_base"
    elif source.kind == "main_resource":
        target = rel.replace("src/main/resources/", "resources/")
        target_kind = "resource"
    elif source.kind == "test_resource":
        target = rel.replace("src/test/resources/", "test-resources/")
        target_kind = "resource"
    elif source.kind == "test":
        tail = _strip_test_package(rel)
        target = f"tests/{tail}".replace(".java", ".spec.ts")
        target_kind = "test"
    elif source.kind == "pom":
        target = "reports/original-pom.xml"
        target_kind = "config"

    return MappingRow(
        source_path=rel,
        target_path=target,
        source_kind=source.kind,
        target_kind=target_kind,
    )


def build_mapping(files: list[SourceFile]) -> list[MappingRow]:
    return [target_for_source(f) for f in files]


def write_mapping_csv(rows: list[MappingRow], workspace: Path) -> Path:
    reports = workspace / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    out = reports / "file_mapping.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["source_path", "target_path", "source_kind", "target_kind", "status", "notes"])
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_dict())
    return out
