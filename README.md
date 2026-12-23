# Insurance Quote API - MVP

Pipeline CI/CD sécurisé pour une API web de devis d'assurance (**FastAPI + Docker + GitHub Actions**), complété par une chaîne CD (**GHCR + Cosign keyless + synchronisation automatique vers Docker Desktop via runner self-hosted**) et des briques bonus (**Kubernetes `kind`, Kyverno, Falco, Terraform IAM + Trivy**). 

Il automatise les contrôles de sécurité du code et de l'image, génère un SBOM et conserve les rapports comme preuves d'audit (**ISO/IEC 27001 & DORA**).

---

## 1. Schéma du pipeline

```mermaid
flowchart TD
  PR["Push / Pull Request"] --> SA["Static Analysis: Semgrep & Hadolint"]
  PR --> G1["[1] Gitleaks "]
  G1 --> B2["[2] Docker Build"]
  B2 --> T3["[3] Trivy CRITICAL fixables "]
  T3 --> S4["[4] Syft SBOM CycloneDX"]
  S4 --> GR5["[5] Grype scan SBOM "]
  GR5 --> R6["[6] Résumé + Upload artefacts"]
  R6 -. "échec bloquant" .-> N["Issue GitHub "]
  R6 -- "main (après CI)" --> CD7["[7] CD GHCR + Cosign OIDC"]
  CD7 --> SYNC8["[8] Sync Docker Desktop "]
  SYNC8 -. "bonus local" .-> K9["[9] kind + Kyverno + Falco"]
```

---

## 2. Règles de blocage et justification

| Contrôle | Outil | Règle | Justification |
| :--- | :--- | :--- | :--- |
| Secrets dans le code | Gitleaks | **Bloquant** (échec si secret détecté) | Un secret exposé est un risque immédiat de compromission. |
| Vulnérabilités de l'image | Trivy | **Bloquant** (échec si `CRITICAL` avec correctif dispo) | Bloque les failles critiques corrigeables immédiatement sans figer les builds sur des CVE sans patch. |
| Inventaire des composants | Syft | **Non bloquant** (SBOM généré à chaque build) | Fournit une traçabilité CycloneDX pour l'audit et la gestion d'incidents. |
| Vulnérabilités des composants | Grype | **Informatif** (rapport conservé, sans blocage) | Donne de la visibilité sur les failles des dépendances (y compris sans correctif) sans bloquer la livraison. |
| Signature & publication | Cosign + GHCR | **Traçabilité** (digest `@sha256:...` + OIDC) | Garantit l'intégrité et l'origine de l'image livrée. |
| Analyse statique du code (SAST) | Semgrep | **Bloquant** (`--error`, pack `p/python`) | Détecte les failles et anti-patterns Python avant le déploiement. |
| Qualité du Dockerfile | Hadolint | **Bloquant** (`failure-threshold: error`) | Bloque les erreurs graves de configuration dans le `Dockerfile`. |

---

## 3. Tableau de correspondance ISO 27001 / DORA

| Contrôle | ISO 27001 (Annexe A) | DORA | Preuve |
| :--- | :--- | :--- | :--- |
| Analyse des vulnérabilités de l'image (Trivy) | A.8.8 Gestion des vulnérabilités techniques | Article 25 : Tests des outils et systèmes de TIC | Rapport `trivy.json` de chaque exécution |
| Détection de secrets dans le code et l'historique Git (Gitleaks) | A.8.28 Codage sécurisé *(et A.5.17 Informations d'authentification)* | Article 9 : Protection et prévention | Rapport `gitleaks-results.sarif` de chaque exécution |
| Génération du SBOM (Syft) | A.5.9 Inventaire des actifs / A.8.8 Gestion des vulnérabilités | Article 8 : Identification (inventaire des actifs TIC) | Fichier `sbom.cdx.json` archivé à chaque build |
| Analyse des vulnérabilités du SBOM (Grype) | A.8.8 Gestion des vulnérabilités techniques | Article 10 : Détection / Article 25 : Tests de résilience | Rapport `grype.json` archivé à chaque build |
| Exécution non-root & image de base figée (Dockerfile) | A.8.9 Gestion de la configuration / A.8.28 Codage sécurisé | Article 9 : Protection et prévention | `Dockerfile` et contrôle `docker exec tendanz-api id` |
| Signature keyless & déploiement traçable (Cosign / GHCR) | A.8.9 / A.8.25 Cycle de développement sécurisé | Article 9 / Gestion des changements TIC | Digest `@sha256:...` & signature Sigstore dans GHCR |
| Policy-as-Code & détection runtime (Kyverno / Falco) | A.8.9 / A.8.16 Activités de surveillance | Article 10 : Détection / Article 25 | Politique `disallow-root-containers` & alertes JSON Falco |
| IaC least-privilege & scan config (Terraform / Trivy) | A.5.15 Contrôle d'accès / A.8.9 | Article 9 : Protection et prévention | `infra/iam_quote_api.tf`, `infra/terraform.tfvars.example` & rapport Trivy config |
| Analyse statique du code (Semgrep) | A.8.28 Codage sécurisé | Article 9 : Protection et prévention | Artefact `static-analysis-reports` (`semgrep.json`) |
| Lint du Dockerfile (Hadolint) | A.8.9 Gestion de la configuration | Article 9 : Protection et prévention | Statut du job `static-analysis` & `Dockerfile` |

