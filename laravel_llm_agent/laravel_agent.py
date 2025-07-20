import os
import json
import time
import fnmatch
import subprocess
import agent_extensions
import inspect
import shlex
import sys
import uuid
from langchain_community.document_loaders import TextLoader, DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma
# Importation mise à jour pour l'agent LLM
from langchain_ollama import OllamaLLM
from langchain.agents import AgentExecutor, create_react_agent
from langchain import hub
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from typing import Dict, Any, List
from typing import Optional
from langchain.callbacks.base import BaseCallbackHandler
from langchain_core.agents import AgentAction, AgentFinish
from langchain.tools.render import render_text_description
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage

llm: object = None

# --- Configuration ---
OLLAMA_AGENT_MODEL = "codellama:34b"  # Modèle pour le raisonnement de l'agent (ex: llama3, mistral, codellama:34b 13b 70b, mixtral:8x7b)
OLLAMA_EMBEDDING_MODEL = "mxbai-embed-large" # Modèle pour les embeddings (ex: nomic-embed-text, mxbai-embed-large)

PROJECT_ROOT = "/home/eric/projets_dev/laravel1"
DB_PATH = "/home/eric/projets_dev/laravel1/laravel_llm_agent/chroma_db"

print("DEBUG: Démarrage du script.")

# Chemin du fichier manifeste pour l'indexation incrémentielle
MANIFEST_FILE = os.path.join(DB_PATH, "_index_manifest.json")

# --- Variables globales pour les composants nécessaires aux outils et à l'indexation ---
# Elles seront initialisées lors du démarrage du script.
embeddings = OllamaEmbeddings(model=OLLAMA_EMBEDDING_MODEL)
# Ajustez chunk_size et chunk_overlap si nécessaire pour la pertinence et la vitesse
text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200) 
vectorstore: Chroma | None = None # Sera initialisé par create_vector_store
indexed_files_manifest: Dict[str, Any] = {} # Sera chargé/mis à jour par create_vector_store

# Règles d'exclusion/inclusion globales pour l'indexation
exclude_globs = [
    "vendor/**",
    "node_modules/**",
    "storage/**",
    ".git/**",
    ".idea/**",
    ".vscode/**",
    "public/build/**",
    "bootstrap/cache/**",
    
    # EXCLUSIONS SPÉCIFIQUES POUR L'AGENT
    "laravel_llm_agent/venv/**",
    "laravel_llm_agent/chroma_db/**",
    "laravel_llm_agent/__pycache__/**",

    "**/.DS_Store",
    "**/.env*",
    "**/tmp/**",
    "**/*.log",
    "**/*.sqlite",
    "**/*.md",
    "**/tests/**"
]
file_extensions_to_include = [
    "php", "js", "json", "blade.php", "scss", "css", "vue", "html", "xml", "yml"
]

class TaskStopped(Exception):
    """Exception raised when the user stops the current task with 's'."""
    pass

class ActionRejected(Exception):
    """Exception raised when the user rejects a single action with 'n'."""
    pass

class HumanApprovalCallbackHandler(BaseCallbackHandler):
    """Callback that handles Y/N/S user input."""
    def on_agent_action(self, action: AgentAction, **kwargs) -> None:
        #      il lève TaskStopped pour 's' et ActionRejected pour 'n')
        print(f"\n--- ACTION PLANIFIÉE ---\n"
              f"Outil       : {action.tool}\n"
              f"Arguments   : {action.tool_input}\n"
              f"--------------------------")
        response = input("Approuver [Y]es / Proposer autre chose [N]o / Stopper la tâche [S]top ? ")
        if response.lower() == 'y':
            print("--- Action approuvée. Exécution... ---")
            return
        elif response.lower() == 's':
            raise TaskStopped("Tâche stoppée par l'utilisateur.")
        elif response.lower() == 'n':
            raise ActionRejected("Action rejetée par l'utilisateur.")
        else: # On considère que toute autre réponse est un 'oui' pour éviter les blocages
            print("--- Entrée non reconnue. Action approuvée par défaut. Exécution... ---")
            return

# --- Outils ---

@tool
def read_file(path: str) -> str:
    """Read content from a file at the given path.
    The path should be relative to the PROJECT_ROOT.
    Example: 'app/Http/Controllers/UserController.php'.
    Don't add any extra text or explanation on path."""
    try:
        path = path.split(' ')[0].strip("'\"")
        full_path = os.path.join(PROJECT_ROOT, path)
        if not os.path.exists(full_path):
            return f"Error: File not found at {path}"
        if not os.path.isfile(full_path):
            return f"Error: {path} is not a file."
            
        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return f"File content of {path}:\n{content}"
    except Exception as e:
        return f"Error reading file {path}: {e}"

