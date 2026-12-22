from pathlib import Path
import subprocess
import shutil

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "skills" / "cinematic-whitebox"

def source_files():
    files = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "SKILL.md", "LICENSE", "agents", "references"],
        cwd=ROOT,
    ).decode("utf-8").split("\0")
    return sorted({Path(file) for file in files if file and (ROOT / file).is_file()})

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Sync the installable skill from the repository root.")
    parser.add_argument("--check", action="store_true", help="Verify the mirrored files instead of writing them.")
    options = parser.parse_args()
    files = source_files()
    expected = set(files)
    if not options.check:
        for file in files:
            target = DEST / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / file, target)
    mismatches = [
        str(file) for file in files
        if not (DEST / file).is_file()
        or (ROOT / file).read_bytes() != (DEST / file).read_bytes()
    ]
    extras = [
        str(file.relative_to(DEST)) for file in DEST.rglob("*")
        if file.is_file() and file.relative_to(DEST) not in expected
    ]
    if mismatches or extras:
        raise SystemExit(f"Skill layout differs: {mismatches}; extra files: {extras}")
    print(f"Verified {len(files)} files in skills/cinematic-whitebox")

if __name__ == "__main__":
    main()
