# Makefile para anemia-cnn-provenance (Ruta B)
# Uso: make <target>
# En Windows con Git Bash o WSL, usar: bash, GNU Make
# En PowerShell puro usar: docker compose ... directamente

.PHONY: help build up down ps logs ml-shell ml-jupyter ml-test backend-shell backend-test \
        lint format fix clean clean-all verify gpu adr-new uml-render

# === Default ===
help:
	@echo "anemia-cnn-provenance - Comandos disponibles:"
	@echo ""
	@echo "  Docker"
	@echo "    make build         - Build de todas las imagenes"
	@echo "    make up            - Levantar todos los servicios"
	@echo "    make down          - Detener todos los servicios"
	@echo "    make ps            - Listar servicios activos"
	@echo "    make logs          - Tail de logs"
	@echo ""
	@echo "  Servicio ml (Python/TF)"
	@echo "    make ml-shell      - Shell bash dentro del contenedor ml"
	@echo "    make ml-jupyter    - URL del Jupyter Lab"
	@echo "    make ml-test       - Ejecutar tests Python"
	@echo "    make gpu           - Verificar GPU dentro del contenedor"
	@echo ""
	@echo "  Servicio backend"
	@echo "    make backend-shell - Shell dentro del contenedor backend"
	@echo "    make backend-test  - Tests del backend"
	@echo ""
	@echo "  Calidad de codigo"
	@echo "    make lint          - Lint (black, isort, flake8)"
	@echo "    make format        - Formatear codigo"
	@echo "    make fix           - Formatear + lint"
	@echo ""
	@echo "  Verificacion"
	@echo "    make verify        - Verificacion completa: build + tests + lint"
	@echo ""
	@echo "  Mantenimiento"
	@echo "    make clean         - Limpiar caches Python"
	@echo "    make clean-all     - Limpiar todo + volumenes Docker"

# === Docker ===
build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

ps:
	docker compose ps

logs:
	docker compose logs -f --tail=100

# === Servicio ml ===
ml-shell:
	docker compose exec ml bash

ml-jupyter:
	docker compose exec -d ml jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root
	@echo "Jupyter Lab en http://localhost:8888 (token: ruta_b_dev)"

ml-test:
	docker compose exec ml pytest tests/ -v

gpu:
	docker compose exec ml python -c "import tensorflow as tf; print('TF', tf.__version__); print('GPUs:', tf.config.list_physical_devices('GPU'))"

# === Backend ===
backend-shell:
	docker compose exec backend bash

backend-test:
	docker compose exec backend pytest app/tests/ -v

# === Calidad ===
lint:
	docker compose exec ml black --check src/ tests/
	docker compose exec ml isort --check-only --profile black --line-length=100 src/ tests/
	docker compose exec ml flake8 src/ tests/ --max-line-length=100 --extend-ignore=E203,W503

format:
	docker compose exec ml black src/ tests/
	docker compose exec ml isort --profile black --line-length=100 src/ tests/

fix: format lint

# === Verificacion completa (lo que CI valida) ===
verify: build lint ml-test backend-test
	@echo ""
	@echo "OK: build + lint + tests pasaron"

# === Mantenimiento ===
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

clean-all: down clean
	docker compose down -v
	@echo "WARNING: volumenes Docker eliminados (incluyendo pgdata)"