@tool
def create_or_update_file(path: str, instructions: str) -> str:
    """
    Writes or overwrites a file with custom code generated from instructions.
    DO NOT use this for creating standard Laravel files like controllers or models.
    Use this ONLY when you need to write specific, custom code content into a file.
    Don't add any extra text or explanation on path.
    """
    global llm, PROJECT_ROOT
    print(f"DEBUG: Outil 'create_or_update_file' appelé pour le chemin '{path}'")
    
    try:
        path = path.split(' ')[0].strip("'\"")
        # Crée un prompt spécifique pour la tâche de génération de code
        generation_prompt = f"""
        INSTRUCTION: Based on the following request, generate the complete, raw PHP code for the file located at '{path}'.
        Do not add any explanation, preamble, or markdown code fences like ```php or ```.
        Your response must be ONLY the raw code content itself.

        REQUEST: "{instructions}"
        """

        print("DEBUG: L'outil demande au LLM de générer le code...")
        generated_code = llm.invoke(generation_prompt)
        print("DEBUG: Code généré par le LLM.")

        # Écrit le code généré dans le fichier
        full_path = os.path.join(PROJECT_ROOT, path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(generated_code)

        # On peut optionnellement déclencher une ré-indexation ici si nécessaire
        index_my_changes() 
        
        return f"Fichier '{path}' créé/mis à jour avec succès à partir des instructions."

    except Exception as e:
        return f"Une erreur est survenue dans l'outil 'create_or_update_file': {e}"

@tool
def list_files_in_dir(path: str = ".") -> str:
    """List files and directories in the specified directory.
    The path should be relative to the PROJECT_ROOT.
    Example: 'app/Http/Controllers' or '.' for the project root.
    Don't add any extra text or explanation on path."""
    try:
        path = path.split(' ')[0].strip("'\"")
        full_path = os.path.join(PROJECT_ROOT, path)
        if not os.path.exists(full_path):
            return f"Error: Directory not found at {path}"
        if not os.path.isdir(full_path):
            return f"Error: {path} is not a directory."

        items = os.listdir(full_path)
        return f"Contents of {path}:\n" + "\n".join(items)
    except Exception as e:
        return f"Error listing directory {path}: {e}"

@tool
def search_codebase(query: str) -> str:
    """Search the codebase for relevant code snippets or information using a natural language query.
    This is useful for finding how certain functionalities are implemented,
    where a variable is defined, or examples of code patterns.
    Returns the top 5 most relevant code snippets.
    Example: "How is user authentication handled in Laravel?"
    Example: "Find all instances where the 'Product' model is used."
    """
    global vectorstore
    if vectorstore is None:
        return "ERROR: Codebase vector store is not initialized. Cannot perform search."
    try:
        # Perform similarity search
        results = vectorstore.similarity_search(query, k=5)
        
        if not results:
            return "No relevant code snippets found for your query."

        response_str = "Relevant code snippets:\n"
        for i, doc in enumerate(results):
            # Format the output for readability
            source_path = doc.metadata.get('source', 'Unknown Source')
            # Make path relative to PROJECT_ROOT for better display if it's absolute
            if source_path.startswith(PROJECT_ROOT):
                source_path = os.path.relpath(source_path, PROJECT_ROOT)

            response_str += f"--- Snippet {i+1} (Source: {source_path}, Line: {doc.metadata.get('start_index', 'N/A')}) ---\n"
            response_str += f"{doc.page_content}\n"
        return response_str
    except Exception as e:
        return f"An error occurred during codebase search: {e}"

# --- Fonction utilitaire pour compter les fichiers pertinents ---
def _count_files_to_load(project_root: str, exclude_globs: List[str], file_extensions_to_include: List[str]) -> int:
    """Counts the total number of files that will be loaded based on the current filters."""
    count = 0
    # Crée des chemins d'exclusion absolus pour une comparaison fiable
    abs_exclude_globs = [os.path.join(project_root, glob) for glob in exclude_globs]

    for root, _, files in os.walk(project_root):
        for file_name in files:
            full_path = os.path.join(root, file_name)

            # Compare le chemin absolu du fichier avec les exclusions absolues
            if any(fnmatch.fnmatch(full_path, glob) for glob in abs_exclude_globs):
                continue
            if not any(file_name.endswith(f".{ext}") for ext in file_extensions_to_include):
                continue
            count += 1
    return count

# --- Fonction utilitaire pour l'update incrémentielle ---
def _perform_incremental_update(
    vectorstore: Chroma,
    indexed_files_manifest: Dict[str, Any], # Nom correct ici
    project_root: str,
    manifest_file: str,
    text_splitter: RecursiveCharacterTextSplitter,
    exclude_globs_list: list,
    file_extensions_to_include_list: list
) -> bool:
    """Helper function to perform the incremental index update logic."""
    print("DEBUG: Démarrage de la mise à jour incrémentielle de l'index...")

    changes_made = False
    current_files_on_disk_mtimes: Dict[str, float] = {}
    abs_exclude_globs = [os.path.join(project_root, glob) for glob in exclude_globs_list]

    # 1. Collect current files on disk
    for root, _, files in os.walk(project_root):
        for file_name in files:
            full_path = os.path.join(root, file_name)

            if any(fnmatch.fnmatch(full_path, glob) for glob in abs_exclude_globs):
                continue
            if not any(file_name.endswith(f".{ext}") for ext in file_extensions_to_include_list):
                continue

            rel_path = os.path.relpath(full_path, project_root)
            try:
                current_files_on_disk_mtimes[rel_path] = os.path.getmtime(full_path)
            except FileNotFoundError:
                pass

    # 2. Find deleted files
    deleted_files = []
    # Utilisation du nom de variable correct ici
    for rel_path in list(indexed_files_manifest.keys()):
        if rel_path not in current_files_on_disk_mtimes:
            deleted_files.append(rel_path)

    # 3. Find new or updated files
    files_to_add_or_update = []
    for rel_path, current_mtime in current_files_on_disk_mtimes.items():
        # Et ici
        if rel_path not in indexed_files_manifest:
            files_to_add_or_update.append((rel_path, "add"))
        # Et ici
        elif indexed_files_manifest[rel_path].get("mtime") != current_mtime:
            files_to_add_or_update.append((rel_path, "update"))

    total_changes = len(deleted_files) + len(files_to_add_or_update)
    if total_changes == 0:
        print("DEBUG: Aucune modification détectée. L'index est déjà à jour.")
        return False

    print(f"DEBUG: {total_changes} changements détectés.")

    # 4. Process changes
    for rel_path in deleted_files:
        try:
            chroma_source_path = os.path.join(project_root, rel_path)
            vectorstore._collection.delete(where={"source": chroma_source_path})
            del indexed_files_manifest[rel_path] # Et ici
            changes_made = True
        except Exception as e:
            print(f"AVERTISSEMENT: Impossible de supprimer les embeddings pour {rel_path}: {e}")

    for rel_path, action in files_to_add_or_update:
        full_path = os.path.join(project_root, rel_path)
        try:
            if action == "update":
                vectorstore._collection.delete(where={"source": full_path})

            loader = TextLoader(full_path, encoding='utf-8')
            docs = loader.load()
            splits = text_splitter.split_documents(docs)

            vectorstore.add_documents(documents=splits)

            # Et ici
            indexed_files_manifest[rel_path] = {"mtime": current_files_on_disk_mtimes[rel_path]}
            changes_made = True
        except Exception as e:
            print(f"AVERTISSEMENT: Erreur lors du traitement du fichier '{rel_path}': {e}")
            if rel_path in indexed_files_manifest: # Et ici
                del indexed_files_manifest[rel_path] # Et ici

    if changes_made:
        vectorstore.persist()
        print(f"DEBUG: Base de données vectorielle mise à jour.")
        with open(manifest_file, 'w') as f:
            json.dump(indexed_files_manifest, f) # Et ici
        print(f"DEBUG: Manifeste de l'index mis à jour.")

    return changes_made

# --- Nouvel outil pour l'indexation déclenchée par l'utilisateur ---
@tool
def index_my_changes(dummy_input: Optional[str] = None) -> str:
    """
    Manually triggers an incremental update of the codebase index.
    Use this tool after you have manually modified files in the project.
    This tool does not require any input.
    """
    global vectorstore, indexed_files_manifest, PROJECT_ROOT, MANIFEST_FILE, text_splitter, exclude_globs, file_extensions_to_include

    if vectorstore is None:
        return "Erreur: La base de données vectorielle n'est pas initialisée."

    print("\nDEBUG: Commande utilisateur reçue: index_my_changes(). Démarrage de la mise à jour manuelle de l'index...")

    try:
        changes_made = _perform_incremental_update(
            vectorstore=vectorstore,
            indexed_files_manifest=indexed_files_manifest,
            project_root=PROJECT_ROOT,
            manifest_file=MANIFEST_FILE,
            text_splitter=text_splitter,
            exclude_globs_list=exclude_globs,
            file_extensions_to_include_list=file_extensions_to_include
        )
        if changes_made:
            return "Index du codebase mis à jour avec succès avec vos modifications."
        else:
            return "Aucune modification détectée dans le codebase. L'index est déjà à jour."
    except Exception as e:
        return f"Une erreur s'est produite lors de la mise à jour manuelle de l'index : {e}"

# --- Fonction principale de création/chargement de la base vectorielle ---
def create_vector_store(project_root: str, db_path: str, force_reindex: bool = False):
    # Déclaration des globales pour pouvoir les modifier
    global indexed_files_manifest, vectorstore 
    print(f"DEBUG: create_vector_store appelé pour {project_root}")

    # S'assure que le dossier DB_PATH existe pour le manifeste et ChromaDB
    os.makedirs(db_path, exist_ok=True)

    vectorstore_exists = os.path.exists(db_path) and os.listdir(db_path)

    # Tente de charger le manifeste existant si disponible et si pas de ré-indexation forcée
    if os.path.exists(MANIFEST_FILE) and not force_reindex:
        try:
            with open(MANIFEST_FILE, 'r') as f:
                indexed_files_manifest = json.load(f)
            print("DEBUG: Manifeste de l'index précédent chargé.")
        except json.JSONDecodeError as e:
            print(f"AVERTISSEMENT: Erreur de lecture du manifeste de l'index: {e}. Forçant la ré-indexation complète.")
            force_reindex = True # Manifeste corrompu, on force full re-index

    # Tente de charger la base de données vectorielle existante
    if vectorstore_exists and not force_reindex:
        try:
            print(f"DEBUG: Base de données vectorielle trouvée à '{db_path}'. Tentative de chargement...")
            vectorstore = Chroma(persist_directory=db_path, embedding_function=embeddings)
            if vectorstore._collection.count() == 0:
                print("DEBUG: Base de données vectorielle existante mais vide. Forçant la ré-indexation complète.")
                force_reindex = True
                vectorstore = None
            else:
                print(f"DEBUG: Base de données vectorielle chargée avec succès ({vectorstore._collection.count()} documents).")
        except Exception as e:
            print(f"AVERTISSEMENT: Impossible de charger la base de données vectorielle existante: {e}. Forçant la ré-indexation complète.")
            force_reindex = True
            vectorstore = None

    if force_reindex or vectorstore is None:
        print("DEBUG: Démarrage de l'indexation complète du codebase...")
        
        # 1. Compte le nombre total de fichiers à charger pour la progression
        total_files_to_load = _count_files_to_load(project_root, exclude_globs, file_extensions_to_include)
        print(f"DEBUG: Total de fichiers à charger et indexer : {total_files_to_load}")

        all_loaded_documents = []
        file_count_progress = 0
        for ext in file_extensions_to_include:
            if ext == "blade.php":
                current_glob = "**/*.blade.php"
            else:
                current_glob = f"**/*.{ext}"
            
            try:
                # On ne veut pas la barre de progression de DirectoryLoader ici, on gère la nôtre
                loader = DirectoryLoader(
                    path=project_root,
                    glob=current_glob,
                    loader_cls=TextLoader,
                    exclude=exclude_globs,
                    show_progress=False 
                )
                loaded_docs_for_glob = loader.load()
                all_loaded_documents.extend(loaded_docs_for_glob)
                # Mettre à jour la progression des fichiers chargés
                file_count_progress += len(loaded_docs_for_glob)
                # Utilise end='\r' pour la mise à jour sur la même ligne, puis flush
                print(f"DEBUG: Chargement des fichiers : {file_count_progress}/{total_files_to_load} complété.", end='\r', flush=True)
            except Exception as e:
                # Nouvelle ligne en cas d'erreur pour ne pas écraser l'erreur
                print(f"\nAVERTISSEMENT: Impossible de charger des documents avec le motif '{current_glob}': {e}")
        
        # S'assurer que le dernier message de chargement est propre
        if total_files_to_load > 0:
            print(f"\nDEBUG: Tous les {len(all_loaded_documents)} documents ({total_files_to_load} fichiers uniques) ont été chargés. Découpage en chunks...")
        else:
            print("\nDEBUG: Aucun document à charger. Vérifiez PROJECT_ROOT et les filtres de fichiers.")
            return None 

        splits = text_splitter.split_documents(all_loaded_documents)
        print(f"DEBUG: Découpé en {len(splits)} chunks.")
        
        print(f"DEBUG: Démarrage de l'indexation des chunks dans la base de données vectorielle Chroma...")
        
        try:
            # Initialise une instance Chroma vide ou écrase l'ancienne
            vectorstore = Chroma(embedding_function=embeddings, persist_directory=db_path)
            
            # Ajoute les documents par lots avec une barre de progression
            batch_size = 50 # Ajuste la taille du lot en fonction de ta RAM/performance
            total_chunks = len(splits)
            for i in range(0, total_chunks, batch_size):
                batch = splits[i:i + batch_size]
                vectorstore.add_documents(batch)
                # Met à jour la progression sur la même ligne
                print(f"DEBUG: Indexation des chunks : {min(i + batch_size, total_chunks)}/{total_chunks} complétée.", end='\r', flush=True)
            print("\nDEBUG: Tous les chunks ont été ajoutés.") # Nouvelle ligne après la progression finale

            # Construit et sauvegarde un nouveau manifeste pour une ré-indexation complète
            indexed_files_manifest.clear() # Vide l'ancien manifeste avant de le remplir
            for doc in all_loaded_documents: # Itère sur les documents originaux complets
                source_path = doc.metadata.get('source')
                if source_path:
                    rel_path = os.path.relpath(source_path, project_root)
                    try:
                        mtime = os.path.getmtime(source_path)
                        indexed_files_manifest[rel_path] = {"mtime": mtime}
                    except FileNotFoundError:
                        pass
            
            vectorstore.persist()
            print(f"DEBUG: Base de données vectorielle créée/mise à jour à '{db_path}'. Total documents dans Chroma: {vectorstore._collection.count()}.")
            
            with open(MANIFEST_FILE, 'w') as f:
                json.dump(indexed_files_manifest, f)
            print(f"DEBUG: Manifeste de l'index mis à jour à '{MANIFEST_FILE}'.")

            return vectorstore
        except Exception as e:
            print(f"\nERREUR DEBUG: Échec lors de la création/persistance de la base de données vectorielle: {e}")
            return None

    print("DEBUG: Le mode de mise à jour incrémentielle est actif via les outils (write_file et index_my_changes).")
    return vectorstore

# --- Initialisation du LLM et de l'Agent ---s
def initialize_agent():
    global llm
    print("DEBUG: Initialisation du LLM et de l'agent (mode ReAct final).")
    try:
        llm = OllamaLLM(model=OLLAMA_AGENT_MODEL)
    except Exception as e:
        print(f"ERREUR DEBUG: Impossible d'initialiser Ollama LLM: {e}")
        raise

    # On définit tous les outils que l'agent peut utiliser
    tools = [
        read_file, create_or_update_file, list_files_in_dir,
        search_codebase, index_my_changes
    ]

    # Construction de notre prompt système "ultime"
    system_prompt = """
You are an AI assistant specialized in Laravel development.
You have access to the following tools:
{tools}

Use the following format:

Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action

IMPORTANT RULES:
1. Be concise. After a successful action that fulfills the user's request, you MUST stop and provide a `Final Answer` summarizing what you did.
2. Do not perform extra steps like verification unless the user explicitly asks for them.
3. Your main goal is to successfully execute tools to accomplish the user's request.

Begin!

Question: {input}
Thought:{agent_scratchpad}
"""

    # Création du template de prompt final
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            ("human", "{input}"),
        ]
    ).partial(
        tools=render_text_description(tools),
        tool_names=", ".join([t.name for t in tools]),
    )

    # Il faut un import supplémentaire pour `render_text_description`
    # Assurez-vous d'avoir cette ligne en haut de votre script :
    # from langchain.tools.render import render_text_description

    agent = create_react_agent(llm, tools, prompt)
    
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
    )
    
    agent_executor.callbacks = [HumanApprovalCallbackHandler()]
    
    print("DEBUG: Agent initialisé avec succès (AVEC CONFIRMATION ET PROMPT FINAL).")
    return agent_executor