---

## 4. Lancer l'application et le pipeline

### En local (Docker)

```powershell
# 1. Build de l'image
docker build -t tendanz-quote-api:local .

# 2. Lancement en une commande
docker run --rm -d --name tendanz-api -p 8000:8000 tendanz-quote-api:local

# 3. Vérifier que l'API répond
Invoke-RestMethod http://127.0.0.1:8000/health

# 4. Vérifier que le conteneur tourne en non-root
docker exec tendanz-api id

# 5. Arrêter
docker stop tendanz-api
```

### CI / CD (GitHub Actions) & synchronisation Docker Desktop

- **CI (`secops.yml` / `DevSecOps Pipeline`) :** exécuté à chaque `push` et `pull_request` avec permissions minimales (`contents: read`). Les artefacts du job `secops` (`gitleaks-results.sarif`, `trivy.json`, `sbom.cdx.json`, `grype.json`) et l'artefact `static-analysis-reports` (`semgrep.json`, job `static-analysis`) sont attachés à chaque exécution.

- **CD (`.github/workflows/cd.yml` – `CD - GHCR & Cosign`) :** déclenché via `workflow_run` après succès de `DevSecOps Pipeline` sur `main` (et `workflow_dispatch`).
  - `publish-and-sign` (`ubuntu-latest`) : pousse l'image sur GHCR (`@sha256`, SHA du commit et `main`) et la signe avec Cosign (OIDC).
  - `sync-docker-desktop` (`[self-hosted, docker-desktop]`) : exécute `powershell` sur la machine Windows pour `docker pull` et `docker tag` vers `tendanz-quote-api:latest-ci` (preuve de synchro visible dans Docker Desktop).



- **Lancement rapide de l'image synchronisée :**
  ```powershell
  docker run --rm -p 8000:8000 tendanz-quote-api:latest-ci
  ```


## Fonctionnalités optionnelles

### Scan IaC (Terraform + Trivy)

```powershell
docker run --rm -v "${PWD}\infra:/infra" aquasec/trivy config --tf-vars /infra/terraform.tfvars.example --severity HIGH,CRITICAL --exit-code 1 /infra
```

- **Kyverno :** bloque les pods root via `disallow-root-containers`.
- **Falco (eBPF) :** surveille l'exécution dans le namespace `insurance` .

### Exceptions, preuves et tableaux de bord
- **Exceptions Trivy et validateur :** `.trivy-exceptions.yaml` (CVE, paquet, justification, responsable, date d'expiration) validé par `scripts/check_exceptions.py` pour bloquer les entrées expirées ou incomplètes.
- **Issues GitHub sur échec bloquant :** job CI `notify-failure` (`actions/github-script@v7`, `issues: write`) ouvrant des issues `secops` / `blocking-failure` associées à Gitleaks (ISO A.8.28 / DORA Art. 9) et Trivy (ISO A.8.8 / DORA Art. 25).
- **Grafana et métriques de conformité :** `scripts/build_metrics.py` générant `compliance-metrics.json` (Gitleaks, Trivy, Syft, Grype mappés sur ISO/DORA + comptage par sévérité), servi localement sur `:8081` pour le conteneur `grafana-secops` (`:3000`) via le plugin Infinity.

Un résumé (`GITHUB_STEP_SUMMARY`) est généré en fin d'exécution avec l'état Gitleaks, le comptage des vulnérabilités Trivy (`reports/trivy.json`), le résumé Grype par sévérité (`reports/grype.json`) et le rappel des artefacts archivés.

---

## 5. Questions

1. **Pourquoi bloquer uniquement les vulnérabilités critiques qui ont un correctif ?** Pour ne pas bloquer le déploiement

 **Que feriez-vous d’une vulnérabilité critique sans correctif ?** On désactive la fonctionnalité vulnérable et on l'isole , on surveille et puis on corrige.
 
2. **Trivy, Syft et Grype : à quoi sert chacun, et en quoi se recoupent-ils  ?** Trivy sert à analyser l'image docker pour des vulnérabilités, Syft liste les composants et Grype détecte leurs vulnérabilités.
Trivy et Grype se recoupent dans la détection des vulnérabilités.

3. **Une faille critique est publiée dans une bibliothèque très utilisée, comme Log4Shell en 2021.


Comment le SBOM vous aide-t-il à savoir si votre application est concernée  ?** Le SBOM contient les bibiliothèques utilisées , donc si Log4Shell fait partie de la liste , on peut corriger la faille.

---

## 6. Mon apprentissage

- **Ce que je savais déjà :** bases Docker, Git/GitHub , principes généraux de CI/CD, intégration de Gitleaks, Trivy, signature keyless Cosign,  synchronisation via runner self-hosted Windows
- **Ce que j'ai appris :**   Intégration de Syft/Grype en gates CI/CD, admission Kyverno, détection eBPF Falco et scan IaC Terraform.
- **Difficultés rencontrées :** pas de difficultés majeures, juste des erreurs que j'ai corrigées
- **Notions à approfondir :** SLSA/Cloud Security

---

## 7. Utilisation de l'IA
J'ai utilisé Gemini comme assistant dans la réalisation du projet.
