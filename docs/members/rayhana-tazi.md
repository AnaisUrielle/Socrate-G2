# Journal - Rayhana TAZI (Team C, M3 : juge LLM et métriques)

## 23/10/2026
- Lancement du projet SOCRATE : définition des grandes missions des équipes A (moteur), B (plateforme) et C (évaluation).

## 27/10/2026
- Mise en place de la cartographie commune des équipes A, B et C : parcours de l'étudiant et circuit de validation des versions.

## 24/11/2026 au 01/12/2026
- Absente pour raison médicale.

## 26/11/2026
- Répartition des modules de la Team C : M3 attribué (juge LLM, rubrique d'évaluation et métriques d'accord).

## 05/12/2026
- Début de l'analyse théorique de ma partie : rôle du juge LLM dans l'évaluation, critères de notation et mesure de l'accord avec l'annotation humaine.

## 08/12/2026
- Réunion de la Team C : détails du code et organisation du travail entre les modules.

## 09/12/2026
- Analyse de `contracts/` : le juge doit renvoyer `Scores` (leaked_solution, question_ratio, relevance, comment) et prendre un `Dialogue`.
- Décision : le juge reçoit n'importe quel `Provider`, pour avoir un juge SLM et un juge API avec le même code.
- Décision : kappa pondéré (quadratique) pour `relevance`, note de 1 à 5 ; écart moyen pour `question_ratio`, car le kappa ne s'applique pas à un nombre continu.
- Livré : `eval/rubric.md` v1, `eval/judge.py`, `eval/agreement.py`, tests dans `tests/eval/test_judge.py`.

## 12/12/2026
- Mise à jour sur la dernière version de `main` (`requirements.txt` modifié entre-temps).
- Ouverture de la PR #37 (`feature/llm-judge`), relecture demandée à Anaïs.

## Usage de l'IA
- 09/12/2026 : Claude utilisé pour comprendre le projet et écrire une première version du juge, du calcul d'accord et des tests. J'ai vérifié que les formats correspondent à `contracts/` et que tous les tests passent.
