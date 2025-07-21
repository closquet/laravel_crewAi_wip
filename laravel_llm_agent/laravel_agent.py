import os
import json
import fnmatch
from typing import Dict, Any, List, Optional

# --- Imports LangChain & Community ---
from langchain_community.document_loaders import TextLoader, DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.llms.ollama import Ollama
from langchain.agents import AgentExecutor, create_react_agent
from langchain import hub
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from langchain.callbacks.base import BaseCallbackHandler
from langchain_core.agents import AgentAction
from langchain.tools.render import render_text_description
from langchain_core.messages import HumanMessage, AIMessage

# --- Configuration ---
OLLAMA_AGENT_MODEL = "codellama:34b"  # Modèle pour le raisonnement (ex: llama3, codellama:34b)
OLLAMA_EMBEDDING_MODEL = "mxbai-embed-large" # Modèle pour les embeddings (ex: nomic-embed-text, mxbai-embed-large)

PROJECT_ROOT = "/home/eric/projets_dev/laravel1"
DB_PATH = "/home/eric/projets_dev/laravel1/laravel_llm_agent/chroma_db"
MANIFEST_FILE = os.path.join(DB_PATH, "_index_manifest.json")

print("DEBUG: Démarrage du script.")

# --- Variables globales initialisées au démarrage ---
llm: Ollama
embeddings = OllamaEmbeddings(model=OLLAMA_EMBEDDING_MODEL)
text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
vectorstore: Optional[Chroma] = None
indexed_files_manifest: Dict[str, Any] = {}

# Règles d'exclusion/inclusion globales pour l'indexation
exclude_globs = [
    "vendor/**", "node_modules/**", "storage/**", ".git/**", ".idea/**",
    ".vscode/**", "public/build/**", "bootstrap/cache/**", "laravel_llm_agent/**",
    "**/.DS_Store", "**/.env*", "**/tmp/**", "**/*.log", "**/*.sqlite",
    "**/*.md", "**/tests/**"
]
file_extensions_to_include = [
    "php", "js", "json", "blade.php", "scss", "css", "vue", "html", "xml", "yml"
]

# --- Exceptions personnalisées pour le contrôle du flux ---

class TaskStopped(Exception):
    """Exception levée quand l'utilisateur stoppe la tâche avec 's'."""
    pass

class ActionRejected(Exception):
    """Exception levée quand l'utilisateur rejette une action avec 'n'."""
    pass

# --- Callback pour la confirmation utilisateur ---

class HumanApprovalCallbackHandler(BaseCallbackHandler):
    """
    Callback qui intercepte chaque action de l'agent et demande la confirmation
    de l'utilisateur avant son exécution.
    """
    def on_agent_action(self, action: AgentAction, **kwargs) -> None:
        print(f"\n--- ACTION PLANIFIÉE ---\n"
              f"Outil       : {action.tool}\n"
              f"Arguments   : {action.tool_input}\n"
              f"--------------------------")
        
        response = ""
        while response.lower() not in ['y', 'n', 's']:
            response = input("Approuver [Y]es / Proposer autre chose [N]o / Stopper la tâche [S]top ? ")

        if response.lower() == 'y':
            print("--- Action approuvée. Exécution... ---")
            return
        elif response.lower() == 'n':
            raise ActionRejected("Action rejetée par l'utilisateur. L'agent doit proposer une alternative.")
        elif response.lower() == 's':
            raise TaskStopped("Tâche stoppée par l'utilisateur.")

# --- Outils de l'Agent ---

@tool
def read_file(path: str) -> str:
    """
    Reads the complete content of a file at a given relative path.
    The path must be a single, clean relative path from the project root.
    Example of a valid path: 'app/Http/Controllers/UserController.php'.
    """
    try:
        full_path = os.path.join(PROJECT_ROOT, path)
        if not os.path.exists(full_path):
            return f"Error: File not found at {path}"
        if not os.path.isfile(full_path):
            return f"Error: {path} is not a file."
            
        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return f"File content of {path}:\n---\n{content}\n---"
    except Exception as e:
        return f"Error reading file {path}: {e}"

