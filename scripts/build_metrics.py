import json, pathlib

trivy = json.loads(pathlib.Path("trivy.json").read_text(encoding="utf-8"))
counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
for res in trivy.get("Results", []):
    for v in res.get("Vulnerabilities", []):
        sev = v.get("Severity", "")
        if sev in counts:
            counts[sev] += 1

out = {
    "run_id": pathlib.Path("run_id.txt").read_text().strip()
    if pathlib.Path("run_id.txt").exists()
    else "local",
    "counts": counts,
    "controls": [
        {"control": "gitleaks", "status": "pass", "iso": "A.8.28", "dora": "Art. 9"},
        {
            "control": "trivy",
            "status": "pass" if counts["CRITICAL"] == 0 else "fail",
            "iso": "A.8.8",
            "dora": "Art. 25",
        },
        {"control": "syft", "status": "pass", "iso": "A.5.9", "dora": "Art. 8"},
        {"control": "grype", "status": "info", "iso": "A.8.8", "dora": "Art. 10/25"},
    ],
}
pathlib.Path("compliance-metrics.json").write_text(json.dumps(out, indent=2))
