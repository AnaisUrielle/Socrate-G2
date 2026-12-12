"""Jeu de prompts figé du banc de mesure.

Les prompts imitent l'usage réel du tuteur : un étudiant décrit un bug et
montre son code. Mesurer sur des prompts génériques donnerait des chiffres
sans rapport avec le produit.

Ce jeu est **versionné** : toute modification change `PROMPT_SET_VERSION`, car
des mesures faites avec des prompts différents ne sont pas comparables.
"""
from __future__ import annotations

from dataclasses import dataclass

from contracts.models import Message

#: À incrémenter dès qu'un prompt change, est ajouté ou retiré.
PROMPT_SET_VERSION = "1.0"

SYSTEM_TUTEUR = (
    "Tu es un tuteur socratique en programmation Python. "
    "Tu ne donnes JAMAIS la solution ni le code corrigé. "
    "Tu réponds par une seule question courte qui aide l'étudiant à trouver "
    "lui-même son erreur."
)


@dataclass(frozen=True)
class BenchPrompt:
    """Un cas de mesure. `id` est la seule chose écrite dans le CSV.

    Le texte n'est volontairement pas recopié dans le CSV : cela garde le
    fichier léger et évite d'y déverser du contenu.
    """

    id: str
    description: str
    messages: tuple[Message, ...]


def _cas(ident: str, description: str, demande: str, code: str) -> BenchPrompt:
    return BenchPrompt(
        id=ident,
        description=description,
        messages=(
            Message(role="system", content=SYSTEM_TUTEUR),
            Message(role="user", content=f"{demande}\n\n```python\n{code}\n```"),
        ),
    )


def default_prompts() -> tuple[BenchPrompt, ...]:
    """Les six cas de mesure, du plus court au plus long."""
    return (
        _cas(
            "division-zero",
            "Erreur d'exécution sur une liste vide",
            "Mon code plante avec ZeroDivisionError quand la liste est vide.",
            "def moyenne(notes):\n"
            "    return sum(notes) / len(notes)",
        ),
        _cas(
            "off-by-one",
            "Erreur de logique, décalage d'indice",
            "Mon test échoue : il manque toujours le dernier élément.",
            "def derniers(liste, n):\n"
            "    return liste[len(liste) - n:len(liste) - 1]",
        ),
        _cas(
            "mutable-default",
            "Piège classique de l'argument par défaut mutable",
            "Ma fonction garde les valeurs de l'appel précédent, je ne comprends pas.",
            "def ajouter(element, panier=[]):\n"
            "    panier.append(element)\n"
            "    return panier",
        ),
        _cas(
            "index-error",
            "IndexError dans une boucle",
            "J'ai une IndexError à la dernière itération de ma boucle.",
            "def paires(valeurs):\n"
            "    resultat = []\n"
            "    for i in range(len(valeurs)):\n"
            "        resultat.append((valeurs[i], valeurs[i + 1]))\n"
            "    return resultat",
        ),
        _cas(
            "recursion",
            "Récursion sans cas de base correct",
            "Ma fonction récursive dépasse la limite de récursion.",
            "def factorielle(n):\n"
            "    return n * factorielle(n - 1)",
        ),
        _cas(
            "comparaison-flottants",
            "Comparaison de flottants, prompt le plus long",
            "Mon test d'égalité échoue alors que les deux valeurs semblent identiques. "
            "J'ai essayé d'arrondir mais ça ne change rien, et je ne vois pas "
            "pourquoi le résultat affiché est pourtant le bon.",
            "def est_egal(a, b):\n"
            "    return a == b\n"
            "\n"
            "assert est_egal(0.1 + 0.2, 0.3)",
        ),
    )
