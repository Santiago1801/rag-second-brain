"""AST-based architectural boundary tests enforcing Hexagonal & Clean Architecture."""

from __future__ import annotations

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "rag_brain"

FORBIDDEN_DOMAIN_TOP_LEVEL = {
    "fastapi",
    "sqlalchemy",
    "psycopg",
    "pgvector",
    "openai",
    "fitz",
    "pymupdf",
    "docx",
    "pydantic",
    "pydantic_settings",
    "os",
    "dotenv",
    "langchain",
    "llama_index",
}

FORBIDDEN_GLOBAL_RAG_FRAMEWORKS = {"langchain", "llama_index"}


def _collect_imports(file_path: Path) -> set[str]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    return imports


def _python_files(directory: Path) -> list[Path]:
    return sorted(directory.rglob("*.py"))


def test_domain_has_zero_infrastructure_or_framework_imports() -> None:
    domain_dir = SRC_ROOT / "domain"
    files = _python_files(domain_dir)
    assert files, "Expected at least one Python file under domain/"

    violations: list[str] = []
    for file_path in files:
        for imported in _collect_imports(file_path):
            top_level = imported.split(".")[0]
            if top_level in FORBIDDEN_DOMAIN_TOP_LEVEL:
                violations.append(f"{file_path.relative_to(SRC_ROOT)} imports '{imported}'")
            if imported.startswith(
                ("rag_brain.application", "rag_brain.infrastructure", "rag_brain.presentation")
            ):
                rel = file_path.relative_to(SRC_ROOT)
                violations.append(f"{rel} imports outer layer '{imported}'")

    assert not violations, "Domain purity violations detected:\n" + "\n".join(violations)


def test_application_does_not_import_infrastructure_or_presentation() -> None:
    app_dir = SRC_ROOT / "application"
    files = _python_files(app_dir)
    assert files, "Expected at least one Python file under application/"

    violations: list[str] = []
    for file_path in files:
        for imported in _collect_imports(file_path):
            if imported.startswith(("rag_brain.infrastructure", "rag_brain.presentation")):
                violations.append(f"{file_path.relative_to(SRC_ROOT)} imports '{imported}'")
            top_level = imported.split(".")[0]
            if top_level in {"fastapi", "sqlalchemy", "psycopg", "openai", "pydantic_settings"}:
                rel = file_path.relative_to(SRC_ROOT)
                violations.append(f"{rel} imports framework '{imported}'")

    assert not violations, "Application boundary violations detected:\n" + "\n".join(violations)


def test_no_forbidden_rag_frameworks_anywhere_in_backend() -> None:
    violations: list[str] = []
    for file_path in _python_files(SRC_ROOT):
        for imported in _collect_imports(file_path):
            top_level = imported.split(".")[0]
            if top_level in FORBIDDEN_GLOBAL_RAG_FRAMEWORKS:
                violations.append(f"{file_path.relative_to(SRC_ROOT)} imports '{imported}'")

    assert not violations, "Prohibited RAG framework imported:\n" + "\n".join(violations)


def test_alembic_revision_ids_fit_varchar_32() -> None:
    versions_dir = Path(__file__).resolve().parents[2] / "alembic" / "versions"
    files = _python_files(versions_dir)
    assert files, "Expected at least one Alembic migration"

    violations: list[str] = []
    for file_path in files:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
        for node in tree.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.target.id == "revision" and isinstance(node.value, ast.Constant):
                    rev = str(node.value.value)
                    if len(rev) > 32:
                        violations.append(f"{file_path.name}: '{rev}' ({len(rev)} chars > 32)")

    assert not violations, "Alembic revision IDs exceed VARCHAR(32):\n" + "\n".join(violations)
