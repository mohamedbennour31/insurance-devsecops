import argparse
import json
import pathlib

LEVELS = ("CRITICAL", "HIGH", "MEDIUM", "LOW")


def load_json(path: pathlib.Path) -> dict | None:
    if not path.exists() or path.stat().st_size == 0:
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def count_trivy(path: pathlib.Path) -> dict[str, int]:
    counts = {k: 0 for k in LEVELS}
    data = load_json(path) or {}
    for res in data.get("Results") or []:
        for v in res.get("Vulnerabilities") or []:
            sev = str(v.get("Severity", "")).upper()
            if sev in counts:
                counts[sev] += 1
    return counts


def count_grype(path: pathlib.Path) -> dict[str, int]:
    counts = {k: 0 for k in LEVELS}
    data = load_json(path) or {}
    for match in data.get("matches") or []:
        sev = str((match.get("vulnerability") or {}).get("severity", "")).upper()
        if sev in counts:
            counts[sev] += 1
    return counts


def gitleaks_status(path: pathlib.Path) -> tuple[str, int]:
    data = load_json(path) or {}
    results = []
    for run in data.get("runs") or []:
        results.extend(run.get("results") or [])
    return ("fail" if results else "pass"), len(results)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reports-dir", type=pathlib.Path, default=pathlib.Path("."))
    parser.add_argument("--run-id", default=None)
    parser.add_argument(
        "--source", choices=("grype", "trivy", "max", "sum"), default="grype"
    )
    parser.add_argument(
        "--out", type=pathlib.Path, default=pathlib.Path("compliance-metrics.json")
    )
    args = parser.parse_args()

    rdir = args.reports_dir
    trivy_counts = count_trivy(rdir / "trivy.json")
    grype_counts = count_grype(rdir / "grype.json")
    gl_status, gl_findings = gitleaks_status(rdir / "gitleaks-results.sarif")
    sbom_ok = (rdir / "sbom.cdx.json").exists() and (
        rdir / "sbom.cdx.json"
    ).stat().st_size > 0

    if args.source == "trivy":
        counts = trivy_counts
    elif args.source == "sum":
        counts = {k: trivy_counts[k] + grype_counts[k] for k in LEVELS}
    elif args.source == "max":
        counts = {k: max(trivy_counts[k], grype_counts[k]) for k in LEVELS}
    else:
        counts = grype_counts

    run_id_file = rdir / "run_id.txt"
    run_id = args.run_id or (
        run_id_file.read_text(encoding="utf-8").strip()
        if run_id_file.exists()
        else "local"
    )

    out = {
        "run_id": run_id,
        "counts": counts,
        "breakdown": {
            "trivy": trivy_counts,
            "grype": grype_counts,
            "gitleaks_findings": gl_findings,
        },
        "controls": [
            {
                "control": "gitleaks",
                "status": gl_status,
                "iso": "A.8.28",
                "dora": "Art. 9",
            },
            {
                "control": "trivy",
                "status": "pass" if trivy_counts["CRITICAL"] == 0 else "fail",
                "iso": "A.8.8",
                "dora": "Art. 25",
            },
            {
                "control": "syft",
                "status": "pass" if sbom_ok else "missing",
                "iso": "A.5.9",
                "dora": "Art. 8",
            },
            {
                "control": "grype",
                "status": "info",
                "iso": "A.8.8",
                "dora": "Art. 10/25",
            },
        ],
    }
    args.out.write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
