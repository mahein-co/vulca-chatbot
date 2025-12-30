.PHONY: help build up down restart logs clean test create-db chat health

# Couleurs pour le terminal
GREEN  := \033[0;32m
YELLOW := \033[0;33m
NC     := \033[0m

help: ## Afficher l'aide
	@echo "$(GREEN)Vulca Menabe RAG API - Commandes disponibles:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-15s$(NC) %s\n", $$1, $$2}'

build: ## Construire les images Docker
	@echo "$(GREEN)Construction des images Docker...$(NC)"
	docker-compose build

up: ## Démarrer tous les services
	@echo "$(GREEN)Démarrage des services...$(NC)"
	docker-compose up -d
	@echo "$(GREEN)Services démarrés! API disponible sur http://localhost:8000$(NC)"

down: ## Arrêter tous les services
	@echo "$(YELLOW)Arrêt des services...$(NC)"
	docker-compose down

restart: ## Redémarrer tous les services
	@echo "$(YELLOW)Redémarrage des services...$(NC)"
	docker-compose restart

logs: ## Voir les logs (API)
	docker-compose logs -f api

logs-all: ## Voir les logs de tous les services
	docker-compose logs -f

ps: ## Voir l'état des services
	docker-compose ps

clean: ## Nettoyer (arrêter et supprimer les volumes)
	@echo "$(YELLOW)Nettoyage complet...$(NC)"
	docker-compose down -v
	@echo "$(GREEN)Nettoyage terminé!$(NC)"

rebuild: clean build up ## Reconstruire complètement

shell: ## Accéder au shell du container API
	docker-compose exec api bash

db-shell: ## Accéder au shell PostgreSQL
	docker-compose exec postgres psql -U vulca_user -d vulca_menabe_db

create-db: ## Créer la base de données vectorielle
	@echo "$(GREEN)Création de la base de données vectorielle...$(NC)"
	curl -X POST http://localhost:8000/create-database

chat: ## Tester le chatbot (exemple)
	@echo "$(GREEN)Test du chatbot...$(NC)"
	curl -X POST http://localhost:8000/chat \
		-H "Content-Type: application/json" \
		-d '{"question": "Quel est le montant total?", "file_name": "test2.jpg"}'

health: ## Vérifier la santé de l'API
	@curl -s http://localhost:8000/health | python -m json.tool

backup-db: ## Sauvegarder la base PostgreSQL
	@echo "$(GREEN)Sauvegarde de la base de données...$(NC)"
	docker-compose exec postgres pg_dump -U vulca_user vulca_menabe_db > backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "$(GREEN)Sauvegarde terminée!$(NC)"

stats: ## Voir les statistiques des containers
	docker stats --no-stream

install: ## Installation locale (sans Docker)
	pip install -r requirements.txt

run-local: ## Lancer l'API localement (sans Docker)
	uvicorn main:app --reload --host 0.0.0.0 --port 8000

test-api: ## Tester tous les endpoints
	@echo "$(GREEN)Test du health check...$(NC)"
	@curl -s http://localhost:8000/health
	@echo "\n$(GREEN)Test de la page d'accueil...$(NC)"
	@curl -s http://localhost:8000/
	@echo "\n$(GREEN)Tests terminés!$(NC)"

docs: ## Ouvrir la documentation API
	@echo "$(GREEN)Documentation disponible sur:$(NC)"
	@echo "  - Swagger UI: http://localhost:8000/docs"
	@echo "  - ReDoc: http://localhost:8000/redoc"

# Valeurs par défaut
.DEFAULT_GOAL := help