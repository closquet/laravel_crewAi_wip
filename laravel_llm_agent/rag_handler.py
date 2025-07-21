# rag_handler.py

import os
import json
import fnmatch
from typing import List

from langchain_community.document_loaders import TextLoader
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings

import config

def _get_files_to_index() -> List[str]:
    """Retourne une liste des chemins complets de tous les fichiers à indexer, en excluant correctement les répertoires."""
    filepaths = []
    for root, dirs, files in os.walk(config.PROJECT_ROOT, topdown=True):
        dirs[:] = [d for d in dirs if not any(fnmatch.fnmatch(os.path.relpath(os.path.join(root, d), config.PROJECT_ROOT), glob) for glob in config.EXCLUDE_GLOBS)]
        for file in files:
            rel_path = os.path.relpath(os.path.join(root, file), config.PROJECT_ROOT)
            if any(fnmatch.fnmatch(rel_path, glob) for glob in config.EXCLUDE_GLOBS):
                continue
            if not any(file.endswith(ext) for ext in config.FILE_EXTENSIONS_TO_INCLUDE):
                continue
            filepaths.append(os.path.join(root, file))
    return filepaths

def perform_incremental_update(vectorstore: Chroma, embeddings: OllamaEmbeddings, text_splitter: RecursiveCharacterTextSplitter):
    # ... (cette fonction est complexe, nous la laissons pour une future amélioration si besoin)
    # Pour l'instant, nous nous fions à la ré-indexation complète qui est plus simple et fiable.
    print("DEBUG: Incremental update check skipped for now. Re-run with a clean DB for updates.")
    pass

def create_vector_store(embeddings: OllamaEmbeddings, text_splitter: RecursiveCharacterTextSplitter, force_reindex: bool = False):
    print(f"DEBUG: Initializing vector store for project: {config.PROJECT_ROOT}")
    os.makedirs(config.DB_PATH, exist_ok=True)
    
    vectorstore = None
    if os.path.exists(config.DB_PATH) and not force_reindex:
        print("DEBUG: Loading existing vector store...")
        vectorstore = Chroma(persist_directory=config.DB_PATH, embedding_function=embeddings)
    
    if force_reindex or vectorstore is None or vectorstore._collection.count() == 0:
        print("DEBUG: Starting full codebase indexing...")
        files_to_process = _get_files_to_index()
        total_files = len(files_to_process)
        if total_files == 0:
            print("WARNING: No documents found to index. Check your config.py.")
            return Chroma.from_documents(documents=[], embedding=embeddings, persist_directory=config.DB_PATH)

        print(f"DEBUG: Found {total_files} files to process.")
        all_docs = []
        for i, file_path in enumerate(files_to_process):
            try:
                loader = TextLoader(file_path, encoding='utf-8')
                all_docs.extend(loader.load())
                print(f"DEBUG: Chargement des fichiers : {i + 1}/{total_files}", end='\r', flush=True)
            except Exception as e:
                print(f"\nWARNING: Skipping file {file_path} due to error: {e}")
        
        print("\nDEBUG: File loading complete.")
        print(f"DEBUG: Splitting {len(all_docs)} documents into chunks...")
        splits = text_splitter.split_documents(all_docs)
        
        print(f"DEBUG: Creating {len(splits)} chunks. Indexing... (this may take a while)")
        
        # 👇 BLOC D'INDEXATION CORRIGÉ AVEC BARRE DE PROGRESSION
        vectorstore = Chroma(persist_directory=config.DB_PATH, embedding_function=embeddings)
        batch_size = 50  # Ajoute les documents par lots de 50
        for i in range(0, len(splits), batch_size):
            batch = splits[i:i + batch_size]
            vectorstore.add_documents(batch)
            print(f"DEBUG: Indexation des chunks : {min(i + batch_size, len(splits))}/{len(splits)}", end='\r', flush=True)

        print("\nDEBUG: Indexing complete.")
        # Le manifest n'est plus nécessaire car nous simplifions la logique à une ré-indexation complète
        if os.path.exists(config.MANIFEST_FILE):
             os.remove(config.MANIFEST_FILE)
            
    return vectorstore