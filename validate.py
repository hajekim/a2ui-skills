#!/usr/bin/env python3
"""Validates the a2ui skill package structure and content."""
import sys
from pathlib import Path

BASE = Path(__file__).parent
REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "sections/01-development.md",
    "sections/02-local-env.md",
    "sections/03-ge-register.md",
    "sections/04-gotchas.md",
]
PLACEHOLDERS = ["TBD", "TODO", "implement later", "fill in details"]
FRONTMATTER_REQUIRED = ["name: a2ui", "description:"]

errors = []

# Check all required files exist
for f in REQUIRED_FILES:
    if not (BASE / f).exists():
        errors.append(f"MISSING: {f}")

# Check SKILL.md frontmatter
skill_md = BASE / "SKILL.md"
if skill_md.exists():
    content = skill_md.read_text()
    for field in FRONTMATTER_REQUIRED:
        if field not in content:
            errors.append(f"SKILL.md missing frontmatter field: {field}")

# Check no placeholders in any .md file
for md_file in BASE.rglob("*.md"):
    text = md_file.read_text()
    for placeholder in PLACEHOLDERS:
        if placeholder in text:
            errors.append(f"PLACEHOLDER '{placeholder}' found in {md_file.relative_to(BASE)}")

if errors:
    print("VALIDATION FAILED:")
    for e in errors:
        print(f"  ✗ {e}")
    sys.exit(1)
else:
    print("✓ All validation checks passed")
    sys.exit(0)
