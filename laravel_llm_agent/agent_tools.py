# agent_tools.py

import os
from typing import Optional

from langchain_core.tools import tool
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter

import config
import rag_handler

# --- Variables d'état injectées par main.py ---
vectorstore: Optional[Chroma] = None
# This line now works because OllamaEmbeddings is imported
embeddings: Optional[OllamaEmbeddings] = None
text_splitter: Optional[RecursiveCharacterTextSplitter] = None


def set_tools_dependencies(vs: Chroma, emb: OllamaEmbeddings, ts: RecursiveCharacterTextSplitter):
    """Injecte les dépendances dans ce module."""
    global vectorstore, embeddings, text_splitter
    vectorstore = vs
    embeddings = emb
    text_splitter = ts

# ... (le reste du fichier est correct et n'a pas besoin d'être modifié) ...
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
    """Creates a new file or completely overwrites an existing file with the provided content."""
    try:
        full_path = os.path.join(config.PROJECT_ROOT, path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        # On met à jour l'index après la modification
        if vectorstore and embeddings and text_splitter:
             rag_handler.perform_incremental_update(vectorstore, embeddings, text_splitter)
        return f"File '{path}' was successfully created/updated and the index has been updated."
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
    if vectorstore is None: return "ERROR: Vector store is not initialized."
    try:
        results = vectorstore.similarity_search(query, k=5)
        if not results: return "No relevant code snippets found."
        response = "Relevant code snippets found:\n\n"
        for i, doc in enumerate(results):
            source = os.path.relpath(doc.metadata.get('source', 'Unknown'), config.PROJECT_ROOT)
            response += f"--- Snippet {i+1} from '{source}' ---\n{doc.page_content}\n\n"
        return response
    except Exception as e:
        return f"Error during codebase search: {e}"

@tool
def index_project_files(dummy_input: Optional[str] = None) -> str:
    """
    Scans the entire project for new, modified, or deleted files and updates the knowledge base.
    Use this tool if you have manually changed files and need the agent to be aware of them.
    This tool does not require any input.
    """
    if vectorstore and embeddings and text_splitter:
        try:
            rag_handler.perform_incremental_update(vectorstore, embeddings, text_splitter)
            return "The project files have been successfully re-indexed."
        except Exception as e:
            return f"An error occurred during indexing: {e}"
    return "Error: Indexing components are not available."


# Exporte une liste de tous les outils définis dans ce module
all_tools = [read_file, create_or_update_file, list_files_in_dir, search_codebase, index_project_files]