# --- Exécution ---
if __name__ == "__main__":
    print(f"DEBUG: Démarrage de l'exécution principale. Projet: {PROJECT_ROOT}")

    # S'assure que le dossier DB_PATH existe pour le manifeste et ChromaDB
    os.makedirs(DB_PATH, exist_ok=True)

    # PARTIE INDEXATION : initialise la base vectorielle.
    # Les variables globales 'vectorstore' et 'indexed_files_manifest' seront définies ici.
    print("DEBUG: Vérification/Création de l'index du codebase...")
    # force_reindex=True forcera une reconstruction complète de l'index
    # Utilise False si tu veux profiter de l'indexation incrémentielle après la première exécution
    vectorstore_result = create_vector_store(PROJECT_ROOT, DB_PATH, force_reindex=False) 
    
    if not vectorstore_result: # create_vector_store définit la globale 'vectorstore' directement maintenant
        print("ERREUR DEBUG: La base de données vectorielle n'a pas pu être créée. Impossible de continuer.")
        exit(1)
    
    # PARTIE INITIALISATION AGENT
    print("DEBUG: Initialisation de l'agent principal...")
    try:
        agent_executor = initialize_agent()
    except Exception as e:
        print(f"ERREUR DEBUG: Échec critique de l'initialisation de l'agent: {e}")
        exit(1)

    print("\nAgent Laravel prêt. Tapez 'exit' pour quitter.")

    # Initialize chat history
    tools_by_name = {tool.name: tool for tool in agent_executor.tools}
    chat_history = []

    while True:
        user_input = input("\nVotre requête pour le projet Laravel (ou 'exit') > ")
        if user_input.lower() == 'exit':
            break

        # La "mémoire à court terme" pour cette tâche, au bon format (une liste de Messages)
        agent_scratchpad = []
        
        # Boucle de tentatives pour une même requête
        while True:
            print("--- L'agent réfléchit... ---")
            
            # On passe le scratchpad à l'agent pour qu'il apprenne de ses erreurs
            response_stream = agent_executor.stream({
                "input": user_input,
                "chat_history": chat_history,
                "steps": agent_scratchpad # Le nom interne pour le scratchpad est 'steps'
            })

            planned_action = None
            final_answer = None
            
            try:
                for step in response_stream:
                    if "actions" in step and step["actions"]:
                        planned_action = step["actions"][0]
                        break 
                    elif "output" in step:
                        final_answer = step["output"]
            except Exception as e:
                print(f"L'agent n'a pas pu planifier d'action : {e}")
                break

            if planned_action:
                print(f"\n--- ACTION PLANIFIÉE ---\n"
                      f"Outil       : {planned_action.tool}\n"
                      f"Arguments   : {planned_action.tool_input}\n"
                      f"--------------------------")
                
                response = input("Approuver [Y]es / Proposer autre chose [N]o / Stopper la tâche [S]top ? ")

                if response.lower() == 'y':
                    print("--- Action approuvée. Exécution... ---")
                    try:
                        result = tools_by_name[planned_action.tool].invoke(planned_action.tool_input)
                        print("\n--- RÉSULTAT DE L'ACTION ---\n" + result + "\n----------------------------")
                        
                        # On ajoute l'action réussie à l'historique long terme
                        chat_history.extend([HumanMessage(content=user_input), AIMessage(content=f"Action réussie : {planned_action.tool} a retourné : {result}")])
                        print("Tâche terminée.")
                        break # Sortir de la boucle de tentatives
                    except Exception as e:
                        print(f"\nUNE ERREUR S'EST PRODUITE LORS DE L'EXÉCUTION: {e}")
                        break
                
                elif response.lower() == 'n':
                    print("--- Action rejetée. L'agent va proposer une alternative. ---")
                    # On construit la mémoire de l'échec dans le format attendu par l'agent
                    agent_scratchpad.append((planned_action, "Action rejetée par l'utilisateur. Je dois proposer un plan différent."))
                    continue # On relance la boucle de tentatives avec la mémoire de l'échec
                
                else: # 's' ou n'importe quoi d'autre
                    print("--- Tâche stoppée. L'agent attend une nouvelle instruction. ---")
                    break
            
            elif final_answer:
                print("\nRéponse de l'agent :")
                print(final_answer)
                chat_history.extend([HumanMessage(content=user_input), AIMessage(content=final_answer)])
                break
            else:
                print("L'agent n'a pas pu déterminer d'action à entreprendre.")
                break