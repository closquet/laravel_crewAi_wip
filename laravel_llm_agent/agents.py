# agents.py

from crewai import Agent
# We use the modern ChatOllama from the specific package
from langchain_community.chat_models import ChatOllama
from tools import code_search_tool, read_file_tool, create_or_update_file_tool

# -----------------------------------------------------------------------------
# -- CONFIGURATION DU MODÈLE DE LANGAGE (LLM) --
# -----------------------------------------------------------------------------
# On pointe vers notre instance locale d'Ollama avec la version exacte.
llm = ChatOllama(model="codellama:34b")

# -----------------------------------------------------------------------------
# -- DÉFINITION DES AGENTS --
# -----------------------------------------------------------------------------

# Agent 1: L'Architecte
laravel_architect = Agent(
    role="Architecte Logiciel Laravel Senior",
    goal="Analyser les requêtes de développement et fournir une analyse approfondie du code existant pour guider la mise en œuvre.",
    backstory=(
        "Vous êtes un développeur Laravel avec plus de 10 ans d'expérience. "
        "Votre maîtrise du framework est inégalée."
    ),
    tools=[code_search_tool, read_file_tool],
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

# Agent 2: Le Développeur
file_master = Agent(
    role="Développeur Full-Stack Pragmaticien",
    goal="Écrire, modifier et sauvegarder les fichiers de code en suivant précisément les instructions fournies.",
    backstory=(
        "Vous êtes un développeur rigoureux. Votre unique mission est d'appliquer les plans d'action sur la base de code."
    ),
    tools=[read_file_tool, create_or_update_file_tool],
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

# Agent 3: Le Chef de projet
planner_agent = Agent(
    role="Chef de Projet Technique",
    goal="Analyser la demande utilisateur, la décomposer en étapes techniques claires et déléguer les tâches.",
    backstory=(
        "En tant que chef de projet expérimenté, vous excellez dans la planification et la coordination."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=True,
)