from pydantic import BaseModel
from typing import List

# Models Pydantic réponse pour RAG
class DatabaseCreationResponse(BaseModel):
    status: str
    message: str
    documents_count: int

class ChatResponse(BaseModel):
    answer: str
    sources: List[dict]

class ResetHistoryResponse(BaseModel):
    status: str
    message: str



# Modèls pyndatic réponse pour ML
class PrevisionPoint(BaseModel):
    """Un point de prévision"""
    date: str
    valeur: float

class PrevisionResponse(BaseModel):
    """Réponse avec les prévisions"""
    previsions: List[PrevisionPoint]
    valeurs_ajustees: List[PrevisionPoint]
    erreur_moyenne: float
    parametres: dict
    resume: dict