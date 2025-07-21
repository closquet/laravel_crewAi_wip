from crewai import Crew, Process, Task
from dotenv import load_dotenv
from agents import laravel_architect, file_master, planner_agent
from tools import create_or_update_file_tool, read_file_tool

# Charge les variables d'environnement (OPENAI_API_KEY)
load_dotenv()

def main():
    print("🤖 Assistant de développement Laravel activé.")
    print("Quelle est votre demande ?")
    user_request = input("> ")

    # --- Définition des Tâches ---

    # Tâche 1: Planification par le chef de projet
    planning_task = Task(
        description=(
            "Analyser la demande de l'utilisateur : '{request}'.\n"
            "Décomposer la demande en une série de tâches claires et précises pour les développeurs.\n"
            "Le plan doit inclure : quels fichiers analyser, quels fichiers créer ou modifier, et une idée générale du code à ajouter.\n"
            "Déléguez l'analyse du code existant à l'Architecte Logiciel."
        ).format(request=user_request),
        expected_output="Un plan d'action détaillé, étape par étape, pour répondre à la demande.",
        agent=planner_agent,
    )

    # Tâche 2: Analyse par l'architecte
    analysis_task = Task(
        description=(
            "En utilisant le plan fourni, analysez la base de code Laravel actuelle. "
            "Identifiez les fichiers pertinents et extrayez le contexte nécessaire pour effectuer les modifications demandées."
        ),
        expected_output="Un rapport d'analyse technique et des extraits de code pertinents pour guider le développeur.",
        agent=laravel_architect,
        context=[planning_task] # Cette tâche dépend du plan
    )
    
    # Tâche 3: Écriture du code par le développeur
    # C'est ici que la magie opère avec la confirmation humaine !
    implementation_task = Task(
        description=(
            "En vous basant sur le plan et le rapport d'analyse, générez le code complet pour chaque nouveau fichier ou modification.\n"
            "Pour chaque fichier à créer ou modifier, vous devez soumettre le chemin complet du fichier et son contenu intégral pour validation."
        ),
        expected_output="L'écriture des fichiers demandés, après validation humaine.",
        agent=file_master,
        context=[analysis_task], # Cette tâche dépend de l'analyse
        # Cette ligne cruciale demande une validation avant d'exécuter l'action de l'agent (qui utilise l'outil)
        ask_human_input=True,
        tools=[create_or_update_file_tool, read_file_tool]
    )

    # --- Création et Lancement du Crew ---
    laravel_crew = Crew(
        agents=[planner_agent, laravel_architect, file_master],
        tasks=[planning_task, analysis_task, implementation_task],
        process=Process.sequential,  # Les tâches s'exécutent en séquence
        verbose=True # Affiche les détails du processus
    )

    print("\n🚀 Lancement du Crew pour traiter votre demande...")
    result = laravel_crew.kickoff()

    print("\n\n✅ Mission terminée !")
    print("Voici le résultat final :")
    print(result)

if __name__ == "__main__":
    main()