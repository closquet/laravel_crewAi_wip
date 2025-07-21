# rag_handler.py

import os
import json
import fnmatch
from typing import List, Dict, Any, Optional

from langchain_community.document_loaders import TextLoader
from langchain_chroma import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings

import config

# NOUVELLE FONCTION UTILITAIRE : Pour lister tous les fichiers à indexer
def _get_files_to_index() -> List[str]:
    """Retourne une liste des chemins complets de tous les fichiers à indexer."""
    filepaths = []
    for root, _, files in os.walk(config.PROJECT_ROOT):
        # Exclure les répertoires spécifiés pour optimiser la recherche
        if any(fnmatch.fnmatch(root, os.path.join(config.PROJECT_ROOT, glob.replace("/**", ""))) for glob in config.EXCLUDE_GLOBS):
            continue
            
        for file in files:
            # Vérifier l'extension du fichier
            if not any(file.endswith(ext) for ext in config.FILE_EXTENSIONS_TO_INCLUDE):
                continue
            
            full_path = os.path.join(root, file)
            
            # Vérifier les motifs d'exclusion globaux
            if any(fnmatch.fnmatch(full_path, os.path.join(config.PROJECT_ROOT, glob)) for glob in config.EXCLUDE_GLOBS):
                continue

            filepaths.append(full_path)
    return filepaths

def perform_incremental_update(
    vectorstore: Chroma,
    embeddings: OllamaEmbeddings,
    text_splitter: RecursiveCharacterTextSplitter
):
    # ... (cette fonction ne change pas)
    print("DEBUG: Checking for file changes for incremental update...")
    try:
        with open(config.MANIFEST_FILE, 'r') as f:
            manifest = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        manifest = {}
    current_files = {}
    for root, _, files in os.walk(config.PROJECT_ROOT):
        if any(fnmatch.fnmatch(root, os.path.join(config.PROJECT_ROOT, glob.replace("/**", ""))) for glob in config.EXCLUDE_GLOBS):
            continue
        for file in files:
            if not any(file.endswith(ext) for ext in config.FILE_EXTENSIONS_TO_INCLUDE):
                continue
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, config.PROJECT_ROOT)
            if any(fnmatch.fnmatch(rel_path, glob) for glob in config.EXCLUDE_GLOBS):
                continue
            current_files[rel_path] = os.path.getmtime(full_path)
    files_to_add = {path: mtime for path, mtime in current_files.items() if path not in manifest or manifest[path] < mtime}
    files_to_remove = [path for path in manifest if path not in current_files]
    if not files_to_add and not files_to_remove:
        print("DEBUG: No file changes detected. Index is up to date.")
        return
    if files_to_remove:
        ids_to_delete = []
        for path in files_to_remove:
            source_path = os.path.join(config.PROJECT_ROOT, path)
            results = vectorstore.get(where={"source": source_path})
            ids_to_delete.extend(results['ids'])
            del manifest[path]
        if ids_to_delete:
            print(f"DEBUG: Removing {len(ids_to_delete)} chunks for {len(files_to_remove)} deleted files.")
            vectorstore.delete(ids=ids_to_delete)
    if files_to_add:
        print(f"DEBUG: Adding/updating {len(files_to_add)} files in the index.")
        for path, mtime in files_to_add.items():
            full_path = os.path.join(config.PROJECT_ROOT, path)
            if path in manifest:
                old_results = vectorstore.get(where={"source": full_path})
                if old_results['ids']:
                    vectorstore.delete(ids=old_results['ids'])
            loader = TextLoader(full_path, encoding='utf-8')
            docs = loader.load()
            splits = text_splitter.split_documents(docs)
            vectorstore.add_documents(splits)
            manifest[path] = mtime
    with open(config.MANIFEST_FILE, 'w') as f:
        json.dump(manifest, f)
    print("DEBUG: Incremental update complete. Manifest updated.")


# MODIFIÉ : La fonction principale appelle maintenant la mise à jour incrémentielle
def create_vector_store(
    embeddings: OllamaEmbeddings,
    text_splitter: RecursiveCharacterTextSplitter,
    force_reindex: bool = False
) -> Optional[Chroma]:
    print(f"DEBUG: Initializing vector store for project: {config.PROJECT_ROOT}")
    os.makedirs(config.DB_PATH, exist_ok=True)
    
    vectorstore: Optional[Chroma] = None

    can_load_db = os.path.exists(config.DB_PATH) and not force_reindex
    if can_load_db:
        try:
            vectorstore = Chroma(persist_directory=config.DB_PATH, embedding_function=embeddings)
            if vectorstore._collection.count() > 0:
                print(f"DEBUG: Existing vector store loaded with {vectorstore._collection.count()} documents.")
                perform_incremental_update(vectorstore, embeddings, text_splitter)
            else:
                force_reindex = True
        except Exception as e:
            print(f"WARNING: Failed to load Chroma DB, error: {e}. Forcing full re-index.")
            force_reindex = True
    
    # 👇 BLOC DE RÉ-INDEXATION COMPLÈTE ENTIÈREMENT REVU
    if force_reindex or vectorstore is None:
        print("DEBUG: Starting full codebase indexing...")
        
        # 1. Obtenir la liste et le compte total des fichiers
        files_to_process = _get_files_to_index()
        total_files = len(files_to_process)
        if total_files == 0:
            print("WARNING: No documents found to index.")
            vectorstore = Chroma.from_documents(documents=[], embedding=embeddings, persist_directory=config.DB_PATH)
            with open(config.MANIFEST_FILE, 'w') as f: json.dump({}, f)
            return vectorstore

        print(f"DEBUG: Found {total_files} files to process.")

        # 2. Charger les documents avec un compteur de progression
        all_docs = []
        for i, file_path in enumerate(files_to_process):
            try:
                loader = TextLoader(file_path, encoding='utf-8')
                all_docs.extend(loader.load())
                # Afficher la progression sur la même ligne
                print(f"DEBUG: Chargement des fichiers : {i + 1}/{total_files}", end='\r', flush=True)
            except Exception as e:
                print(f"\nWARNING: Skipping file {file_path} due to error: {e}")
        
        print("\nDEBUG: File loading complete.") # Nouvelle ligne pour la suite
        
        # 3. Découper et indexer comme avant
        print(f"DEBUG: Splitting {len(all_docs)} documents into chunks...")
        splits = text_splitter.split_documents(all_docs)
        print(f"DEBUG: Created {len(splits)} chunks. Indexing... (this may take a while)")

        print(f"DEBUG: Indexing {len(splits)} chunks... {i}/{len(splits)}", end='\r', flush=True)
        vectorstore = Chroma.from_documents(documents=splits, embedding=embeddings, persist_directory=config.DB_PATH)
        print("\nDEBUG: Indexing complete.")
        
        # 4. Créer le manifeste
        manifest = {os.path.relpath(doc.metadata['source'], config.PROJECT_ROOT): os.path.getmtime(doc.metadata['source']) for doc in all_docs}
        with open(config.MANIFEST_FILE, 'w') as f:
            json.dump(manifest, f)
            
        print(f"DEBUG: Indexing complete. {vectorstore._collection.count()} chunks stored.")

    return vectorstore