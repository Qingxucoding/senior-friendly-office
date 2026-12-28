"""Build release assets in build/vX.Y.Z. Requires Python 3.10+ and PyYAML."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "senior-friendly-office"
SKILL = ROOT / "skill" / NAME
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", VERSION):
    raise ValueError("Invalid VERSION")
OUT = ROOT / "build" / ("v" + VERSION)
BASE = NAME + "-" + VERSION
FOLDER = "长辈友好办公助手/"
SAMPLES = ("会议通知.docx", "工作简报甲.docx", "工作简报乙.docx", "活动报名.xlsx")
GUIDES = ("dialogue", "execution", "files", "media", "tables", "writing")


def pack(suffix, entries):
    target = OUT / (BASE + "-" + suffix + ".zip")
    with ZipFile(target, "w") as archive:
        for name, path in sorted(entries.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(target) as archive:
        if archive.testzip() or sorted(archive.namelist()) != sorted(entries):
            raise ValueError(target)
        for key, path in entries.items():
            if archive.read(key) != path.read_bytes():
                raise ValueError(key)
    return target


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = ["SKILL.md", "agents/openai.yaml"] + [f"references/{s}.md" for s in GUIDES]
    source = {NAME + "/" + name: SKILL / name for name in files}
    source[NAME + "/LICENSE"] = ROOT / "LICENSE"
    workspace = {FOLDER + ".agents/skills/" + key: path for key, path in source.items()}
    workspace[FOLDER + "AGENTS.md"] = ROOT / "dist/办公助手会话规则.md"
    demo = {**workspace, **{FOLDER + "办公材料/" + n: ROOT / "examples" / n for n in SAMPLES}}
    skill_zip = pack("skill", source)
    work_zip = pack("workspace", workspace)
    demo_zip = pack("demo", demo)
    subprocess.run([sys.executable, str(ROOT / "tests/check_package.py"),
                    str(skill_zip), "--workspace", str(work_zip)], check=True)
    card = OUT / (BASE + "-guide.html")
    card.write_bytes((ROOT / "dist/办公助手怎么说.html").read_bytes())
    assets = sorted([skill_zip, work_zip, demo_zip, card])
    lines = [sha256(f.read_bytes()).hexdigest() + "  " + f.name for f in assets]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    print("Verified", len(assets), "assets in", OUT)


if __name__ == "__main__":
    main()
