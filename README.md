# Socrate-G2

Socratic AI G2 Tutor – IT Project 2026-2027.

## Structure du projet

- `contracts/` : modèles de données et interfaces partagées (`Message`, `Provider`, `ProviderResponse`, `FakeProvider`).
- `gateway/` : providers (`BaseProvider`, `OllamaProvider`, `ApiProvider`), gestion des erreurs et configuration (`gateway/config/models.yaml`).
- `engine/` : logique du moteur socratique.
- `app/` : application / API.
- `eval/` & `prompts/` : évaluation et prompts.
- `tests/` : tests unitaires et tests de contrat.

## Prérequis

- **Python 3.11+**
- **Ollama** (optionnel pour les tests unitaires qui utilisent des mocks, requis pour exécuter un modèle local réel).

## Démarrage rapide

1. **Cloner le dépôt et se placer à la racine :**
   ```bash
   git clone <url-du-depot>
   cd Socrate-G2