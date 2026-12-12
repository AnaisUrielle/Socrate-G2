"""Tests du banc de mesure (T6a).

Tout tourne avec le `FakeProvider` : ni GPU, ni serveur, ni clé d'API.
"""
from __future__ import annotations

import csv

import pytest

from contracts import FakeProvider, Message
from gateway.bench import (
    CSV_COLUMNS,
    BenchConfig,
    BenchPrompt,
    MemoryProbe,
    default_prompts,
    percentile,
    run_benchmark,
    summarize,
    write_csv,
)
from gateway.bench.prompts import PROMPT_SET_VERSION
from gateway.providers import BaseProvider, RawCompletion

UN_PROMPT = (
    BenchPrompt(
        id="cas-test",
        description="cas unique",
        messages=(Message(role="user", content="mon code plante"),),
    ),
)


# ----------------------------------------------------------------------
# Centiles
# ----------------------------------------------------------------------


def test_p50_et_p95_sur_des_valeurs_connues():
    valeurs = list(range(1, 101))  # 1..100
    assert percentile(valeurs, 50) == 50
    assert percentile(valeurs, 95) == 95
    assert percentile(valeurs, 100) == 100


def test_le_centile_est_une_valeur_reellement_observee():
    """Pas d'interpolation : on veut une latence qui a vraiment eu lieu."""
    assert percentile([10.0, 20.0], 50) in (10.0, 20.0)


def test_centile_sur_une_seule_valeur():
    assert percentile([42.0], 50) == 42.0
    assert percentile([42.0], 95) == 42.0


@pytest.mark.parametrize("centile", [0, -1, 101])
def test_centile_invalide_refuse(centile):
    with pytest.raises(ValueError):
        percentile([1.0, 2.0], centile)


def test_centile_sur_serie_vide_refuse():
    with pytest.raises(ValueError):
        percentile([], 50)


def test_summarize_donne_les_six_agregats():
    resume = summarize([10.0, 20.0, 30.0, 40.0])
    assert resume["n"] == 4
    assert resume["min_ms"] == 10.0
    assert resume["max_ms"] == 40.0
    assert resume["mean_ms"] == 25.0
    assert resume["p50_ms"] == 20.0


# ----------------------------------------------------------------------
# Chauffe et itérations
# ----------------------------------------------------------------------


class ProviderCompteur(BaseProvider):
    """Compte les appels reçus, pour vérifier l'exclusion de la chauffe."""

    def __init__(self, **kwargs):
        super().__init__(name="compteur", model="compteur-1", **kwargs)
        self.appels = 0

    def _call(self, messages, max_tokens, temperature) -> RawCompletion:
        self.appels += 1
        return RawCompletion(text="Et si tu regardais la dernière ligne ?",
                             input_tokens=12, output_tokens=8)


def test_les_appels_de_chauffe_sont_executes_mais_exclus():
    provider = ProviderCompteur()
    config = BenchConfig(warmup=3, iterations=5, quantization="q4_K_M")

    records = run_benchmark(provider, config, UN_PROMPT)

    assert provider.appels == 8, "3 chauffes + 5 mesures doivent être appelées"
    assert len(records) == 5, "seules les 5 mesures sont renvoyées"
    assert [r.iteration for r in records] == [1, 2, 3, 4, 5]


def test_sans_chauffe_tous_les_appels_sont_mesures():
    provider = ProviderCompteur()
    records = run_benchmark(provider, BenchConfig(warmup=0, iterations=4), UN_PROMPT)
    assert provider.appels == 4 and len(records) == 4


def test_chaque_prompt_est_mesure():
    provider = ProviderCompteur()
    config = BenchConfig(warmup=0, iterations=2)
    records = run_benchmark(provider, config, default_prompts())

    assert len(records) == len(default_prompts()) * 2
    assert {r.prompt_id for r in records} == {p.id for p in default_prompts()}


@pytest.mark.parametrize(
    "kwargs",
    [{"warmup": -1}, {"iterations": 0}, {"max_tokens": 0}, {"temperature": 5.0}],
)
def test_configuration_invalide_refusee(kwargs):
    with pytest.raises(ValueError):
        BenchConfig(**kwargs)


# ----------------------------------------------------------------------
# Contenu des mesures
# ----------------------------------------------------------------------


def test_les_champs_du_contrat_sont_repris():
    records = run_benchmark(
        FakeProvider(), BenchConfig(warmup=0, iterations=1, quantization="q8_0"),
        UN_PROMPT,
    )
    r = records[0]
    assert r.ok and r.error == ""
    assert r.quantization == "q8_0"
    assert r.profile == "slm"
    assert r.prompt_set_version == PROMPT_SET_VERSION
    assert r.input_tokens is not None and r.output_tokens is not None
    assert r.cost_usd == 0.0


def test_le_debit_est_calcule():
    records = run_benchmark(ProviderCompteur(), BenchConfig(warmup=0, iterations=1),
                            UN_PROMPT)
    r = records[0]
    attendu = r.output_tokens / (r.latency_ms / 1000.0)
    assert r.tokens_per_s == pytest.approx(attendu)


def test_le_run_id_est_partage_par_toute_la_campagne():
    records = run_benchmark(FakeProvider(), BenchConfig(warmup=0, iterations=3),
                            UN_PROMPT)
    assert len({r.run_id for r in records}) == 1


# ----------------------------------------------------------------------
# Échecs
# ----------------------------------------------------------------------


class ProviderIntermittent(BaseProvider):
    """Échoue une fois sur deux : la campagne ne doit pas s'arrêter."""

    def __init__(self):
        super().__init__(name="intermittent", model="x")
        self.appels = 0

    def _call(self, messages, max_tokens, temperature) -> RawCompletion:
        self.appels += 1
        if self.appels % 2 == 0:
            raise RuntimeError("le serveur a coupé")
        return RawCompletion(text="ok ?", input_tokens=5, output_tokens=2)


