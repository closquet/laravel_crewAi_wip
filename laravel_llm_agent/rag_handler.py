# rag_handler.py

import os
import json
import fnmatch
from typing import List, Dict, Any, Optional

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.vectorstores import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings

import config

def create_vector_store(
    embeddings: OllamaEmbeddings,
    text_splitter: RecursiveCharacterTextSplitter,
    force_reindex: bool = False
) -> Optional[Chroma]:
    """Charge ou crée la base de données vectorielle avec une logique incrémentielle."""
    print(f"DEBUG: Initializing vector store for project: {config.PROJECT_ROOT}")
    os.makedirs(config.DB_PATH, exist_ok=True)
    
    vectorstore: Optional[Chroma] = None

    can_load_db = os.path.exists(config.DB_PATH) and not force_reindex
    if can_load_db:
        try:
            vectorstore = Chroma(persist_directory=config.DB_PATH, embedding_function=embeddings)
            if vectorstore._collection.count() > 0:
                print(f"DEBUG: Existing vector store loaded with {vectorstore._collection.count()} documents.")
                # Ici, on pourrait ajouter la logique de mise à jour incrémentielle au démarrage
            else:
                force_reindex = True
        except Exception:
            print("WARNING: Failed to load existing vector store. Forcing full re-index.")
            force_reindex = True
    
    if force_reindex or vectorstore is None:
        print("DEBUG: Starting full codebase indexing...")
        
        docs = []
        for ext in config.FILE_EXTENSIONS_TO_INCLUDE:
            glob_pattern = f"**/*.{ext}"
            try:
                loader = DirectoryLoader(
                    path=config.PROJECT_ROOT, 
                    glob=glob_pattern, 
                    loader_cls=TextLoader,
                    exclude=config.EXCLUDE_GLOBS, 
                    show_progress=True, 
                    use_multithreading=True,
                    loader_kwargs={'encoding': 'utf-8'}
                )
                docs.extend(loader.load())
            except Exception as e:
                print(f"WARNING: Error loading files with pattern {glob_pattern}: {e}")

        if not docs:
            print("WARNING: No documents found to index. Creating an empty vector store.")
            vectorstore = Chroma.from_documents(documents=[], embedding=embeddings, persist_directory=config.DB_PATH)
            return vectorstore

        print(f"DEBUG: Splitting {len(docs)} documents into chunks...")
        splits = text_splitter.split_documents(docs)
        print(f"DEBUG: Created {len(splits)} chunks. Indexing... (this may take a while)")

        vectorstore = Chroma.from_documents(documents=splits, embedding=embeddings, persist_directory=config.DB_PATH)
        print(f"DEBUG: Indexing complete. {vectorstore._collection.count()} chunks stored.")

    return vectorstore