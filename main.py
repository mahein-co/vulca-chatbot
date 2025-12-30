import gc
import time
import logging
import chromadb
import numpy as np
import pandas as pd
from chromadb.api.client import SharedSystemClient
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from datetime import datetime
from fastapi import FastAPI, HTTPException, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from utilities.utils import *
from schema.request.request import *
from schema.response.response import *

from typing import List

from dotenv import load_dotenv
import warnings

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
warnings.filterwarnings("ignore", message="numpy.dtype size changed")
warnings.filterwarnings("ignore", message="numpy.ufunc size changed")
load_dotenv()

app = FastAPI(title="Vulca Menabe RAG API", 
              description="API pour discuter avec vos données financières et pour générer des prévisions de chiffre d'affaires avec Exponential Smoothing",
              version="1.0.0")

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ml = APIRouter(prefix="/ml", tags=["Machine learning"])
rag = APIRouter(prefix="/rag", tags=["Système RAG"])

print("ML ROUTES:", ml.routes)
print("RAG ROUTES:", rag.routes)

# Endpoints
@app.get("/")
async def root():
    return {
        "message": "API Vulca Menabe RAG et ML",
        "version": "1.0.0",
        "success": True,
        "endpoints": {
            "/": "root de l'API Vulca Menabe",
            "/health": "GET - vérification que tous les services fonctionnent",
            "/api/rag/create-database": "POST - Créer la base de données vectorielle",
            "/api/rag/chat": "POST - Interroger le chatbot avec RAG",
            "/api/rag/reset-history": "POST - Effacer l'historique de discussion",
            "/api/ml/previsions": "POST - Previsions avec ML",
            "/api/ml/previsions-simple": "POST - Previsions simple avec ML"
        }
    }

@app.get("/health")
async def health_check():
    """Endpoint de vérification de santé"""
    return {"status": "healthy", "service": "Vulca Menabe API", "timestamp": datetime.now().isoformat()}

