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
        Valide et résout un chemin de fichier pour s'assurer qu'il est dans le répertoire racine sécurisé.
        Retourne le chemin absolu et résolu si valide, sinon None.
        """
        # Résout le chemin absolu de la racine pour une comparaison sûre
        real_root_dir = os.path.realpath(self.root_dir)

        # Construit et résout le chemin absolu de la cible pour éviter les traversées de répertoire (../) et les liens symboliques.
        full_path = os.path.join(real_root_dir, file_path)
        real_full_path = os.path.realpath(full_path)

        # Vérifie que le chemin résolu de la cible est bien un sous-dossier/fichier du chemin racine résolu
        if not real_full_path.startswith(real_root_dir):
            return None

        return real_full_path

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

class AppendToFileToolInput(BaseModel):
    file_path: str = Field(..., description="Le chemin du fichier à modifier, relatif à la racine du projet.")
    content: str = Field(..., description="Le contenu à ajouter à la fin du fichier.")

class AppendToFileTool(FileSystemBaseTool):
    name: str = "Append to File"
    description: str = "Ajoute du contenu à la fin d'un fichier existant sans écraser son contenu. Idéal pour ajouter de nouvelles lignes de code."
    args_schema: Type[BaseModel] = AppendToFileToolInput

    def _run(self, file_path: str, content: str) -> str:
        path_to_append = self._validate_path(file_path)
        if not path_to_append:
            return "Erreur : Accès refusé. Le fichier est en dehors des limites du projet."
        
        try:
            with open(path_to_append, 'a', encoding='utf-8') as f:
                f.write(content)
            return f"Contenu ajouté avec succès au fichier '{file_path}'."
        except Exception as e:
            return f"Erreur lors de l'ajout au fichier : {e}"

class CodeEditorToolInput(BaseModel):
    file_path: str = Field(..., description="Le chemin du fichier à modifier.")
    code_to_insert: str = Field(..., description="Le bloc de code à insérer.")
    anchor: str = Field(..., description="Une ligne de code unique déjà présente dans le fichier qui servira de point de repère.")
    position: str = Field(..., description="Où insérer le code : 'before' (avant) ou 'after' (après) le point de repère.")

class CodeEditorTool(FileSystemBaseTool):
    name: str = "Edit Code"
    description: str = "Insère un bloc de code dans un fichier avant ou après une ligne de repère ('anchor'). C'est l'outil à privilégier pour modifier un fichier existant."
    args_schema: Type[BaseModel] = CodeEditorToolInput

    def _run(self, file_path: str, code_to_insert: str, anchor: str, position: str) -> str:
        path_to_edit = self._validate_path(file_path)
        if not path_to_edit:
            return "Erreur : Accès refusé. Le fichier est en dehors des limites du projet."

        try:
            with open(path_to_edit, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            anchor_index = -1
            for i, line in enumerate(lines):
                if anchor in line:
                    anchor_index = i
                    break
            
            if anchor_index == -1:
                return f"Erreur : Le point de repère '{anchor}' n'a pas été trouvé dans le fichier."

            # S'assurer que le code à insérer se termine par un retour à la ligne
            if not code_to_insert.endswith('\n'):
                code_to_insert += '\n'

            if position == 'before':
                lines.insert(anchor_index, code_to_insert)
            elif position == 'after':
                lines.insert(anchor_index + 1, code_to_insert)
            else:
                return "Erreur : La position doit être 'before' ou 'after'."

            with open(path_to_edit, 'w', encoding='utf-8') as f:
                f.writelines(lines)

            return f"Le code a été inséré avec succès dans '{file_path}'."
        except Exception as e:
            return f"Erreur lors de la modification du fichier : {e}"    

class AdvancedCodeEditorInput(BaseModel):
    file_path: str = Field(..., description="Le chemin relatif du fichier à modifier.")
    code_to_insert: str = Field(..., description="Le nouveau bloc de code à insérer.")
    context_block: str = Field(..., description="Un bloc de 2 à 3 lignes de code existant et unique qui servira de point de repère. Le nouveau code sera inséré après ce bloc.")

class AdvancedCodeEditorTool(FileSystemBaseTool):
    name: str = "Advanced Code Editor"
    description: str = "Insère un bloc de code dans un fichier après un bloc de contexte multi-lignes, garantissant une précision chirurgicale. C'est l'outil principal pour modifier du code."
    args_schema: Type[BaseModel] = AdvancedCodeEditorInput

    def _run(self, file_path: str, code_to_insert: str, context_block: str) -> str:
        path_to_edit = self._validate_path(file_path)
        if not path_to_edit:
            return "Erreur : Accès refusé."

        try:
            with open(path_to_edit, 'r', encoding='utf-8') as f:
                original_content = f.read()

            if context_block not in original_content:
                return f"Erreur : Le bloc de contexte n'a pas été trouvé dans le fichier."

            # Assurer un retour à la ligne pour une insertion propre
            if not code_to_insert.startswith('\n'):
                code_to_insert = '\n' + code_to_insert

            # Remplacer le bloc de contexte par lui-même + le nouveau code
            new_content = original_content.replace(context_block, context_block + code_to_insert)

            with open(path_to_edit, 'w', encoding='utf-8') as f:
                f.write(new_content)

            return f"Le code a été inséré avec succès dans '{file_path}'."
        except Exception as e:
            return f"Erreur lors de la modification du fichier : {e}"