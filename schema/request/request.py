from pydantic import BaseModel, Field
from typing import Optional, List


# Requête pour RAG
class ChatRequest(BaseModel):
    question: str
    session_id: Optional[str] = "default"

class ResetHistoryRequest(BaseModel):
    session_id: Optional[str] = "default"




# Requête pour ML
class PrevisionRequest(BaseModel):
    """Requête pour générer des prévisions"""
    ca_historique: List[float] = Field(
        ..., 
        description="Liste des valeurs de CA historiques (au moins 24 valeurs pour saisonnalité mensuelle)",
        min_length=12
    )
    date_debut: str = Field(
        ..., 
        description="Date de début au format YYYY-MM (ex: 2023-01)",
        example="2023-01"
    )
    horizon: int = Field(
        default=6, 
        description="Nombre de périodes à prévoir",
        ge=1,
        le=24
    )
    trend: str = Field(
        default="add",
        description="Type de tendance: 'add' (additive), 'mul' (multiplicative), ou None",
        pattern="^(add|mul|none)$"
    )
    seasonal: str = Field(
        default="add",
        description="Type de saisonnalité: 'add' (additive), 'mul' (multiplicative), ou None",
        pattern="^(add|mul|none)$"
    )
    seasonal_periods: int = Field(
        default=12,
        description="Période saisonnière (12 pour mensuel, 4 pour trimestriel)",
        ge=2
    )

    class Config:
        json_schema_extra = {
            "example": {
                "ca_historique": [100, 105, 110, 115, 120, 125, 130, 135, 140, 145, 150, 155,
                                 160, 165, 170, 175, 180, 185, 190, 195, 200, 205, 210, 215],
                "date_debut": "2023-01",
                "horizon": 6,
                "trend": "add",
                "seasonal": "add",
                "seasonal_periods": 12
            }
        }
