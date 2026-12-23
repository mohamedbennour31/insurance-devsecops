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
```

---

## 2. Règles de blocage et justification

| Contrôle | Outil | Règle | Justification |
| :--- | :--- | :--- | :--- |
| Secrets dans le code | Gitleaks | **Bloquant** (échec si secret détecté) | Un secret exposé est un risque immédiat de compromission. |
| Vulnérabilités de l'image | Trivy | **Bloquant** (échec si `CRITICAL` avec correctif dispo) | On bloque uniquement ce qui est critique **et** corrigeable tout de suite. |
| Inventaire des composants | Syft | **Non bloquant** (SBOM généré à chaque build) | Sert de base de traçabilité (CycloneDX) pour les audits et la réponse aux incidents. |
| Vulnérabilités des composants | Grype | **Informatif** (rapport conservé, sans blocage) | Donne une visibilité sur les failles des dépendances (dont celles sans correctif) sans bloquer la livraison. |

---

## 3. Tableau de correspondance ISO 27001 / DORA

| Contrôle | ISO 27001 (Annexe A) | DORA | Preuve |
| :--- | :--- | :--- | :--- |
| Analyse des vulnérabilités de l'image (Trivy) | A.8.8 Gestion des vulnérabilités techniques | Article 25 : Tests des outils et systèmes de TIC | Rapport `trivy.json` de chaque exécution |
| Détection de secrets dans le code et l'historique Git (Gitleaks) | A.8.28 Codage sécurisé *(et A.5.17 Informations d'authentification)* | Article 9 : Protection et prévention | Rapport `gitleaks-results.sarif` de chaque exécution |
| Génération du SBOM (Syft) | A.5.9 Inventaire des actifs / A.8.8 Gestion des vulnérabilités | Article 8 : Identification (inventaire des actifs TIC) | Fichier `sbom.cdx.json` archivé à chaque build |
| Analyse des vulnérabilités du SBOM (Grype) | A.8.8 Gestion des vulnérabilités techniques | Article 10 : Détection / Article 25 : Tests de résilience | Rapport `grype.json` archivé à chaque build |
| Exécution non-root & image figée (Dockerfile) | A.8.9 Gestion de la configuration / A.8.28 Codage sécurisé | Article 9 : Protection et prévention | `Dockerfile` et test `docker exec tendanz-api id` |

---

## 4. Lancer l'application et le pipeline

### En local (Docker)

```bash
# 1. Build de l'image
docker build -t tendanz-quote-api:local .

# 2. Lancement en une commande
docker run --rm -d --name tendanz-api -p 8000:8000 tendanz-quote-api:local

# 3. Vérifier que l'API répond
curl http://localhost:8000/health
# Attendu : {"status":"ok","service":"quote-api","version":"2.0.0"}

# 4. Vérifier que le conteneur tourne en non-root
docker exec tendanz-api id
# Attendu : uid=100(app) gid=101(app) groups=101(app)

# 5. Arrêter
docker stop tendanz-api
```

### Le pipeline CI (GitHub Actions)

* Se lance automatiquement à chaque `push` et `pull_request` sur le dépôt.
* Permissions minimales configurées (`contents: read`).
* Les rapports (`gitleaks-results.sarif`, `trivy.json`, `sbom.cdx.json`, `grype.json`) sont disponibles dans **Actions → Exécution → Artifacts**.

---

## 5. Questions

**1. Pourquoi bloquer uniquement les vulnérabilités critiques qui ont un correctif ? Que feriez-vous d'une vulnérabilité critique sans correctif ?**
Bloquer sur des failles sans correctif paralyse les déploiements sans solution immédiate. On bloque donc uniquement les `CRITICAL` corrigeables pour forcer une action rapide. Pour une faille sans correctif : je la documente comme risque accepté/suivi, je vérifie si elle est réellement exploitable dans mon contexte, j'applique une mesure compensatoire si possible (isolation réseau, utilisateur non-root) et je surveille la sortie d'un patch.

**2. Trivy, Syft et Grype : à quoi sert chacun, et en quoi se recoupent-ils ?**
* **Syft** génère l'inventaire des composants (SBOM) d'une image.
* **Grype** analyse ce SBOM pour lister les vulnérabilités connues.
* **Trivy** fait les deux (analyse directe d'image, filesystem, Dockerfile et génération de SBOM).
Leur point commun est la détection de vulnérabilités (Trivy vs Grype). Ici, j'utilise Syft + Grype pour une chaîne SBOM dédiée et traçable, et Trivy comme porte de blocage simple sur l'image.

**3. Une faille critique est publiée dans une bibliothèque très utilisée, comme Log4Shell en 2021. Comment le SBOM vous aide-t-il à savoir si votre application est concernée ?**
Le SBOM contient la liste exacte des bibliothèques et de leurs versions dans chaque image buildée. Au lieu de reconstruire ou fouiller chaque projet à la main, il suffit de rechercher le nom du package (ex. `log4j`) dans les SBOM archivés pour savoir immédiatement quelles images sont touchées et doivent être patchées.

---

## 6. Mon apprentissage

* **Ce que je savais déjà :** bases de Docker (build, run, ports), Git/GitHub et notions générales de CI/CD.
* **Ce que j'ai appris :** intégrer des outils DevSecOps (Gitleaks, Trivy, Syft, Grype) dans GitHub Actions, configurer des règles de blocage automatiques, générer un SBOM CycloneDX et relier des contrôles techniques à ISO 27001 / DORA.
* **Difficultés rencontrées :** distinguer les failles bloquantes (`CRITICAL` + correctif) des failles sans correctif dans les rapports, et obtenir un rapport Grype non vide correctement archivé en artefact.
* **À approfondir :** mise à jour automatisée des dépendances et images de base (`starlette`, runtime Python), signature d'images (Cosign), publication GHCR et analyse statique (Semgrep / Hadolint).

---

## 7. Utilisation de l'IA

J'ai utilisé Gemini comme assistant pour structurer le projet, vérifier les configurations et mettre en forme la documentation.
