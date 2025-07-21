# agent_tools.py

import os
from typing import Optional

from langchain_core.tools import tool
from langchain_community.vectorstores import Chroma

import config
# Note : Pour éviter une dépendance circulaire complexe, l'appel à la mise à jour de l'index
# se contente de retourner un message. La logique de mise à jour est gérée au redémarrage
# ou pourrait être complexifiée avec un état partagé.

# --- Variable d'état pour le VectorStore ---
# Elle sera initialisée par le script principal (main.py)
vectorstore: Optional[Chroma] = None

def set_tools_dependencies(vs: Chroma):
    """Injecte les dépendances (le vectorstore) dans ce module."""
    global vectorstore
    vectorstore = vs

# --- Définition des outils ---

@tool
def read_file(path: str) -> str:
    """
    Reads the complete content of a file at a given relative path.
    The path must be a single, clean relative path from the project root.
    Example of a valid path: 'app/Http/Controllers/UserController.php'.
    """
    try:
        full_path = os.path.join(config.PROJECT_ROOT, path)
        if not os.path.isfile(full_path):
            return f"Error: {path} is not a file or does not exist."
        with open(full_path, 'r', encoding='utf-8') as f:
            return f"File content of {path}:\n---\n{f.read()}\n---"
    except Exception as e:
        return f"Error reading file {path}: {e}"

@tool
def create_or_update_file(path: str, content: str) -> str:
    """
    Creates a new file or completely overwrites an existing file with the provided content.
    You must provide the *entire and final* code or text content for the file.
    """
    try:
        full_path = os.path.join(config.PROJECT_ROOT, path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"File '{path}' was successfully created/updated. The index will update on next restart."
    except Exception as e:
        return f"Error creating/updating file {path}: {e}"

@tool
def list_files_in_dir(path: str = ".") -> str:
    """
    Lists all files and subdirectories in a specified directory.
    The path must be a single, clean relative path from the project root.
    Use '.' to list the contents of the project root.
    """
    try:
        full_path = os.path.join(config.PROJECT_ROOT, path)
        if not os.path.isdir(full_path):
            return f"Error: {path} is not a directory or does not exist."
        items = os.listdir(full_path)
        return f"Contents of directory '{path}':\n" + "\n".join(items)
    except Exception as e:
        return f"Error listing directory {path}: {e}"

@tool
def search_codebase(query: str) -> str:
    """
    Searches the codebase for relevant code snippets using a natural language query.
    Useful for finding how functionalities are implemented or where variables are defined.
    """
    if vectorstore is None:
        return "ERROR: Vector store is not initialized. Cannot search."
    try:
        results = vectorstore.similarity_search(query, k=5)
        if not results:
            return "No relevant code snippets found."
        response = "Relevant code snippets found:\n\n"
        for i, doc in enumerate(results):
            source = os.path.relpath(doc.metadata.get('source', 'Unknown'), config.PROJECT_ROOT)
            response += f"--- Snippet {i+1} from '{source}' ---\n{doc.page_content}\n\n"
        return response
    except Exception as e:
        return f"Error during codebase search: {e}"

# Exporte une liste de tous les outils définis dans ce module
all_tools = [read_file, create_or_update_file, list_files_in_dir, search_codebase]