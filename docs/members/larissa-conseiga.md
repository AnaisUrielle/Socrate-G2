# Journal - Larissa CONSEIGA (Équipe B, plateforme & providers)

Mes tâches (objectif 12/12/2026) :

- **T5a** — `OllamaProvider` de base et premier SLM local
- **T6a** — script de benchmark (latence p50/p95, mémoire, sortie CSV)
- **T6b** — benchmark sur les deux quantisations (Q4/Q8) et synthèse écrite

Pour chaque tâche je note : l'état du dépôt avant, ce que j'ai fait, l'état
après, et ce que ça change pour les autres.

---

## 03/12/2026 — Prise en main

**Avant** — La branche `main` ne contient que des dossiers vides : aucun code,
seuls les templates GitHub sont remplis. Le code de départ (les contrats
partagés entre les équipes) est sur une branche non encore fusionnée.

**Fait** — Exploration du dépôt et lecture des contrats pour comprendre ce que
mon provider doit respecter. Vérification que ma machine peut faire tourner un
modèle en local. Préparation de mon plan de travail sur les trois tâches.

**Après** — Je sais ce que j'ai à produire et dans quel ordre. Rien n'est
encore codé.

**Impact** — Je ne peux pas commencer T5a tant que les contrats ne sont pas
fusionnés dans `main` : c'est un préalable pour toute l'équipe, pas seulement
pour moi.

---

## T5a — `OllamaProvider` et premier SLM local

*03 au 04/12/2026*

**Avant** — Aucun provider dans le dépôt. Les contrats, qui définissent ce
qu'un provider doit renvoyer, étaient encore sur une branche non fusionnée.
Ollama n'était pas installé sur ma machine.

**Fait** — Écrit un socle commun aux providers (`BaseProvider`), qui porte la
mesure de latence, le comptage des tokens, le calcul du coût et la gestion des
erreurs. Chaque provider n'implémente plus que l'appel brut au modèle. Écrit
ensuite `OllamaProvider` par-dessus, et six exceptions communes. Installé
Ollama en local, sans droits administrateur, puis vérifié le tout contre un
vrai modèle (`qwen2.5-coder:0.5b`) tournant sur ma carte NVIDIA.

**Après** — 52 tests passent. Le provider renvoie bien une latence réellement
mesurée, des tokens réellement lus de la réponse du serveur, et un coût nul
pour un modèle local. Branche `feat/gateway-provider-base` poussée.

**Impact** — Lagrâce a construit son `ApiProvider` directement sur ce socle :
elle n'a eu qu'une seule méthode à écrire. Solange n'a qu'un seul type
d'erreur à intercepter dans `/chat`, quel que soit le provider. Et comme la
latence et le coût sont calculés au même endroit pour tous, les chiffres d'un
modèle local et d'une API sont comparables.

---

## T6a — Script de benchmark

*06/12/2026*

**Avant** — Le socle existait, mais rien ne permettait de mesurer un provider.
Aucun chiffre pour comparer deux modèles.

**Fait** — Écrit un banc de mesure qui prend n'importe quel provider et
produit un CSV brut, une ligne par appel : latence, tokens, débit, coût,
mémoire. Six prompts figés et versionnés, imitant un étudiant qui décrit un
bug. Les appels de chauffe sont exclus des résultats, parce que le premier
appel charge le modèle en mémoire et coûte 2,7 secondes contre 81 ms ensuite :
les inclure rendrait la médiane fausse.

Deux corrections importantes trouvées en testant :

- la mémoire doit être mesurée sur le serveur de modèles, pas sur le script ;
- et sur **tout l'arbre de processus**, car Ollama ne charge pas le modèle
  lui-même mais le confie à un processus fils. Mesurer le seul parent donnait
  47 Mio au lieu de 644.

**Après** — 91 tests passent. Le banc tourne aussi bien sur GPU qu'avec un
faux provider, donc sans matériel ni clé d'API. Commit prêt sur la branche
`feat/gateway-bench`.

**Impact** — Lagrâce pourra mesurer son `ApiProvider` avec le même outil, sans
rien réécrire, puisque le banc est écrit contre l'interface et non contre
Ollama. Et T6b n'a plus qu'à exploiter le CSV produit.

---

## T6b — Benchmark Q4/Q8 et synthèse

**Avant** —

**Fait** —

**Après** —

**Impact** —
