"""Présent pour que la racine du dépôt soit importable depuis les tests.

Sans ce fichier, `pytest` lancé à la racine ne trouve pas les paquets
`contracts/` et `gateway/` : il n'ajoute au chemin d'import que le dossier du
fichier de test. Ce `conftest.py` vide suffit à corriger ça pour toutes les
équipes.
"""
