# Fichier : src/mycrew/tools/file_system_tools.py

import os
from typing import Type, List
from pydantic import BaseModel, Field
from crewai.tools import BaseTool

# --- Base de nos outils pour partager la logique de sécurité ---
class FileSystemBaseTool(BaseTool):
    """
    Outil de base pour les opérations sur les fichiers.
    Il contient la logique de validation des chemins.
    """
    # On stocke le chemin racine du projet autorisé
    root_dir: str = Field(..., description="Le répertoire racine dans lequel l'outil est autorisé à opérer.")

    def _validate_path(self, file_path: str) -> str | None:
        """
        Valide un chemin de fichier pour s'assurer qu'il est dans le répertoire racine.
        Retourne le chemin absolu si valide, sinon None.
        """
        # Construit le chemin absolu de la cible
        full_path = os.path.abspath(os.path.join(self.root_dir, file_path))
        
        # Vérifie que le chemin de la cible est bien un sous-dossier/fichier du chemin racine
        if not full_path.startswith(os.path.abspath(self.root_dir)):
            return None
            
        return full_path

# --- Outil pour lister les fichiers ---
class ListFilesToolInput(BaseModel):
    directory: str = Field(default=".", description="Le dossier à lister, relatif à la racine du projet.")

class ListFilesTool(FileSystemBaseTool):
    name: str = "List Files"
    description: str = "Liste les fichiers et dossiers dans un répertoire spécifié du projet."
    args_schema: Type[BaseModel] = ListFilesToolInput

    def _run(self, directory: str) -> List[str] | str:
        path_to_list = self._validate_path(directory)
        if not path_to_list:
            return "Erreur : Accès refusé. Le répertoire est en dehors des limites du projet."
        
        try:
            return os.listdir(path_to_list)
        except Exception as e:
            return f"Erreur lors du listage du répertoire : {e}"

# --- Outil pour lire les fichiers ---
class ReadFileToolInput(BaseModel):
    file_path: str = Field(..., description="Le chemin du fichier à lire, relatif à la racine du projet.")

class ReadFileTool(FileSystemBaseTool):
    name: str = "Read File"
    description: str = "Lit le contenu d'un fichier spécifié dans le projet."
    args_schema: Type[BaseModel] = ReadFileToolInput

    def _run(self, file_path: str) -> str:
        path_to_read = self._validate_path(file_path)
        if not path_to_read:
            return "Erreur : Accès refusé. Le fichier est en dehors des limites du projet."
        
        try:
            with open(path_to_read, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            return f"Erreur lors de la lecture du fichier : {e}"

# --- Outil pour écrire/créer les fichiers ---
class WriteFileToolInput(BaseModel):
    file_path: str = Field(..., description="Le chemin du fichier à écrire, relatif à la racine du projet.")
    content: str = Field(default="", description="Le contenu à écrire dans le fichier. Vide pour créer un fichier vide.")

class WriteFileTool(FileSystemBaseTool):
    name: str = "Write File"
    description: str = "Crée, écrit ou écrase un fichier dans le projet. Fournis un contenu vide pour créer un fichier vide."
    args_schema: Type[BaseModel] = WriteFileToolInput

    def _run(self, file_path: str, content: str) -> str:
        path_to_write = self._validate_path(file_path)
        if not path_to_write:
            return "Erreur : Accès refusé. Le fichier est en dehors des limites du projet."
            
        try:
            # Crée les dossiers parents s'ils n'existent pas
            os.makedirs(os.path.dirname(path_to_write), exist_ok=True)
            with open(path_to_write, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"Fichier '{file_path}' écrit avec succès."
        except Exception as e:
            return f"Erreur lors de l'écriture du fichier : {e}"