def test_un_appel_en_echec_est_enregistre_sans_interrompre():
    records = run_benchmark(ProviderIntermittent(),
                            BenchConfig(warmup=0, iterations=6), UN_PROMPT)

    assert len(records) == 6, "la campagne va jusqu'au bout"
    echoues = [r for r in records if not r.ok]
    assert len(echoues) == 3
    assert all(r.latency_ms is None and r.error for r in echoues)
    assert all("le serveur a coupé" in r.error for r in echoues)


# ----------------------------------------------------------------------
# CSV
# ----------------------------------------------------------------------


def test_le_csv_a_exactement_les_colonnes_attendues(tmp_path):
    records = run_benchmark(FakeProvider(), BenchConfig(warmup=0, iterations=2),
                            UN_PROMPT)
    chemin = write_csv(records, tmp_path / "resultats" / "bench.csv")

    with chemin.open(encoding="utf-8") as fichier:
        lecteur = csv.DictReader(fichier)
        assert tuple(lecteur.fieldnames or ()) == CSV_COLUMNS
        assert len(list(lecteur)) == 2


def test_le_csv_s_enrichit_sans_reecrire_l_entete(tmp_path):
    chemin = tmp_path / "bench.csv"
    config = BenchConfig(warmup=0, iterations=2)
    write_csv(run_benchmark(FakeProvider(), config, UN_PROMPT), chemin)
    write_csv(run_benchmark(FakeProvider(), config, UN_PROMPT), chemin)

    lignes = chemin.read_text(encoding="utf-8").strip().splitlines()
    assert len(lignes) == 5, "1 en-tête + 4 mesures"
    assert sum(1 for l in lignes if l.startswith("run_id")) == 1


def test_une_cellule_ne_peut_pas_devenir_une_formule(tmp_path):
    """Une valeur venant de la config ne doit pas s'exécuter dans un tableur.

    `quantization` et le nom du modèle viennent de `models.yaml` et de la
    ligne de commande : si l'un commence par `=`, Excel l'interpréterait
    comme une formule à l'ouverture du CSV.
    """
    config = BenchConfig(warmup=0, iterations=1,
                         quantization='=cmd|\' /c calc\'!A1')
    records = run_benchmark(FakeProvider(), config, UN_PROMPT)
    chemin = write_csv(records, tmp_path / "bench.csv")

    with chemin.open(encoding="utf-8") as fichier:
        ligne = next(csv.DictReader(fichier))
    assert ligne["quantization"].startswith("'"), "préfixe de formule non neutralisé"


@pytest.mark.parametrize("dangereux", ["=A1", "+1", "-1", "@SUM", "\tx", "\rx"])
def test_tous_les_prefixes_de_formule_sont_neutralises(dangereux):
    from gateway.bench.runner import _neutraliser

    assert _neutraliser(dangereux).startswith("'")


@pytest.mark.parametrize("sain", ["q4_K_M", "ollama:llama3", "", "12.5"])
def test_une_valeur_saine_n_est_pas_modifiee(sain):
    from gateway.bench.runner import _neutraliser

    assert _neutraliser(sain) == sain


def test_le_csv_ne_contient_ni_prompt_ni_reponse(tmp_path):
    """Le CSV reste léger et ne déverse pas de contenu."""
    records = run_benchmark(FakeProvider(), BenchConfig(warmup=0, iterations=1),
                            default_prompts()[:1])
    contenu = write_csv(records, tmp_path / "bench.csv").read_text(encoding="utf-8")

    assert "def moyenne" not in contenu
    assert "tuteur socratique" not in contenu


# ----------------------------------------------------------------------
# Sonde mémoire
# ----------------------------------------------------------------------


def test_sonde_desactivee_pour_un_provider_distant():
    sonde = MemoryProbe.disabled()
    assert sonde.vram_mb() is None and sonde.rss_mb() is None


def test_les_colonnes_memoire_restent_vides_sans_sonde(tmp_path):
    records = run_benchmark(FakeProvider(), BenchConfig(warmup=0, iterations=1),
                            UN_PROMPT, MemoryProbe.disabled())
    chemin = write_csv(records, tmp_path / "bench.csv")

    with chemin.open(encoding="utf-8") as fichier:
        ligne = next(csv.DictReader(fichier))
    assert ligne["vram_mb"] == "" and ligne["rss_mb"] == ""


def test_rss_d_un_pid_inexistant_vaut_none():
    from gateway.bench.metrics import read_process_rss_mb, read_tree_rss_mb

    assert read_process_rss_mb(999_999_999) is None
    assert read_tree_rss_mb(999_999_999) is None


def test_le_rss_de_l_arbre_inclut_les_processus_fils():
    """Ollama charge le modèle dans un fils : mesurer le seul parent sous-estime."""
    import os

    from gateway.bench.metrics import read_process_rss_mb, read_tree_rss_mb

    seul = read_process_rss_mb(os.getpid())
    arbre = read_tree_rss_mb(os.getpid())
    assert seul is not None and arbre is not None
    assert arbre >= seul


# ----------------------------------------------------------------------
# Prompts
# ----------------------------------------------------------------------


def test_les_identifiants_de_prompts_sont_uniques():
    identifiants = [p.id for p in default_prompts()]
    assert len(identifiants) == len(set(identifiants))


def test_chaque_prompt_porte_la_consigne_socratique():
    for prompt in default_prompts():
        assert prompt.messages[0].role == "system"
        assert "JAMAIS la solution" in prompt.messages[0].content
