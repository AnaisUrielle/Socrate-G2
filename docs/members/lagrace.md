# Journal - Lagrâce FEUDJEU (Équipe B, plateforme & providers)

Mes tâches (objectif 12/12/2026) :

- **T4** — `ApiProvider` (appels API externes, quotas par minute, backoff et gestion des erreurs)
- **T5b** — configuration et intégration du second SLM local (`deepseek-coder:1.3b` via Ollama)
- **T11** — guide de démarrage rapide (`README.md`), `.env.example` et `.gitignore`

Pour chaque tâche je note : l'état du dépôt avant, ce que j'ai fait, l'état
après, et ce que ça change pour les autres.

---

## 03/12/2026 — Prise en main

**Avant** — La branche `main` ne contient que la structure initiale du projet et les templates GitHub. Les contrats partagés (`contracts`) et le socle `BaseProvider` sont encore en cours de développement sur des branches dédiées.

**Fait** — Exploration de l'architecture du dépôt, lecture des contrats (`Provider`, `ProviderResponse`, `Message`) et préparation de l'environnement de travail local en Python (`.venv`). Identification des dépendances entre mes tâches et le socle `BaseProvider` développé par Larissa.

**Après** — Périmètre des trois tâches clarifié et plan de travail prêt.

**Impact** — L'implémentation de `ApiProvider` (T4) démarre dès que le socle `BaseProvider` est disponible, afin de réutiliser directement la mesure de latence, le calcul du coût et la gestion unifiée des erreurs.

---

## T4 — `ApiProvider` (API externe, quotas et retries)

*04 au 08/12/2026*

**Avant** — Le socle `BaseProvider` et `OllamaProvider` existent pour les modèles locaux, mais aucun connecteur ne permet d'interroger un fournisseur de LLM externe via API (OpenAI-compatible / OpenRouter).

**Fait** — Implémentation de `ApiProvider` par-dessus `BaseProvider`, incluant :
- l'envoi des requêtes HTTP vers l'endpoint configuré avec authentification par clé API ;
- la gestion locale des quotas par minute (rate-limiting côté client) ;
- une stratégie de retry avec backoff exponentiel sur les erreurs transitoires ;
- le mappage des erreurs HTTP (401, 429, 5xx, timeouts) vers les exceptions unifiées `ProviderError`.
Écriture d'une suite complète de tests unitaires via `httpx.MockTransport` pour valider chaque scénario sans clé API ni appel réseau réel.

**Après** — Tous les tests unitaires passent en local. Branche `feat/api-provider` poussée et Pull Request #4 ouverte.

**Impact** — Le gateway peut désormais appeler des modèles distants payants ou gratuits (via OpenRouter ou équivalent) avec le même contrat de réponse et le même calcul automatique de coût que les modèles locaux. Larissa peut également passer `ApiProvider` dans son script de benchmark (T6a) sans modification.

---

## T11 — Documentation Quickstart et configuration d'environnement

*08/12/2026*

**Avant** — Aucune documentation d'installation ni modèle de variables d'environnement n'était présent à la racine du dépôt, et l'environnement virtuel `.venv/` n'était pas exclu par Git.

**Fait** — Rédaction d'un guide de démarrage rapide dans `README.md` (installation de l'environnement Python, lancement des tests `pytest`, configuration des variables), création du fichier modèle `.env.example` documentant `OLLAMA_HOST` et les clés API externes, et mise à jour de `.gitignore` pour exclure `.venv/`.

**Après** — Dépôt propre et documenté. Branche `docs/quickstart` poussée et Pull Request ouverte.

**Impact** — N'importe quel membre de l'équipe (ou évaluateur) peut installer le projet, configurer son fichier `.env` et lancer la suite de tests en quelques minutes sans risquer de commiter son environnement virtuel ou ses clés secrètes.

---

## T5b — Second SLM local (`deepseek-coder:1.3b`)

*09/12/2026*

**Avant** — Le catalogue `gateway/config/models.yaml` ne configurait qu'un seul SLM local (`llama3.2:3b`). Le second modèle local restait à définir avec l'équipe et à intégrer dans les tests de contrat.

**Fait** — Validation avec l'équipe du modèle `deepseek-coder:1.3b` via Ollama (spécialisé dans l'analyse et l'aide au code pour les élèves, et léger pour tourner sur des machines avec 8 Go de RAM). Ajout de l'entrée `ollama-deepseek-coder` dans `gateway/config/models.yaml` et ajout d'un stub `_stubbed_deepseek` (via `httpx.MockTransport`) dans `ALL_PROVIDERS` et `BASE_PROVIDERS` de `tests/gateway/test_provider_contract.py`.

**Après** — 62 tests passent en local (`pytest`). Branche `feat/local-slm-provider` poussée et Pull Request ouverte.

**Impact** — Le gateway dispose désormais de deux SLM locaux configurés et validés par les tests de contrat, permettant à Larissa de comparer leurs performances lors du benchmark (T6b) et au service `/chat` de basculer entre eux par simple configuration.