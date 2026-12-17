"""Create inspectable submission archives from a committed source tree."""

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "3.1.1"
REQUIRED = {
    "firmware/platformio.ini", "firmware/common/config.example.h",
    "gateway/.env.example", "gateway/requirements.txt", "web-dashboard/package-lock.json",
    "scripts/check_xiaozhi_plugin.py", "docs/report/REPORT_DRAFT.md", "README.md",
}
PRIVATE = {".env", "config.local.h", "ota.local.h", "deployment.local.json", "node_modules",
           ".next", ".pio", ".venv", "__pycache__", "lab-evidence", "py-xiaozhi", "dist"}
SECRET = re.compile(rb"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}"
                    rb"|(?m:^\s*(?:COREIOT_TOKEN|LLM_API_KEY|GATEWAY_(?:ADMIN|OPERATOR)_TOKEN)=\S+)")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify_entry(name, data):
    path = PurePosixPath(name)
    if (path.is_absolute() or ".." in path.parts or PRIVATE.intersection(path.parts)
            or path.suffix.lower() in {".bin", ".elf", ".hex", ".key", ".db", ".sqlite", ".sqlite3",
                                      ".sqlite-shm", ".sqlite-wal", ".sqlite3-shm", ".sqlite3-wal",
                                      ".db-shm", ".db-wal", ".pem", ".pfx", ".p12"}
            or path.name.startswith(".env.") and path.name != ".env.example"):
        raise ValueError(f"Private or unexpected archive member: {name}")
    if SECRET.search(data):
        raise ValueError(f"Possible credential in {name}")


def archive(path, contents):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for name, data in sorted(contents.items()):
            verify_entry(name, data)
            output.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as zipped:
        if zipped.testzip() or set(zipped.namelist()) != contents.keys():
            raise ValueError(f"Archive verification failed: {path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/submission")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    commit = git("rev-parse", "--verify", "--end-of-options", args.ref + "^{commit}").decode().strip()
    with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", commit))) as source:
        files = {}
        for member in source.infolist():
            if member.is_dir():
                continue
            if (member.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"Symbolic link in archive: {member.filename}")
            files[member.filename] = source.read(member)
    if missing := REQUIRED - files.keys():
        raise ValueError(f"Missing required source files: {sorted(missing)}")
    files["SOURCE_COMMIT.txt"] = (commit + "\n").encode()
    groups = {
        "Source": files,
        "Documentation": {k: v for k, v in files.items() if k.startswith("docs/") or k.endswith(".md")},
        "Test_Results": {k: v for k, v in files.items()
                         if k.startswith(("benchmarks/results/", "docs/benchmark/", "docs/evidence/"))},
        "Report_Support": {k: v for k, v in files.items()
                           if k.startswith(("docs/report/", "docs/demo/", "docs/architecture/",
                                            "docs/evidence/FINAL_", "docs/benchmark/FINAL_",
                                            "benchmarks/results/v311_environment_synthetic/"))
                           or k in {"docs/FINAL_GRADING_ASSESSMENT.md", "docs/benchmark/V311_RESULTS.md"}},
    }
    paths = []
    for label, contents in groups.items():
        path = args.output / f"Smart_Home_IoT_V{VERSION}_{label}.zip"
        archive(path, {**contents, "SOURCE_COMMIT.txt": files["SOURCE_COMMIT.txt"]})
        paths.append(path)
    with tempfile.TemporaryDirectory(dir=args.output) as extracted:
        with zipfile.ZipFile(paths[0]) as source:
            source.extractall(extracted)
        for name in REQUIRED:
            if (Path(extracted) / name).read_bytes() != files[name]:
                raise ValueError(f"Extracted file verification failed: {name}")
    manifest = args.output / "RELEASE_MANIFEST.json"
    checklist = args.output / "SUBMISSION_CHECKLIST.md"
    with manifest.open("x", encoding="utf-8") as output:
        json.dump({"version": VERSION, "commit": commit, "artifacts": [p.name for p in paths],
                   "evidence": "Tracked sanitized lab summaries, reports and benchmark results"}, output, indent=2)
        output.write("\n")
    with checklist.open("x", encoding="utf-8") as output:
        output.write(files["docs/FINAL_ACCEPTANCE_CHECKLIST.md"].decode("utf-8"))
    with (args.output / "SHA256SUMS.txt").open("x", encoding="ascii") as output:
        for path in [*paths, manifest, checklist]:
            output.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
    print(f"Verified four archives at {args.output} for {commit}")


if __name__ == "__main__":
    main()
