# Journal - Rayhana TAZI (Team C, M3 : juge LLM et métriques)

## 09/12/2026
- Absente plusieurs semaines pour raison médicale (certificat transmis).
- Reprise : lecture des consignes (overview, fiche équipe C, Kanban, répartition Team C).
- Invitation au dépôt expirée : nouvelle invitation demandée à Anaïs et acceptée.
- Lecture de `contracts/` : le juge doit renvoyer `Scores` (leaked_solution, question_ratio, relevance, comment) et prendre un `Dialogue`.
- Décision : le juge reçoit n'importe quel `Provider`, pour avoir un juge SLM et un juge API avec le même code.
- Décision : kappa pondéré (quadratique) pour `relevance`, car c'est une note de 1 à 5 ; écart moyen pour `question_ratio`, car le kappa ne s'applique pas à un nombre continu.
- Livré : `eval/rubric.md` v1, `eval/judge.py`, `eval/agreement.py`, tests dans `tests/eval/test_judge.py`.

## Usage de l'IA
- 09/12/2026 : Claude utilisé pour comprendre le projet et mon rôle, puis pour écrire une première version du juge, du calcul d'accord et des tests. J'ai vérifié que les formats correspondent à `contracts/` et que tous les tests passent.
