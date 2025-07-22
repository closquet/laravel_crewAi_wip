# main.py

import os
import time
from dotenv import load_dotenv
load_dotenv()

from crewai import Crew, Process, Task
from agents import laravel_architect, file_master
# L'import des outils n'est plus nécessaire ici
# from tools import create_or_update_file_tool, read_file_tool, code_search_tool, reindex_file_tool
from embedding_manager import get_indexed_files_status, reindex_file, delete_file_from_index


# --- Configuration pour la synchronisation ---
LARAVEL_PROJECT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INCLUDED_EXTENSIONS = ['.php', '.js', '.vue', '.blade.php', '.json', '.md']
EXCLUDED_FOLDERS = ['vendor', 'node_modules', 'storage', 'public', '.git', 'laravel_llm_agent']

def synchronize_project_index():
    # ... (fonction inchangée)
    print("--- 🔄 Début de la synchronisation de l'index ---")
    start_time = time.time()
    
    indexed_files = get_indexed_files_status()
    print(f"ℹ️ {len(indexed_files)} fichiers actuellement dans l'index.")

    disk_files = {}
    for root, dirs, files in os.walk(LARAVEL_PROJECT_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_FOLDERS]
        for file in files:
            if any(file.endswith(ext) for ext in INCLUDED_EXTENSIONS):
                full_path = os.path.join(root, file)
                relative_path = os.path.relpath(full_path, LARAVEL_PROJECT_PATH)
                disk_files[relative_path] = os.path.getmtime(full_path)
    
    print(f"🔎 {len(disk_files)} fichiers pertinents trouvés sur le disque.")

    files_to_reindex = [fp for fp, mtime in disk_files.items() if mtime > indexed_files.get(fp, 0)]
    files_to_delete = [fp for fp in indexed_files if fp not in disk_files]

    if not files_to_reindex and not files_to_delete:
        print("✅ L'index est déjà à jour.")
    else:
        if files_to_reindex:
            print(f"\n--- {len(files_to_reindex)} fichier(s) à indexer/mettre à jour ---")
            for file_path in files_to_reindex:
                reindex_file(file_path)
        if files_to_delete:
            print(f"\n--- {len(files_to_delete)} fichier(s) à supprimer de l'index ---")
            for file_path in files_to_delete:
                delete_file_from_index(file_path)
    
    end_time = time.time()
    print(f"--- ✅ Synchronisation terminée en {end_time - start_time:.2f} secondes ---")


def main():
    synchronize_project_index()

    print("\n🤖 Assistant de développement Laravel activé.")
    print("Quelle est votre demande ? (tapez 'exit' pour quitter)")
    
    while True:
        user_request = input("> ")
        if user_request.lower() == 'exit':
            break

        # --- Définition des Tâches ---
        # Tâche de l'architecte : créer un plan détaillé
        analysis_and_planning_task = Task(
            description=f"Analyser la demande utilisateur '{user_request}' et l'état actuel du code pour produire un plan d'action détaillé. "
                        "Le plan doit inclure le chemin exact du fichier à créer ou modifier, et le contenu complet à y écrire.",
            expected_output="Un plan d'action textuel très détaillé, incluant le chemin du fichier et le contenu complet du code à écrire.",
            agent=laravel_architect,
            # Le contexte n'est plus nécessaire car c'est la première tâche
        )

        # Tâche du file_master : exécuter le plan de l'architecte
        execution_task = Task(
            description="Exécuter le plan fourni par l'Architecte Logiciel Senior en écrivant le code dans le fichier spécifié.",
            expected_output="Une confirmation que le fichier a été écrit avec succès.",
            agent=file_master,
            context=[analysis_and_planning_task],
            human_input=True,
        )

        # --- Création et Lancement du Crew ---
        laravel_crew = Crew(
            agents=[laravel_architect, file_master],
            tasks=[analysis_and_planning_task, execution_task],
            process=Process.sequential,
            verbose=True,
            max_rpm=15
        )

        print("\n🚀 Lancement du Crew pour traiter votre demande...")
        result = laravel_crew.kickoff()

        print("\n\n✅ Mission terminée !")
        print("Voici le résultat final :")
        print(result)
        print("\nQuelle est votre prochaine demande ? (tapez 'exit' pour quitter)")

if __name__ == "__main__":
    main()