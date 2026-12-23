# Insurance Quote API – DevSecOps MVP

Pipeline CI/CD sécurisé pour une API web de devis d'assurance (FastAPI + Docker + GitHub Actions).
Il automatise les contrôles de sécurité du code et de l'image, génère un SBOM et conserve les rapports comme preuves d'audit (ISO/IEC 27001 & DORA).

---

## 1. Schéma du pipeline

```text
Push / Pull Request
       │
       ▼
[1] Gitleaks (Scan de secrets Git) ──────────► BLOQUANT si secret trouvé
       │
       ▼
[2] Docker Build (python:3.13.1-slim, non-root)
       │
       ▼
[3] Trivy (Scan vulnérabilités image) ───────► BLOQUANT si CRITICAL + correctif dispo
       │
       ▼
[4] Syft (Génération SBOM CycloneDX) ────────► Artefact archivé
       │
       ▼
[5] Grype (Scan du SBOM) ────────────────────► INFORMATIF (non bloquant)
       │
       ▼
[6] Résumé + Upload des artefacts (Gitleaks, Trivy, SBOM, Grype)
