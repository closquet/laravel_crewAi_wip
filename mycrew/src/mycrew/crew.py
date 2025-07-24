# Fichier : src/mycrew/crew.py

from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List

# On importe nos outils
from mycrew.tools.file_system_tools import ListFilesTool, ReadFileTool, WriteFileTool, AdvancedCodeEditorTool

@CrewBase
class Mycrew():
    """Mycrew crew"""
    agents: List[BaseAgent]
    tasks: List[Task]

    # --- Instanciation des outils ---
    # !! IMPORTANT !! Assure-toi que ce chemin est le chemin ABSOLU vers ton projet Laravel
    project_root = '/home/eric/projets_dev/laravel1'

    list_tool = ListFilesTool(root_dir=project_root)
    read_tool = ReadFileTool(root_dir=project_root)
    write_tool = WriteFileTool(root_dir=project_root)
    advanced_editor_tool = AdvancedCodeEditorTool(root_dir=project_root)
    # --------------------------------

    # On définit notre agent et on lui assigne ses outils
    @agent
    def laravel_developer(self) -> Agent:
        return Agent(
            config=self.agents_config['laravel_developer'],
            tools=[
                self.list_tool,
                self.read_tool,
                self.write_tool,
                self.advanced_editor_tool
            ],
            verbose=True,
            max_iter=5
        )

    # On définit la tâche pour le développeur
    @task
    def developer_task(self) -> Task:
        """
        En te basant sur la demande de l'utilisateur, utilise tes outils 
        pour accomplir la tâche requise dans le projet Laravel. 
        Pour la création de nouveaux fichiers comme les modèles, contrôleurs, etc., 
        commence toujours par lire un fichier existant du même type pour comprendre la structure, 
        le namespace et les imports corrects. Décompose le problème et procède 
        étape par étape de manière logique. Voici la demande : "{user_prompt}"
        """
        return Task(config=self.tasks_config['developer_task'])

    # On définit le Crew qui va assembler l'agent et la tâche ci-dessus
    @crew
    def crew(self) -> Crew:
        """
        Ce crew est dédié au développement Laravel.
        Il utilise les agents et les tâches définis dans cette classe.
        """
        return Crew(
            # On utilise self.agents et self.tasks que le framework remplit pour nous
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
            # Ajout d'une limite de requêtes pour éviter les erreurs 429 avec l'API Groq
            max_rpm=25
        )