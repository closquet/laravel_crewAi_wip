from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List
# 1. On importe nos nouveaux outils
from mycrew.tools.file_system_tools import ListFilesTool, ReadFileTool, WriteFileTool


@CrewBase
class Mycrew():
    """Mycrew crew"""

    agents: List[BaseAgent]
    tasks: List[Task]

    # --- Instanciation des outils ---
    # !! IMPORTANT !! Remplace ce chemin par le chemin ABSOLU de ton projet Laravel
    project_root = '/home/eric/projets_dev/laravel1'

    list_tool = ListFilesTool(root_dir=project_root)
    read_tool = ReadFileTool(root_dir=project_root)
    write_tool = WriteFileTool(root_dir=project_root)
    # --------------------------------

    @agent
    def researcher(self) -> Agent:
        return Agent(
            config=self.agents_config['researcher'], # type: ignore[index]
            verbose=True
        )

    @agent
    def reporting_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config['reporting_analyst'], # type: ignore[index]
            verbose=True
        )
    
    # 2. On définit notre nouvel agent et on lui assigne ses outils
    @agent
    def laravel_developer(self) -> Agent:
        return Agent(
            config=self.agents_config['laravel_developer'],
            tools=[self.list_tool, self.read_tool, self.write_tool],
            verbose=True
        )

    @task
    def research_task(self) -> Task:
        return Task(
            config=self.tasks_config['research_task'], # type: ignore[index]
        )

    @task
    def reporting_task(self) -> Task:
        return Task(
            config=self.tasks_config['reporting_task'], # type: ignore[index]
            output_file='report.md'
        )
    
    @task
    def developer_task(self) -> Task:
        return Task(config=self.tasks_config['developer_task'])

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )
    
    # Ajoute un nouveau Crew dédié au développeur
    @crew
    def developer_crew(self) -> Crew:
        """Crée le crew de développement Laravel."""
        return Crew(
            agents=[self.laravel_developer()], # On utilise uniquement le développeur
            tasks=[self.developer_task()],   # Et sa tâche dédiée
            process=Process.sequential,
            verbose=True,
        )
