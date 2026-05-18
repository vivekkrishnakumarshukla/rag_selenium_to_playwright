from __future__ import annotations

import logging
import shutil
from pathlib import Path

from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from .config import Settings
from .fallback import fallback_page_or_helper, fallback_test
from .java_analyzer import analyze_java
from .llm.prompts import SYSTEM_PROMPT, build_conversion_prompt
from .llm.providers import LLMClient
from .mapping import build_mapping, target_for_source, write_mapping_csv
from .models import MappingRow, SourceFile
from .rag.index import RagIndex
from .scanner import scan_project, test_folders, write_structure_report
from .writer import append_event, copy_resource, render_templates, write_summary, write_ts_file

log = logging.getLogger("spw.migrator")


class MigrationAgent:
    def __init__(self, selenium_root: Path, target_root: Path, workspace: Path, settings: Settings):
        self.selenium_root = selenium_root
        self.target_root = target_root
        self.workspace = workspace
        self.settings = settings
        self.llm = LLMClient(settings)
        self.rows: list[MappingRow] = []

    def analyze(self) -> list[SourceFile]:
        log.info("Scanning Selenium project: %s", self.selenium_root)
        files = scan_project(self.selenium_root)
        write_structure_report(files, self.workspace)
        self.rows = build_mapping(files)
        write_mapping_csv(self.rows, self.workspace)
        log.info("Found %d migratable files. Reports written under %s", len(files), self.workspace / "reports")
        return files

    def build_index(self, files: list[SourceFile]) -> RagIndex:
        log.info("Building local RAG index over Java/resources/pom/test files...")
        index = RagIndex.build(files, self.settings)
        index.save(self.workspace)
        log.info("RAG index created with %d chunks", len(index.chunks))
        return index

    def create_target(self) -> None:
        log.info("Creating Playwright TypeScript target framework: %s", self.target_root)
        self.target_root.mkdir(parents=True, exist_ok=True)
        render_templates(self.target_root, project_name=self.target_root.name)
        log.info("Target Playwright framework shell created")

    def _convert_java_file(self, source: SourceFile, index: RagIndex, mode: str) -> tuple[str, bool, str, str]:
        summary = analyze_java(source.path)
        source_code = source.path.read_text(encoding="utf-8", errors="ignore")
        mapping = target_for_source(source)
        query = f"{source.relative_path} {source.class_name or ''} {' '.join(summary.imports)} {' '.join(summary.methods)} {mode}"
        chunks = index.search(query, top_k=self.settings.max_context_chunks, max_chars=self.settings.max_context_chars)
        prompt = build_conversion_prompt(
            source_path=source.relative_path,
            target_path=mapping.target_path,
            source_code=source_code,
            java_summary=summary,
            chunks=chunks,
            mode=mode,
        )
        result = self.llm.generate(SYSTEM_PROMPT, prompt)
        if result.used_llm and result.text.strip():
            code = _strip_markdown_fence(result.text)
            return code, True, result.provider, result.model
        if source.kind == "test":
            return fallback_test(summary, source.relative_path), False, result.provider, result.model
        return fallback_page_or_helper(summary, source.relative_path), False, result.provider, result.model

    def migrate_main(self, files: list[SourceFile] | None = None, index: RagIndex | None = None) -> list[MappingRow]:
        files = files or self.analyze()
        index = index or self.build_index(files)
        main_files = [f for f in files if f.kind in {"page", "api", "ui_base", "main_resource", "pom"}]
        rows = []
        log.info("Migrating Selenium src/main first (%d files/resources)...", len(main_files))
        with Progress(SpinnerColumn(), TextColumn("{task.description}"), BarColumn(), TimeElapsedColumn()) as progress:
            task = progress.add_task("Migrating src/main", total=len(main_files))
            for f in main_files:
                mapping = target_for_source(f)
                try:
                    progress.update(task, description=f"Migrating {f.relative_path}")
                    target = self.target_root / mapping.target_path
                    if f.kind == "main_resource":
                        copy_resource(f.path, target)
                        mapping.status = "migrated"
                        mapping.notes = "resource copied"
                    elif f.kind == "pom":
                        copy_resource(f.path, target)
                        mapping.status = "migrated"
                        mapping.notes = "original pom copied for traceability"
                    else:
                        code, used_llm, provider, model = self._convert_java_file(f, index, "src-main")
                        write_ts_file(target, code)
                        mapping.status = "migrated"
                        mapping.notes = f"{'LLM' if used_llm else 'fallback'} via {provider}:{model}"
                    append_event(self.workspace, {"source": mapping.source_path, "target": mapping.target_path, "status": mapping.status, "notes": mapping.notes})
                except Exception as exc:
                    log.exception("Failed to migrate %s", f.relative_path)
                    mapping.status = "failed"
                    mapping.notes = str(exc)
                rows.append(mapping)
                progress.advance(task)
        write_mapping_csv(rows, self.workspace)
        write_summary(self.workspace, rows)
        return rows

    def migrate_tests(self, folder: str, files: list[SourceFile] | None = None, index: RagIndex | None = None) -> list[MappingRow]:
        files = files or self.analyze()
        index = index or self.build_index(files)
        available = test_folders(files)
        if folder.upper() == "ALL":
            selected = [f for f in files if f.kind == "test"]
            log.info("Migrating ALL test folders: %s", ", ".join(available))
        else:
            selected = [f for f in files if f.kind == "test" and (f.folder or "").lower() == folder.lower()]
            if not selected:
                raise ValueError(f"Test folder '{folder}' not found. Available folders: {available}")
            log.info("Migrating test folder '%s' with %d Java test files", folder, len(selected))

        rows = []
        with Progress(SpinnerColumn(), TextColumn("{task.description}"), BarColumn(), TimeElapsedColumn()) as progress:
            task = progress.add_task("Migrating tests", total=len(selected))
            for f in selected:
                mapping = target_for_source(f)
                try:
                    progress.update(task, description=f"Migrating {f.relative_path}")
                    code, used_llm, provider, model = self._convert_java_file(f, index, "test-folder")
                    write_ts_file(self.target_root / mapping.target_path, code)
                    mapping.status = "migrated"
                    mapping.notes = f"{'LLM' if used_llm else 'fallback'} via {provider}:{model}"
                    append_event(self.workspace, {"source": mapping.source_path, "target": mapping.target_path, "status": mapping.status, "notes": mapping.notes})
                except Exception as exc:
                    log.exception("Failed to migrate %s", f.relative_path)
                    mapping.status = "failed"
                    mapping.notes = str(exc)
                rows.append(mapping)
                progress.advance(task)
        write_mapping_csv(rows, self.workspace)
        write_summary(self.workspace, rows)
        return rows

    def copy_test_resources(self, files: list[SourceFile]) -> list[MappingRow]:
        selected = [f for f in files if f.kind == "test_resource"]
        rows = []
        for f in selected:
            mapping = target_for_source(f)
            try:
                copy_resource(f.path, self.target_root / mapping.target_path)
                mapping.status = "migrated"
                mapping.notes = "test resource copied"
            except Exception as exc:
                mapping.status = "failed"
                mapping.notes = str(exc)
            rows.append(mapping)
        return rows


def _strip_markdown_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return text
