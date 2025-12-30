import os
import shutil
import logging
import chromadb
import psycopg2
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from fastapi import HTTPException
from langchain.schema import Document
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
from operator import itemgetter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Fonctions utilitaires
def load_facture_postgres():
    """Récupère toutes les factures depuis PostgreSQL"""
    DATABASE_URL = os.getenv("RENDER_DATABASE_URL")
    
    if not DATABASE_URL:
        raise ValueError("RENDER_DATABASE_URL non définie dans les variables d'environnement")
    
    conn = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT file_name, description, uploaded_at, is_ocr_processed, id
        FROM ocr_filesource
        WHERE description IS NOT NULL AND description != ''
    """)
    
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    
    documents = []
    for row in rows:
        file_name, description, uploaded_at, is_ocr_processed, file_id = row
        
        doc = Document(
            page_content=description,
            metadata={
                "file_name": file_name,
                "uploaded_at": str(uploaded_at),
                "is_ocr_processed": is_ocr_processed,
                "source_id": file_id
            }
        )
        documents.append(doc)
    
    if not documents:
        raise ValueError("Aucune donnée trouvée dans la table ocr_filesource!")
    
    return documents

def split_document(documents, chunk_size=1000, chunk_overlap=100):
    """Divise les documents en chunks"""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", " ", ""]
    )
    return text_splitter.split_documents(documents)


def clear_vector_data():
    """fonction qui supprime l'ancienne database vector et en créer une autre à jour"""
    directory = "./vector_data"

    # Si le dossier existe, le supprimer complètement
    if os.path.exists(directory):
        try:
            # Supprimer tout le dossier
            shutil.rmtree(directory)
            logger.info(f"Dossier {directory} supprimé avec succès")
        except Exception as e:
            logger.info(f"Erreur lors de la suppression : {e}")
            # En cas d'erreur, essayer de forcer la suppression
            try:
                shutil.rmtree(directory, ignore_errors=True)
            except:
                pass
    
    # Recréer le dossier avec les bonnes permissions
    os.makedirs(directory, exist_ok=True)
    logger.info("Dossier vector_data créé et prêt")


# Classe Chatbot
class Chatbot:
    def __init__(self):
        self.store = {}
        chroma_db_path = "./vector_data"
        
        self.embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
        
        self.vectorstore = Chroma(
            persist_directory=chroma_db_path,
            embedding_function=self.embeddings,
            collection_name="facture_2025"
        )
        
        self.llm = ChatOpenAI(model="gpt-4o", temperature=0.3)
        
        self.retriever = self.vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={
                "k": 4
            }
        )
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """Tu es un assistant spécialisé dans l'explication de factures.

Instructions:
- Explique clairement les montants et détails des factures
- Réponds de manière précise et factuelle
- Dis si l'information n'est pas disponible dans le contexte fourni
- Utilise un ton professionnel et amical

Contexte:
{context}"""),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{question}")
        ])
        
        def format_docs(docs):
            return "\n\n".join(doc.page_content for doc in docs)
        
        self.base_chain = (
            {
                "context": itemgetter("question") | self.retriever | format_docs,
                "question": itemgetter("question"),
                "chat_history": itemgetter("chat_history")
            }
            | self.prompt
            | self.llm
            | StrOutputParser()
        )
        
        self.conversational_chain = RunnableWithMessageHistory(
            self.base_chain,
            self.get_session_history,
            input_messages_key="question",
            history_messages_key="chat_history",
        )
    
    def get_session_history(self, session_id: str = "default") -> BaseChatMessageHistory:
        if session_id not in self.store:
            self.store[session_id] = ChatMessageHistory()
        return self.store[session_id]
    
    def chat(self, question: str, session_id: str = "default") -> dict:
        try:
            docs = self.retriever.invoke(question)
            
            response = self.conversational_chain.invoke(
                {"question": question},
                config={"configurable": {"session_id": session_id}}
            )
            
            return {
                "answer": response,
                "sources": [
                    {
                        "content": doc.page_content[:200] + "...",
                        "metadata": doc.metadata
                    } for doc in docs
                ]
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Erreur lors du chat: {str(e)}")
    
    def reset_memory(self, session_id: str = "default"):
        """Efface l'historique de discussion pour une session donnée"""
        if session_id in self.store:
            self.store[session_id].clear()

# Instance globale unique du chatbot
chatbot_instance = None

def get_chatbot_instance() -> Chatbot:
    """Récupère ou crée l'instance unique du chatbot"""
    global chatbot_instance
    if chatbot_instance is None:
        chatbot_instance = Chatbot()
    return chatbot_instance