@rag.post("/create-database", response_model=DatabaseCreationResponse)
async def create_vector_database():
    try:
        logger.info("Suppression de l'ancienne database vector...")
        directory = "./vector_data"

        # Fermer toutes les instances existantes
        SharedSystemClient.clear_system_cache()

        # Forcer le garbage collector
        gc.collect()
        time.sleep(0.5)

        # supprimer le dossier physique
        clear_vector_data()

        # Petit délai pour s'assurer que tout est libéré
        time.sleep(0.5)

        logger.info("Chargement et division des documents...")
        documents = load_facture_postgres()
        docs = split_document(documents)
        
        logger.info("Création de la base de données vectorielle...")
        embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
        
        database = Chroma.from_documents(
            documents=docs,
            embedding=embeddings,
            persist_directory=directory,
            collection_name="facture_2025"
        )
        
        return DatabaseCreationResponse(
            status="success",
            message="Base de données vectorielle créée avec succès",
            documents_count=len(documents)
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la création: {str(e)}")

@rag.post("/chat", response_model=ChatResponse)
async def chat_with_rag(request: ChatRequest):
    """
    Endpoint pour interroger le chatbot avec RAG
    
    - **question**: La question à poser au chatbot
    - **session_id**: ID de session pour maintenir l'historique (optionnel)
    """
    try:
        question = request.question.strip()
        
        if not question:
            raise HTTPException(status_code=400, detail="La question ne peut pas être vide")
        
        chatbot = get_chatbot_instance()
        response = chatbot.chat(question, request.session_id)
        
        return ChatResponse(
            answer=response["answer"],
            sources=response["sources"]
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")


@rag.post("/reset-history", response_model=ResetHistoryResponse)
async def reset_chat_history(request: ResetHistoryRequest):
    """
    Endpoint pour effacer l'historique de discussion
    
    - **session_id**: ID de session à effacer (optionnel, par défaut "default")
    """
    try:
        chatbot = get_chatbot_instance()
        chatbot.reset_memory(request.session_id)
        
        return ResetHistoryResponse(
            status="success",
            message=f"Historique de discussion effacé pour la session '{request.session_id}'"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur: {str(e)}")
    

@ml.post("/previsions", response_model=PrevisionResponse)
async def generer_previsions(request: PrevisionRequest):
    """
    Générer des prévisions de CA avec le modèle Holt-Winters (Exponential Smoothing)
    
    - **ca_historique**: Liste des valeurs historiques de CA
    - **date_debut**: Date de début de l'historique (format YYYY-MM)
    - **horizon**: Nombre de périodes à prévoir
    - **trend**: Type de tendance ('add', 'mul', ou 'none')
    - **seasonal**: Type de saisonnalité ('add', 'mul', ou 'none')
    - **seasonal_periods**: Période saisonnière (ex: 12 pour mensuel)
    """
    try:
        # Convertir les paramètres None si nécessaire
        trend_param = None if request.trend == "none" else request.trend
        seasonal_param = None if request.seasonal == "none" else request.seasonal
        
        # Vérifier que nous avons assez de données pour la saisonnalité
        if seasonal_param and len(request.ca_historique) < 2 * request.seasonal_periods:
            raise HTTPException(
                status_code=400,
                detail=f"Au moins {2 * request.seasonal_periods} observations sont nécessaires pour une période saisonnière de {request.seasonal_periods}"
            )
        
        # Créer la série temporelle
        ca_array = np.array(request.ca_historique)
        
        # Créer les dates
        try:
            date_debut = pd.to_datetime(request.date_debut)
            dates = pd.date_range(
                date_debut, 
                periods=len(ca_array), 
                freq='ME'
            )
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Format de date invalide: {str(e)}"
            )
        
        # Créer et ajuster le modèle
        modele = ExponentialSmoothing(
            ca_array,
            trend=trend_param,
            seasonal=seasonal_param,
            seasonal_periods=request.seasonal_periods if seasonal_param else None
        )
        
        resultat = modele.fit()
        
        # Générer les prévisions
        previsions = resultat.forecast(steps=request.horizon)
        dates_futures = pd.date_range(
            dates[-1] + pd.DateOffset(months=1),
            periods=request.horizon,
            freq='ME'
        )
        
        # Valeurs ajustées (fitted values)
        fitted = resultat.fittedvalues
        
        # Calculer l'erreur moyenne absolue
        erreur = float(np.mean(np.abs(ca_array - fitted)))
        
        # Formater la réponse
        previsions_list = [
            PrevisionPoint(
                date=date.strftime('%Y-%m'),
                valeur=round(float(val), 2)
            )
            for date, val in zip(dates_futures, previsions)
        ]
        
        valeurs_ajustees_list = [
            PrevisionPoint(
                date=date.strftime('%Y-%m'),
                valeur=round(float(val), 2)
            )
            for date, val in zip(dates, fitted)
        ]
        
        # Résumé statistique
        resume = {
            "ca_moyen_historique": round(float(np.mean(ca_array)), 2),
            "ca_min_historique": round(float(np.min(ca_array)), 2),
            "ca_max_historique": round(float(np.max(ca_array)), 2),
            "ca_moyen_prevu": round(float(np.mean(previsions)), 2),
            "croissance_prevue": round(float((np.mean(previsions) - np.mean(ca_array[-6:])) / np.mean(ca_array[-6:]) * 100), 2)
        }
        
        return PrevisionResponse(
            previsions=previsions_list,
            valeurs_ajustees=valeurs_ajustees_list,
            erreur_moyenne=round(erreur, 2),
            parametres={
                "trend": request.trend,
                "seasonal": request.seasonal,
                "seasonal_periods": request.seasonal_periods,
                "horizon": request.horizon,
                "nb_observations": len(ca_array)
            },
            resume=resume
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la génération des prévisions: {str(e)}"
        )


@ml.post("/previsions-simple")
async def previsions_simple(
    ca_historique: List[float],
    horizon: int = 6
):
    """
    Endpoint simplifié pour générer des prévisions rapides
    avec les paramètres par défaut
    """
    request = PrevisionRequest(
        ca_historique=ca_historique,
        date_debut=datetime.now().strftime("%Y-%m"),
        horizon=horizon
    )
    return await generer_previsions(request)

app.include_router(ml, prefix="/api")
app.include_router(rag, prefix="/api")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)