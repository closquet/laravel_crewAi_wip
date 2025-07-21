# tools.py

import os
import chromadb
from langchain.tools import BaseTool

# --- Outils pour l'interaction avec les fichiers ---
# On s'assure que l'agent ne puisse pas sortir du dossier du projet Laravel
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def _get_safe_path(file_path: str) -> str:
    """Valide et retourne un chemin de fichier sécurisé."""
    full_path = os.path.abspath(os.path.join(PROJECT_ROOT, file_path))
    if not full_path.startswith(PROJECT_ROOT):
        raise ValueError("Accès non autorisé en dehors du répertoire du projet.")
    return full_path

# --- Définition des outils sous forme de classes ---

class CodeSearchTool(BaseTool):
    name: str = "Code Search Tool"
    description: str = (
        "Recherche dans la base de données vectorielle du code Laravel "
        "pour trouver des extraits pertinents à la requête. "
        "Utilisez ceci pour comprendre comment le code existant fonctionne."
    )

    def _run(self, query: str) -> str:
        try:
            client = chromadb.PersistentClient(path="./chroma_db")
            
            # Vérifie si la collection existe avant de l'utiliser
            existing_collections = [c.name for c in client.list_collections()]
            if "laravel_code" not in existing_collections:
                return (
                    "ERREUR CRITIQUE: La collection ChromaDB 'laravel_code' n'existe pas. "
                    "L'agent ne peut pas analyser le code. "
                    "Veuillez d'abord exécuter le script d'indexation du projet."
                )

            collection = client.get_collection("laravel_code")
            
            results = collection.query(
                query_texts=[query],
                n_results=5
            )

            if not results or not results.get('documents') or not results['documents'][0]:
                return f"Aucun résultat trouvé dans la base de code pour la requête : '{query}'."

            return "\n".join(results['documents'][0])
        except Exception as e:
            return f"Erreur inattendue lors de la recherche dans ChromaDB: {e}"

class ReadFileTool(BaseTool):
    name: str = "Read File Tool"
    description: str = "Lit le contenu complet d'un fichier LOCAL spécifié. Ne fonctionne pas avec des URLs."

    def _run(self, file_path: str) -> str:
        # Empêche l'agent d'essayer de lire des URLs
        if file_path.lower().startswith("http://") or file_path.lower().startswith("https://"):
            return "ERREUR: Cet outil ne peut lire que des fichiers locaux, pas des URLs."
        
        try:
            safe_path = _get_safe_path(file_path)
            with open(safe_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            return f"ERREUR: Le fichier '{file_path}' n'a pas été trouvé."
        except Exception as e:
            return f"Erreur lors de la lecture du fichier {file_path}: {e}"

class CreateOrUpdateFileTool(BaseTool):
    name: str = "Create or Update File Tool"
    description: str = "Crée un nouveau fichier ou met à jour un fichier existant avec le contenu fourni."

    def _run(self, file_path: str, content: str) -> str:
        try:
            safe_path = _get_safe_path(file_path)
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
            with open(safe_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"Fichier {file_path} sauvegardé avec succès."
        except Exception as e:
            return f"Erreur lors de la sauvegarde du fichier {file_path}: {e}"

# --- Instanciation des outils pour l'exportation ---
code_search_tool = CodeSearchTool()
read_file_tool = ReadFileTool()
create_or_update_file_tool = CreateOrUpdateFileTool()
