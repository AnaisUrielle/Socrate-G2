"""Agrégats et sonde mémoire.

Point important : **la mémoire à mesurer n'est pas celle du script**. Le
modèle est chargé par le serveur Ollama, dans un autre processus. On relève
donc la VRAM de la carte et la mémoire résidente du serveur, pas la nôtre.

Pour un provider distant (API), ces deux valeurs n'ont aucun sens : la sonde
renvoie `None` et les colonnes du CSV restent vides. Une case vide est une
information honnête, un zéro serait un mensonge.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean
from typing import Optional, Sequence

#: Délai maximum accordé à `nvidia-smi`. La sonde ne doit jamais bloquer la
#: campagne de mesure.
PROBE_TIMEOUT_S = 5.0


def percentile(valeurs: Sequence[float], centile: float) -> float:
    """Centile par rang le plus proche, convention usuelle pour des latences.

    `percentile(v, 50)` est la médiane, `percentile(v, 95)` la p95. Pas
    d'interpolation : la valeur renvoyée est toujours une mesure réellement
    observée, ce qui est préférable pour une latence.
    """
    if not valeurs:
        raise ValueError("aucune valeur à agréger")
    if not 0 < centile <= 100:
        raise ValueError("centile doit être dans ]0, 100]")
    ordonnees = sorted(valeurs)
    rang = max(1, -(-len(ordonnees) * centile // 100))  # plafond entier
    return float(ordonnees[int(rang) - 1])


def summarize(latences: Sequence[float]) -> dict[str, float]:
    """Agrégats d'une série de latences, en millisecondes."""
    if not latences:
        raise ValueError("aucune latence à agréger")
    return {
        "n": float(len(latences)),
        "min_ms": float(min(latences)),
        "p50_ms": percentile(latences, 50),
        "p95_ms": percentile(latences, 95),
        "max_ms": float(max(latences)),
        "mean_ms": float(fmean(latences)),
    }


@dataclass
class MemoryProbe:
    """Relève la mémoire du serveur de modèles, pas celle du banc.

    `enabled=False` pour un provider distant : les relevés renvoient `None`.
    """

    enabled: bool = True
    server_pid: Optional[int] = None

    @classmethod
    def for_local_model(cls) -> "MemoryProbe":
        return cls(enabled=True, server_pid=find_ollama_server_pid())

    @classmethod
    def disabled(cls) -> "MemoryProbe":
        return cls(enabled=False, server_pid=None)

    def vram_mb(self) -> Optional[float]:
        """VRAM utilisée sur la carte, en Mio. `None` si indisponible."""
        if not self.enabled:
            return None
        return read_gpu_memory_mb()

    def rss_mb(self) -> Optional[float]:
        """Mémoire résidente du serveur **et de ses fils**, en Mio.

        Indispensable : `ollama serve` ne charge pas le modèle lui-même, il
        lance un processus fils (`llama-server`) qui le porte. Mesurer le
        seul superviseur sous-estime la mémoire d'un ordre de grandeur.
        """
        if not self.enabled or self.server_pid is None:
            return None
        return read_tree_rss_mb(self.server_pid)


def find_ollama_server_pid() -> Optional[int]:
    """PID du processus `ollama serve`, lu dans /proc. `None` si absent."""
    proc = Path("/proc")
    if not proc.is_dir():
        return None
    for entree in proc.iterdir():
        if not entree.name.isdigit():
            continue
        try:
            cmdline = (entree / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue  # processus disparu ou illisible : on passe
        if len(cmdline) >= 2 and cmdline[0].endswith(b"ollama") and cmdline[1] == b"serve":
            return int(entree.name)
    return None


def read_process_rss_mb(pid: int) -> Optional[float]:
    """Mémoire résidente d'un processus, en Mio, lue dans /proc."""
    try:
        statut = Path(f"/proc/{int(pid)}/status").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    for ligne in statut.splitlines():
        if ligne.startswith("VmRSS:"):
            morceaux = ligne.split()
            if len(morceaux) >= 2 and morceaux[1].isdigit():
                return int(morceaux[1]) / 1024  # kio -> Mio
    return None


def read_children_map() -> dict[int, list[int]]:
    """Associe chaque PID parent à ses fils, d'après /proc."""
    enfants: dict[int, list[int]] = {}
    proc = Path("/proc")
    if not proc.is_dir():
        return enfants
    for entree in proc.iterdir():
        if not entree.name.isdigit():
            continue
        try:
            statut = (entree / "status").read_text(encoding="utf-8")
        except OSError:
            continue  # processus disparu entre-temps
        for ligne in statut.splitlines():
            if ligne.startswith("PPid:"):
                morceaux = ligne.split()
                if len(morceaux) >= 2 and morceaux[1].isdigit():
                    enfants.setdefault(int(morceaux[1]), []).append(int(entree.name))
                break
    return enfants


def read_tree_rss_mb(pid: int) -> Optional[float]:
    """Somme des RSS d'un processus et de toute sa descendance, en Mio."""
    racine = read_process_rss_mb(pid)
    if racine is None:
        return None

    enfants = read_children_map()
    total = racine
    a_visiter = list(enfants.get(int(pid), []))
    vus = {int(pid)}

    while a_visiter:
        courant = a_visiter.pop()
        if courant in vus:
            continue
        vus.add(courant)
        valeur = read_process_rss_mb(courant)
        if valeur is not None:
            total += valeur
        a_visiter.extend(enfants.get(courant, []))

    return total


def read_gpu_memory_mb() -> Optional[float]:
    """VRAM utilisée, via `nvidia-smi`. `None` sans carte NVIDIA.

    L'exécutable est appelé sans shell et avec une liste d'arguments fixe :
    rien de ce que fournit l'utilisateur n'entre dans la commande.
    """
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return None
    try:
        acheve = subprocess.run(  # noqa: S603 - arguments constants, sans shell
            [
                executable,
                "--query-gpu=memory.used",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if acheve.returncode != 0:
        return None
    premiere = acheve.stdout.strip().splitlines()
    if not premiere:
        return None
    try:
        return float(premiere[0].strip())
    except ValueError:
        return None
