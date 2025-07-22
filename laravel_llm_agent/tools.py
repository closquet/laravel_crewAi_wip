# tools.py
import os
import chromadb
from typing import Optional
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from langchain_ollama import OllamaEmbeddings
from chromadb import Documents, EmbeddingFunction, Embeddings
from embedding_manager import reindex_file

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def _get_safe_path(file_path: str) -> str:
    full_path = os.path.abspath(os.path.join(PROJECT_ROOT, file_path))
    if not full_path.startswith(PROJECT_ROOT):
        raise ValueError("Accès non autorisé en dehors du répertoire du projet.")
    return full_path

class OllamaEmbeddingFunction(EmbeddingFunction):
    def __init__(self, ollama_embeddings):
        self._ollama_embeddings = ollama_embeddings
    def __call__(self, input: Documents) -> Embeddings:
        return self._ollama_embeddings.embed_documents(input)

class CodeSearchInput(BaseModel):
    search_query: str = Field(description="La requête de recherche pour trouver des extraits de code pertinents.")

class ReadFileInput(BaseModel):
    file_path: str = Field(description="Le chemin relatif du fichier à lire dans le projet.")

class CreateOrUpdateFileInput(BaseModel):
    file_path: str = Field(description="Le chemin relatif du fichier à écrire dans le projet.")
    content: str = Field(description="Le contenu complet à écrire dans le fichier.")

class ReindexFileInput(BaseModel):
    file_path: str = Field(description="Le chemin relatif du fichier à ré-indexer.")

class CodeSearchTool(BaseTool):
    name: str = "Code Search Tool"
    description: str = "Recherche dans la base de code pour trouver des extraits pertinents."
    args_schema: type[BaseModel] = CodeSearchInput
    def _run(self, search_query: str) -> str:
        try:
            ollama_embedder = OllamaEmbeddings(model="mxbai-embed-large")
            embedding_function = OllamaEmbeddingFunction(ollama_embedder)
            client = chromadb.PersistentClient(path="./chroma_db")
            collection = client.get_collection(name="laravel_code", embedding_function=embedding_function)
            results = collection.query(query_texts=[search_query], n_results=5)
            if not results or not results.get('documents') or not results['documents'][0]:
                return f"Aucun résultat trouvé pour : '{search_query}'."
            return "\n".join(results['documents'][0])
        except Exception as e:
            return f"Erreur lors de la recherche dans ChromaDB: {e}"

class ReadFileTool(BaseTool):
    name: str = "Read File Tool"
    description: str = "Lit le contenu d'un fichier LOCAL spécifié. À n'utiliser que pour lire un fichier existant avant de le modifier."
    args_schema: type[BaseModel] = ReadFileInput
    def _run(self, file_path: str) -> str:
        try:
            safe_path = _get_safe_path(file_path)
            if not os.path.exists(safe_path):
                return f"Erreur: Le fichier '{file_path}' n'existe pas."
            with open(safe_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e: return f"Erreur lors de la lecture du fichier {file_path}: {e}"

class CreateOrUpdateFileTool(BaseTool):
    name: str = "Create or Update File Tool"
    description: str = "Crée ou met à jour un fichier. La ré-indexation est automatique."
    args_schema: type[BaseModel] = CreateOrUpdateFileInput
    def _run(self, file_path: str, content: str) -> str:
        try:
            safe_path = _get_safe_path(file_path)
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
            with open(safe_path, 'w', encoding='utf-8') as f: f.write(content)
            reindex_message = reindex_file(file_path)
            return f"Fichier {file_path} sauvegardé. Statut de l'index: {reindex_message}"
        except Exception as e: return f"Erreur lors de la sauvegarde du fichier {file_path}: {e}"

class ReindexFileTool(BaseTool):
    name: str = "Re-index File Tool"
    description: str = "Force la ré-indexation d'un fichier pour mettre à jour la base de connaissances."
    args_schema: type[BaseModel] = ReindexFileInput
    def _run(self, file_path: str) -> str:
        return reindex_file(file_path)

# On instancie les classes pour les exporter
code_search_tool = CodeSearchTool()
read_file_tool = ReadFileTool()
create_or_update_file_tool = CreateOrUpdateFileTool()
reindex_file_tool = ReindexFileTool()