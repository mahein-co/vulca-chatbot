import psycopg2
from psycopg2 import sql
import os

# Configuration de la connexion
# Récupère l'URL de connexion depuis Render (format: postgresql://user:password@host:port/database)
DATABASE_URL = "postgresql://vulcadatabase_user:9uIX0rAN9j7yW5UQ9AorW99NWWkugKvF@dpg-d4ntu19r0fns73dl59dg-a.oregon-postgres.render.com/vulcadatabase"

def connect_with_url():
    """Connexion avec URL complète"""
    try:
        conn = psycopg2.connect(DATABASE_URL)
        print("✓ Connexion réussie avec URL")
        return conn
    except Exception as e:
        print(f"✗ Erreur de connexion: {e}")
        return None

def execute_query(conn, query):
    """Exécute une requête SELECT"""
    try:
        cursor = conn.cursor()
        cursor.execute(query)
        results = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
        cursor.close()
        return columns, results
    except Exception as e:
        print(f"✗ Erreur lors de l'exécution: {e}")
        return None, None

def list_tables(conn):
    """Liste toutes les tables de la base"""
    query = """
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public'
        ORDER BY table_name;
    """
    columns, results = execute_query(conn, query)
    if results:
        print("\n📋 Tables disponibles:")
        for row in results:
            print(f"  - {row[0]}")

def describe_table(conn, table_name):
    """Décrit la structure d'une table"""
    query = f"""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = '{table_name}'
        ORDER BY ordinal_position;
    """
    columns, results = execute_query(conn, query)
    if results:
        print(f"\n📊 Structure de la table '{table_name}':")
        for row in results:
            print(f"  {row[0]}: {row[1]} (nullable: {row[2]})")

def view_data(conn, table_name, limit=10):
    """Affiche les données d'une table"""
    query = f"SELECT * FROM {table_name} LIMIT {limit};"
    columns, results = execute_query(conn, query)
    if results:
        print(f"\n📦 Données de '{table_name}' (limite: {limit}):")
        print(f"Colonnes: {', '.join(columns)}")
        for row in results:
            print(row)

# Exemple d'utilisation
if __name__ == "__main__":
    # Connexion à la base
    conn = connect_with_url()  
    
    if conn:
        # Lister les tables
        list_tables(conn)
        
        # Décrire une table (remplacer 'votre_table' par le nom réel)
        # describe_table(conn, 'votre_table')
        
        # Voir les données d'une table
        # view_data(conn, 'votre_table', limit=5)
        
        # Requête personnalisée
        # columns, results = execute_query(conn, "SELECT * FROM votre_table WHERE condition")
        
        # Fermer la connexion
        conn.close()
        print("\n✓ Connexion fermée")