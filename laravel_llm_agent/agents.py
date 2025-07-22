# agents.py

from crewai import Agent
from langchain_community.chat_models import ChatOllama

# Importez tous les outils, y compris le nouveau
from tools import code_search_tool, read_file_tool, create_or_update_file_tool, reindex_file_tool

# --- Configuration du LLM ---
llm = ChatOllama(model="codellama:34b")

# --- Définition des Agents ---

laravel_architect = Agent(
    role="Architecte Logiciel Laravel Senior",
    goal="Analyser les requêtes de développement, fournir une analyse du code existant et maintenir l'index du code à jour.",
    backstory=(
        "Vous êtes un développeur Laravel expert. Votre maîtrise du framework est inégalée. "
        "Vous êtes également responsable de la cohérence de la base de connaissances du code."
    ),
    # On ajoute le nouvel outil à la liste
    tools=[code_search_tool, read_file_tool, reindex_file_tool],
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

file_master = Agent(
    role="Développeur Full-Stack Pragmaticien",
    goal="Écrire, modifier et sauvegarder les fichiers de code en suivant précisément les instructions fournies.",
    backstory=(
        "Vous êtes un développeur rigoureux et efficace. Votre unique mission est d'appliquer les plans d'action sur la base de code. "
        "Vous n'inventez rien, vous exécutez."
    ),
    tools=[read_file_tool, create_or_update_file_tool],
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

planner_agent = Agent(
    role="Chef de Projet Technique",
    goal=(
        "Analyser la demande utilisateur, la décomposer en étapes techniques claires et déléguer "
        "les tâches d'analyse et d'écriture de code aux agents spécialisés."
    ),
    backstory=(
        "En tant que chef de projet expérimenté, vous excellez dans la planification. "
        "Vous traduisez une demande fonctionnelle en un plan d'action technique étape par étape."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=True,
)