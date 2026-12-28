"""Check a local skill source and, optionally, the corresponding release ZIP.

Run with a development Python that has PyYAML. The skill has no Python requirement.
"""
from pathlib import Path
import argparse
import re
from zipfile import ZipFile

import yaml


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_source(root):
    entry = root / "SKILL.md"
    start, front, body = entry.read_text(encoding="utf-8").split("---", 2)
    metadata = yaml.safe_load(front)
    require(not start and metadata["name"] == root.name, "Skill folder/name mismatch")
    require(body.strip() and metadata["description"].strip(), "Missing body or description")
    ui = yaml.safe_load((root / "agents/openai.yaml").read_text(encoding="utf-8"))
    label = ui["interface"]["display_name"]
    require(label in metadata["description"], "Discovery and display names disagree")
    require(25 <= len(ui["interface"]["short_description"]) <= 64, "Bad UI description length")
    pending, seen = [entry], set()
    while pending:
        doc = pending.pop()
        if doc in seen:
            continue
        seen.add(doc)
        for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding="utf-8")):
            child = (doc.parent / target).resolve()
            require(child.is_relative_to(root) and child.is_file(), f"Invalid link in {doc}: {target}")
            if child.suffix == ".md":
                pending.append(child)
    require(seen == set(root.rglob("*.md")), "Unreachable Markdown file")
    return seen | {root / "agents/openai.yaml"}


def check_archive(archive, root, files):
    expected = {f.relative_to(root.parent).as_posix(): f for f in files}
    expected[root.name + "/LICENSE"] = root.parents[1] / "LICENSE"
    with ZipFile(archive) as z:
        require(z.testzip() is None, "ZIP checksum error")
        require(sorted(z.namelist()) == sorted(expected), "Wrong or duplicated ZIP entries")
        for name, path in expected.items():
            require(z.read(name) == path.read_bytes(), f"Stale file in ZIP: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", nargs="?", type=Path)
    parser.add_argument("--workspace", type=Path, help="Check the optional workspace ZIP")
    args = parser.parse_args()
    skill = Path(__file__).resolve().parents[1] / "skill" / "senior-friendly-office"
    checked = check_source(skill)
    print(f"OK: {len(checked)} linked skill and UI files")
    if args.zip:
        check_archive(args.zip, skill, checked)
        print("OK: ZIP contents match source")
    if args.workspace:
        folder = "长辈友好办公助手/"
        expected = {folder + ".agents/skills/" + f.relative_to(skill.parent).as_posix(): f
                    for f in checked}
        expected[folder + "AGENTS.md"] = skill.parents[1] / "dist/办公助手会话规则.md"
        expected[folder + ".agents/skills/" + skill.name + "/LICENSE"] = skill.parents[1] / "LICENSE"
        with ZipFile(args.workspace) as z:
            require(z.testzip() is None, "Workspace checksum error")
            require(sorted(z.namelist()) == sorted(expected), "Unexpected workspace files")
            for name, path in expected.items():
                require(z.read(name) == path.read_bytes(), f"Stale workspace file: {name}")
        print("OK: workspace contains the same skill plus project instructions")
