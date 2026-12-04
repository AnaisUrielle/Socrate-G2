"""Coût cumulé d'une session (tâche T2).

`Cost` est interne au gateway : il est renvoyé par `/sessions/{id}/cost` et lu
par l'équipe C pour calculer le coût par bug corrigé. Il ne fait pas partie des
contrats entre équipes (`contracts/`), donc aucun RFC n'est nécessaire.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Cost(BaseModel):
    """Consommation cumulée des appels modèle d'une session."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    calls: int = Field(default=0, ge=0)  # appels réussis
    failed_calls: int = Field(default=0, ge=0)  # appels en erreur
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0)
    avg_latency_ms: float = Field(default=0.0, ge=0)  # moyenne sur les appels réussis
