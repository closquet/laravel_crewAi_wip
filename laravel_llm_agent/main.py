# main.py

import os
import time
from crewai import Crew, Process, Task
from dotenv import load_dotenv
from agents import laravel_architect, file_master, planner_agent
from tools import create_or_update_file_tool, read_file_tool

# Import des fonctions de gestion de l'index
from embedding_manager import get_indexed_files_status, reindex_file, delete_file_from_index

# --- Configuration pour la synchronisation ---
LARAVEL_PROJECT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INCLUDED_EXTENSIONS = ['.php', '.js', '.vue', '.blade.php', '.json', '.md']
EXCLUDED_FOLDERS = ['vendor', 'node_modules', 'storage', 'public', '.git', 'laravel_llm_agent']


def synchronize_project_index():
    """
    Compare les fichiers du projet avec l'index ChromaDB et met à jour l'index
    pour les fichiers nouveaux, modifiés ou supprimés.
    """
    print("--- 🔄 Début de la synchronisation de l'index ---")
    start_time = time.time()
    
    # 1. Obtenir l'état de l'index actuel
    indexed_files = get_indexed_files_status()
    print(f"ℹ️ {len(indexed_files)} fichiers actuellement dans l'index.")

    # 2. Obtenir l'état des fichiers sur le disque
    disk_files = {}
    for root, dirs, files in os.walk(LARAVEL_PROJECT_PATH, topdown=True):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_FOLDERS]
        for file in files:
            if any(file.endswith(ext) for ext in INCLUDED_EXTENSIONS):
                full_path = os.path.join(root, file)
                relative_path = os.path.relpath(full_path, LARAVEL_PROJECT_PATH)
                disk_files[relative_path] = os.path.getmtime(full_path)
    
    print(f"🔎 {len(disk_files)} fichiers pertinents trouvés sur le disque.")

    # 3. Comparer et synchroniser
    files_to_reindex = []
    files_to_delete = []

    # Fichiers nouveaux ou modifiés
    for file_path, mtime in disk_files.items():
        if file_path not in indexed_files or mtime > indexed_files.get(file_path, 0):
            files_to_reindex.append(file_path)

    # Fichiers supprimés
    for file_path in indexed_files:
        if file_path not in disk_files:
            files_to_delete.append(file_path)

    if not files_to_reindex and not files_to_delete:
        print("✅ L'index est déjà à jour.")
        end_time = time.time()
        print(f"--- ✅ Synchronisation terminée en {end_time - start_time:.2f} secondes ---")
        return

    # Exécuter les mises à jour
    if files_to_reindex:
        print(f"\n--- {len(files_to_reindex)} fichier(s) à indexer/mettre à jour ---")
        for file_path in files_to_reindex:
            reindex_file(file_path)

    if files_to_delete:
        print(f"\n--- {len(files_to_delete)} fichier(s) à supprimer de l'index ---")
        for file_path in files_to_delete:
            delete_file_from_index(file_path)
    
    end_time = time.time()
    print(f"\n--- ✅ Synchronisation terminée en {end_time - start_time:.2f} secondes ---")


def main():
    # --- ÉTAPE CRUCIALE : SYNCHRONISATION AU DÉMARRAGE ---
    synchronize_project_index()
    # ----------------------------------------------------

    print("\n🤖 Assistant de développement Laravel activé.")
    print("Quelle est votre demande ? (tapez 'exit' pour quitter)")
    
    while True:
        user_request = input("> ")
        if user_request.lower() == 'exit':
            break

        # --- Définition des Tâches ---
        planning_task = Task(
            description=f"Analyser la demande de l'utilisateur : '{user_request}'.\n"
                        "Décomposer la demande en une série de tâches claires et précises.",
            expected_output="Un plan d'action détaillé, étape par étape.",
            agent=planner_agent,
        )

        analysis_task = Task(
            description="En utilisant le plan fourni, analysez la base de code Laravel actuelle.",
            expected_output="Un rapport d'analyse technique et des extraits de code pertinents.",
            agent=laravel_architect,
            context=[planning_task]
        )
        
        implementation_task = Task(
            description="En vous basant sur le plan et l'analyse, générez le code complet pour chaque modification.",
            expected_output="L'écriture des fichiers demandés, après validation humaine.",
            agent=file_master,
            context=[analysis_task],
            ask_human_input=True,
            tools=[create_or_update_file_tool, read_file_tool]
        )

        # --- Création et Lancement du Crew ---
        laravel_crew = Crew(
            agents=[planner_agent, laravel_architect, file_master],
            tasks=[planning_task, analysis_task, implementation_task],
            process=Process.sequential,
            verbose=True
        )

        print("\n🚀 Lancement du Crew pour traiter votre demande...")
        result = laravel_crew.kickoff()

        print("\n\n✅ Mission terminée !")
        print("Voici le résultat final :")
        print(result)
        print("\nQuelle est votre prochaine demande ? (tapez 'exit' pour quitter)")

if __name__ == "__main__":
    load_dotenv()
    main()