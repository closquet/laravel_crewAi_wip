# tools.py

import os
import chromadb
from langchain.tools import BaseTool

# Importez la nouvelle fonction du manager
from embedding_manager import reindex_file

# --- Fonction utilitaire pour la sécurité des chemins ---
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def _get_safe_path(file_path: str) -> str:
    """Valide et retourne un chemin de fichier sécurisé."""
    full_path = os.path.abspath(os.path.join(PROJECT_ROOT, file_path))
    if not full_path.startswith(PROJECT_ROOT):
        raise ValueError("Accès non autorisé en dehors du répertoire du projet.")
    return full_path

# --- Définition des outils ---

class CodeSearchTool(BaseTool):
    name: str = "Code Search Tool"
    description: str = "Recherche dans la base de code pour trouver des extraits pertinents."

    def _run(self, query: str) -> str:
        try:
            client = chromadb.PersistentClient(path="./chroma_db")
            collection = client.get_collection("laravel_code")
            results = collection.query(query_texts=[query], n_results=5)
            if not results or not results.get('documents') or not results['documents'][0]:
                return f"Aucun résultat trouvé pour : '{query}'."
            return "\n".join(results['documents'][0])
        except Exception as e:
            return f"Erreur lors de la recherche dans ChromaDB: {e}"

class ReadFileTool(BaseTool):
    name: str = "Read File Tool"
    description: str = "Lit le contenu d'un fichier LOCAL spécifié."

    def _run(self, file_path: str) -> str:
        if file_path.lower().startswith("http"):
            return "ERREUR: Cet outil ne peut lire que des fichiers locaux."
        try:
            safe_path = _get_safe_path(file_path)
            with open(safe_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            return f"Erreur lors de la lecture du fichier {file_path}: {e}"

class CreateOrUpdateFileTool(BaseTool):
    name: str = "Create or Update File Tool"
    description: str = "Crée ou met à jour un fichier. La ré-indexation est automatique."

    def _run(self, file_path: str, content: str) -> str:
        try:
            safe_path = _get_safe_path(file_path)
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
            with open(safe_path, 'w', encoding='utf-8') as f:
                f.write(content)
            reindex_message = reindex_file(file_path)
            return f"Fichier {file_path} sauvegardé. Statut de l'index: {reindex_message}"
        except Exception as e:
            return f"Erreur lors de la sauvegarde du fichier {file_path}: {e}"

class ReindexFileTool(BaseTool):
    name: str = "Re-index File Tool"
    description: str = "Force la ré-indexation d'un fichier pour mettre à jour la base de connaissances."

    def _run(self, file_path: str) -> str:
        return reindex_file(file_path)

# --- Instanciation des outils pour l'exportation ---
code_search_tool = CodeSearchTool()
read_file_tool = ReadFileTool()
create_or_update_file_tool = CreateOrUpdateFileTool()
reindex_file_tool = ReindexFileTool()