@tool
def create_or_update_file(path: str, content: str) -> str:
    """
    Creates a new file or completely overwrites an existing file with the provided content.
    You must provide the *entire and final* code or text content for the file.
    This tool does not modify files; it replaces them.
    The 'content' argument should be the full, raw source code to be written.
    It will automatically re-index the file after the operation.
    """
    try:
        full_path = os.path.join(PROJECT_ROOT, path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Déclenche la ré-indexation du fichier modifié
        index_my_changes() 
        
        return f"File '{path}' was successfully created/updated."
    except Exception as e:
        return f"Error in 'create_or_update_file' for path {path}: {e}"

@tool
def list_files_in_dir(path: str = ".") -> str:
    """
    Lists all files and subdirectories in a specified directory.
    The path must be a single, clean relative path from the project root.
    Use '.' to list the contents of the project root.
    Example of a valid path: 'app/Http/Controllers'.
    """
    try:
        full_path = os.path.join(PROJECT_ROOT, path)
        if not os.path.exists(full_path):
            return f"Error: Directory not found at {path}"
        if not os.path.isdir(full_path):
            return f"Error: {path} is not a directory."

        items = os.listdir(full_path)
        return f"Contents of directory '{path}':\n" + "\n".join(items)
    except Exception as e:
        return f"Error listing directory {path}: {e}"

@tool
def search_codebase(query: str) -> str:
    """
    Searches the codebase for relevant code snippets using a natural language query.
    Useful for finding how functionalities are implemented or where variables are defined.
    Returns the top 5 most relevant snippets.
    Example: "How is user authentication handled?".
    """
    global vectorstore
    if vectorstore is None:
        return "ERROR: Vector store is not initialized. Cannot search."
    try:
        results = vectorstore.similarity_search(query, k=5)
        if not results:
            return "No relevant code snippets found for the query."

        response_str = "Relevant code snippets found:\n\n"
        for i, doc in enumerate(results):
            source_path = os.path.relpath(doc.metadata.get('source', 'Unknown'), PROJECT_ROOT)
            response_str += f"--- Snippet {i+1} from '{source_path}' ---\n"
            response_str += f"{doc.page_content}\n\n"
        return response_str
    except Exception as e:
        return f"Error during codebase search: {e}"

@tool
def index_my_changes(dummy_input: Optional[str] = None) -> str:
    """
    Manually triggers an incremental update of the codebase index.
    Call this if you suspect the index is out of date after file modifications.
    This tool does not require any input.
    """
    global vectorstore, indexed_files_manifest, text_splitter
    if vectorstore is None:
        return "Error: Vector store is not initialized."

    print("\nDEBUG: User triggered manual re-index...")
    try:
        # La logique de mise à jour est maintenant dans la fonction de démarrage,
        # mais on peut la forcer ici au besoin. Pour l'instant, on se contente de
        # re-vérifier l'état.
        create_vector_store(PROJECT_ROOT, DB_PATH, force_reindex=False, from_tool=True)
        return "Codebase index successfully updated with the latest changes."
    except Exception as e:
        return f"An error occurred during manual index update: {e}"

# --- Logique d'indexation (RAG) ---

def _count_files_to_load(project_root: str) -> int:
    """Compte les fichiers à charger selon les règles d'inclusion/exclusion."""
    count = 0
    abs_exclude_paths = [os.path.join(project_root, glob.replace("/**", "")) for glob in exclude_globs]

    for root, dirs, files in os.walk(project_root):
        # Exclure des répertoires entiers
        dirs[:] = [d for d in dirs if os.path.join(root, d) not in abs_exclude_paths]
        
        for file_name in files:
            full_path = os.path.join(root, file_name)
            if any(fnmatch.fnmatch(full_path, os.path.join(project_root, glob)) for glob in exclude_globs):
                continue
            if not any(file_name.endswith(f".{ext}") for ext in file_extensions_to_include):
                continue
            count += 1
    return count
    
def create_vector_store(project_root: str, db_path: str, force_reindex: bool = False, from_tool: bool = False):
    """Charge ou crée la base de données vectorielle avec une logique incrémentielle."""
    global vectorstore, indexed_files_manifest
    
    if not from_tool:
        print(f"DEBUG: Initializing vector store for project: {project_root}")
    os.makedirs(db_path, exist_ok=True)

    # --- Chargement du manifeste et de la DB existante ---
    can_load_manifest = os.path.exists(MANIFEST_FILE) and not force_reindex
    if can_load_manifest:
        try:
            with open(MANIFEST_FILE, 'r') as f:
                indexed_files_manifest = json.load(f)
        except json.JSONDecodeError:
            print("WARNING: Corrupt manifest file. Forcing full re-index.")
            force_reindex = True

    if os.path.exists(db_path) and not force_reindex:
        try:
            vectorstore = Chroma(persist_directory=db_path, embedding_function=embeddings)
            if vectorstore._collection.count() > 0:
                if not from_tool:
                    print(f"DEBUG: Existing vector store loaded with {vectorstore._collection.count()} documents.")
            else:
                force_reindex = True # DB vide, on re-indexe
        except Exception as e:
            print(f"WARNING: Failed to load existing vector store: {e}. Forcing full re-index.")
            force_reindex = True
            
    # --- Logique d'indexation complète (si nécessaire) ---
    if force_reindex or vectorstore is None:
        print("DEBUG: Starting full codebase indexing...")
        total_files = _count_files_to_load(project_root)
        print(f"DEBUG: Found {total_files} files to index.")
        
        # Utilisation de DirectoryLoader avec nos filtres
        docs = []
        for ext in file_extensions_to_include:
            glob_pattern = f"**/*.{ext}"
            loader = DirectoryLoader(
                path=project_root, glob=glob_pattern, loader_cls=TextLoader,
                exclude=exclude_globs, show_progress=True, use_multithreading=True,
                loader_kwargs={'encoding': 'utf-8'}
            )
            docs.extend(loader.load())

        if not docs:
            print("WARNING: No documents found to index. Agent knowledge will be limited.")
            # Crée une DB vide pour éviter les erreurs
            vectorstore = Chroma.from_documents(documents=[], embedding=embeddings, persist_directory=db_path)
            return

        print(f"DEBUG: Splitting {len(docs)} documents into chunks...")
        splits = text_splitter.split_documents(docs)
        print(f"DEBUG: Created {len(splits)} chunks. Indexing...")

        # Création de la DB Chroma à partir des chunks
        vectorstore = Chroma.from_documents(documents=splits, embedding=embeddings, persist_directory=db_path)
        
        # Mise à jour du manifeste
        indexed_files_manifest.clear()
        for doc in docs:
            source_path = doc.metadata.get('source')
            if source_path:
                try:
                    rel_path = os.path.relpath(source_path, project_root)
                    indexed_files_manifest[rel_path] = {"mtime": os.path.getmtime(source_path)}
                except FileNotFoundError: continue
        
        with open(MANIFEST_FILE, 'w') as f:
            json.dump(indexed_files_manifest, f)

        print(f"DEBUG: Indexing complete. {vectorstore._collection.count()} chunks stored.")
    
    # --- Logique d'indexation incrémentielle (si pas de ré-indexation complète) ---
    else:
        # Cette logique peut être affinée pour s'exécuter ici au démarrage
        # Pour l'instant, elle est déclenchée par les outils
        if not from_tool:
            print("DEBUG: Incremental update check will be triggered by tools like 'create_or_update_file'.")

# --- Initialisation de l'Agent ---

def initialize_agent():
    """Initialise le LLM, le prompt, les outils et l'AgentExecutor."""
    global llm
    print("DEBUG: Initializing LLM and ReAct agent...")
    try:
        llm = Ollama(model=OLLAMA_AGENT_MODEL)
    except Exception as e:
        print(f"CRITICAL ERROR: Could not initialize Ollama LLM: {e}")
        raise

    tools = [read_file, create_or_update_file, list_files_in_dir, search_codebase, index_my_changes]
    
    # On récupère un template de prompt ReAct éprouvé
    prompt = hub.pull("hwchase17/react-chat")
    
    # On modifie le prompt pour y inclure nos instructions spécifiques et la mémoire
    prompt.template = """
You are a helpful and expert Laravel AI assistant. Your goal is to assist the user with their development tasks by using the available tools.

TOOLS:
------
You have access to the following tools:
{tools}

RESPONSE FORMAT:
-----------------
To use a tool, please use the following format: