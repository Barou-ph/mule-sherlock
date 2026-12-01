import csv
import os
import zipfile
from pathlib import Path
from collections import Counter

ROOT = Path.cwd()
DATA_DIR = ROOT / "data" / "amlsim_10k"
REPORT = ROOT / "AMLSIM_DATA_PROFILE.txt"
ZIP_PATH = ROOT.parent / "mule-sherlock-review.zip"

def inspect_csv(path):
    result = {
        "file": str(path.relative_to(ROOT)),
        "size_mb": round(path.stat().st_size / (1024 * 1024), 3),
    }

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        rows = list(reader)

    result["rows"] = len(rows)
    result["columns"] = headers
    result["blank_values"] = {
        col: sum(1 for row in rows if not (row.get(col) or "").strip())
        for col in headers
    }
    result["distinct_values"] = {
        col: len({(row.get(col) or "").strip() for row in rows})
        for col in headers
    }
    result["duplicate_rows"] = len(rows) - len({
        tuple((row.get(col) or "") for col in headers)
        for row in rows
    })
    result["samples"] = rows[:3]
    return result, rows

def main():
    if not DATA_DIR.exists():
        raise SystemExit(f"Missing dataset folder: {DATA_DIR}")

    csv_files = sorted(DATA_DIR.glob("*.csv"))
    if not csv_files:
        raise SystemExit(f"No CSV files found in {DATA_DIR}")

    profiles = {}
    tables = {}
    report_lines = []

    report_lines.append("MULE SHERLOCK - AMLSIM DATA PROFILE")
    report_lines.append("=" * 60)

    for path in csv_files:
        profile, rows = inspect_csv(path)
        profiles[path.stem] = profile
        tables[path.stem] = rows

        report_lines += [
            "",
            f"FILE: {profile['file']}",
            f"Size: {profile['size_mb']} MB",
            f"Rows: {profile['rows']}",
            f"Columns ({len(profile['columns'])}): {', '.join(profile['columns'])}",
            f"Duplicate rows: {profile['duplicate_rows']}",
            "Blank values:",
        ]

        for col, count in profile["blank_values"].items():
            report_lines.append(f"  {col}: {count}")

        report_lines.append("Distinct values:")
        for col, count in profile["distinct_values"].items():
            report_lines.append(f"  {col}: {count}")

        report_lines.append("Sample rows:")
        for row in profile["samples"]:
            report_lines.append(f"  {row}")

    # Check common ID columns and their overlaps
    report_lines += ["", "CROSS-TABLE KEY OVERLAP", "-" * 60]

    for i, (name_a, rows_a) in enumerate(tables.items()):
        for name_b, rows_b in list(tables.items())[i + 1:]:
            cols_a = set(rows_a[0].keys()) if rows_a else set()
            cols_b = set(rows_b[0].keys()) if rows_b else set()

            common = cols_a & cols_b
            likely_ids = [
                c for c in common
                if "ID" in c.upper() or "ACCOUNT" in c.upper()
                or "TXN" in c.upper() or "CUSTOMER" in c.upper()
            ]

            for col in likely_ids:
                vals_a = {(r.get(col) or "").strip() for r in rows_a}
                vals_b = {(r.get(col) or "").strip() for r in rows_b}
                vals_a.discard("")
                vals_b.discard("")
                overlap = vals_a & vals_b
                report_lines.append(
                    f"{name_a}.{col} <-> {name_b}.{col}: "
                    f"{len(overlap)} overlapping distinct values "
                    f"(left={len(vals_a)}, right={len(vals_b)})"
                )

    report_lines += [
        "",
        "IMPORTANT:",
        "- AMLSim data is synthetic, not real bank transaction data.",
        "- Alert/SAR labels must not automatically be treated as confirmed mule accounts.",
        "- Transaction direction and semantics must be verified from source schema/config.",
        "- Do not interpret risk scores as probability of criminal activity.",
    ]

    REPORT.write_text("\n".join(report_lines), encoding="utf-8")

    print("\n========== DATASET SUMMARY ==========")
    print(f"CSV files found: {len(csv_files)}")
    for name, profile in profiles.items():
        print(
            f"{name}.csv: {profile['rows']:,} rows, "
            f"{len(profile['columns'])} columns, "
            f"{profile['size_mb']} MB"
        )

    print(f"\nFull report: {REPORT}")

    # Zip repository, excluding environments, generated dependencies,
    # simulator source and secrets. Original local files are untouched.
    excluded_dirs = {
        ".git", ".venv", "venv", "env", "node_modules", ".next",
        "__pycache__", ".pytest_cache", ".mypy_cache",
        "dist", "build", ".turbo", "third_party",
    }

    excluded_names = {
        ".env", ".env.local", ".env.development",
        ".env.production", "credentials.json",
    }

    excluded_suffixes = {
        ".pyc", ".pyo", ".log", ".pem", ".key", ".p12", ".pfx",
    }

    excluded_files = []
    included_files = []

    with zipfile.ZipFile(
        ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED,
        compresslevel=6
    ) as zf:
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue

            rel = path.relative_to(ROOT)
            parts = set(rel.parts)

            if parts & excluded_dirs:
                excluded_files.append(str(rel))
                continue

            if path.name in excluded_names:
                excluded_files.append(str(rel))
                continue

            if path.suffix.lower() in excluded_suffixes:
                excluded_files.append(str(rel))
                continue

            if path.name.lower().startswith(".env") and path.name.lower() != ".env.example":
                excluded_files.append(str(rel))
                continue

            if path == ZIP_PATH or path.suffix.lower() == ".zip":
                continue

            zf.write(path, rel.as_posix())
            included_files.append(str(rel))

    print("\n========== ZIP SUMMARY ==========")
    print(f"Included files: {len(included_files)}")
    print(f"Excluded files: {len(excluded_files)}")
    print(f"ZIP: {ZIP_PATH}")
    print(f"ZIP size: {ZIP_PATH.stat().st_size / (1024*1024):.2f} MB")
    print("\nIncluded AMLSim CSV files:")
    for path in included_files:
        if path.startswith("data/amlsim_10k/"):
            print("  " + path)

    print("\nWARNING: ZIP excludes third_party, virtual environments, node_modules and secrets.")
    print("Your original repository has NOT been deleted or modified by ZIP creation.")

if __name__ == "__main__":
    main()
