# config.py

# --- Configuration des modèles Ollama ---
OLLAMA_AGENT_MODEL = "codellama:34b"  # Modèle pour le raisonnement de l'agent
OLLAMA_EMBEDDING_MODEL = "mxbai-embed-large" # Modèle pour les embeddings

# --- Configuration des chemins du projet ---
# Assurez-vous que ce chemin est correct
PROJECT_ROOT = "/home/eric/projets_dev/laravel1"
# Le sous-dossier pour la base de données de l'agent
AGENT_DB_DIR = "laravel_llm_agent"
DB_PATH = f"{PROJECT_ROOT}/{AGENT_DB_DIR}/chroma_db"
MANIFEST_FILE = f"{DB_PATH}/_index_manifest.json"

# --- Règles d'indexation pour le RAG ---
# Dossiers et fichiers à ignorer lors de l'indexation
EXCLUDE_GLOBS = [
    "vendor/**",
    "node_modules/**",
    "storage/**",
    ".git/**",
    ".idea/**",
    ".vscode/**",
    "public/build/**",
    "bootstrap/cache/**",
    f"{AGENT_DB_DIR}/**", # Exclut le dossier de l'agent lui-même
    "**/.DS_Store",
    "**/.env*",
    "**/tmp/**",
    "**/*.log",
    "**/*.sqlite",
    "**/*.md",
    "**/tests/**"
]

# Extensions de fichiers à inclure dans l'indexation
FILE_EXTENSIONS_TO_INCLUDE = [
    "php", "js", "json", "blade.php", "scss", "css", "vue", "html", "xml", "yml"
]