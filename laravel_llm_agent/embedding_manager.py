# embedding_manager.py

from langchain.text_splitter import RecursiveCharacterTextSplitter, Language
from langchain_community.embeddings import OllamaEmbeddings
import chromadb
import os

# --- Configuration ---
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "laravel_code"

# --- Initialisation du modèle d'embedding ---
try:
    embeddings_model = OllamaEmbeddings(model="mxbai-embed-large")
except Exception as e:
    print(f"ERREUR: Impossible d'initialiser le modèle OllamaEmbeddings. Assurez-vous qu'Ollama est lancé. Erreur: {e}")
    embeddings_model = None

def get_indexed_files_status() -> dict:
    """
    Récupère l'état de tous les fichiers indexés dans ChromaDB.
    Retourne un dictionnaire { 'file_path': last_modified_timestamp }.
    """
    try:
        client = chromadb.PersistentClient(path=CHROMA_PATH)
        collection = client.get_collection(name=COLLECTION_NAME)
        
        # Récupère toutes les métadonnées
        results = collection.get(include=["metadatas"])
        
        indexed_files = {}
        if results['metadatas']:
            for metadata in results['metadatas']:
                source = metadata.get('source')
                last_modified = metadata.get('last_modified')
                if source:
                    # On garde la date la plus récente au cas où il y aurait des doublons
                    if source not in indexed_files or (last_modified and last_modified > indexed_files.get(source, 0)):
                        indexed_files[source] = last_modified
        return indexed_files
    except ValueError:
        # La collection n'existe pas encore
        return {}
    except Exception as e:
        print(f"Erreur lors de la récupération de l'état de l'index : {e}")
        return {}


def reindex_file(file_path: str) -> str:
    """
    Lit un fichier, supprime ses anciennes entrées, crée de nouveaux embeddings
    et les ajoute à la base avec la date de modification.
    """
    if not embeddings_model:
        return "ERREUR: Le modèle d'embedding n'est pas initialisé."

    print(f"🔄 Indexation de : {file_path}")
    
    full_path = os.path.abspath(os.path.join(PROJECT_ROOT, file_path))
    if not full_path.startswith(PROJECT_ROOT):
        return f"❌ ERREUR: Tentative d'indexer un fichier hors du projet : {file_path}"

    try:
        # On récupère la date de modification du fichier
        last_modified_time = os.path.getmtime(full_path)
        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        return delete_file_from_index(file_path)
    except Exception as e:
        return f"❌ ERREUR de lecture du fichier {file_path}: {e}"

    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    collection.delete(where={"source": file_path})

    text_splitter = RecursiveCharacterTextSplitter.from_language(
        language=Language.PHP, chunk_size=1000, chunk_overlap=100
    )
    chunks = text_splitter.split_text(content)

    if not chunks:
        return f"ℹ️ Fichier vide, aucune indexation."

    chunk_embeddings = embeddings_model.embed_documents(chunks)
    chunk_ids = [f"{file_path}_{i}" for i in range(len(chunks))]
    # On ajoute la date de modification dans les métadonnées
    metadata = [{"source": file_path, "last_modified": last_modified_time} for _ in chunks]

    collection.add(
        ids=chunk_ids,
        embeddings=chunk_embeddings,
        documents=chunks,
        metadatas=metadata
    )
    
    return f"✅ Fichier indexé ({len(chunks)} chunks)."


def delete_file_from_index(file_path: str) -> str:
    """
    Supprime tous les chunks associés à un fichier de l'index.
    """
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    try:
        collection = client.get_collection(name=COLLECTION_NAME)
        collection.delete(where={"source": file_path})
        message = f"🗑️ Fichier {file_path} supprimé de l'index."
        print(message)
        return message
    except ValueError:
        return f"ℹ️ La collection n'existe pas, aucune suppression nécessaire."
    except Exception as e:
        return f"❌ ERREUR lors de la suppression de {file_path} de l'index : {e}"