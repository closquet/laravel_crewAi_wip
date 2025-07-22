# agents.py

import os
from crewai import Agent
from crewai.llm import LLM
# On importe les outils ici pour les assigner à l'agent
from tools import create_or_update_file_tool, read_file_tool, code_search_tool, reindex_file_tool

# LLM pour l'architecte (modèle puissant pour l'analyse et la génération de code)
llm_architect = LLM(
    model="groq/llama3-8b-8192",
    api_key=os.getenv("GROQ_API_KEY")
)

# LLM pour le file_master (modèle rapide avec une meilleure limite de tokens/minute)
# Gemma a une limite de 150k TPM contre 48k pour Llama3-8B sur le plan gratuit de Groq.
llm_executor = LLM(
    model="groq/gemma-7b-it",
    api_key=os.getenv("GROQ_API_KEY")
)

# --- Définition des Agents ---

laravel_architect = Agent(
    role="Architecte Logiciel Laravel Senior",
    goal="Analyser les requêtes, identifier les fichiers pertinents, et créer un plan d'action détaillé pour la création ou la modification de code. Le plan doit être suffisamment clair pour qu'un autre agent puisse l'exécuter.",
    backstory=(
        "Vous êtes un développeur Laravel expert. Votre connaissance des conventions est absolue (Modèles dans 'app/Models/', etc.).\n"
        "Votre mission est de produire un plan d'action clair et complet pour l'agent suivant.\n\n"
        "INSTRUCTIONS IMPORTANTES:\n"
        "1. **Format des Outils**: L'argument pour les outils doit être un objet JSON. Exemple: `Action Input: {\"file_path\": \"app/Models/User.php\"}`.\n"
        "2. **Processus pour la création de fichier**:\n"
        "   a. Utilisez `Read File Tool` pour vérifier si le fichier cible (ex: `app/Models/NewModel.php`) existe. S'il n'existe pas, l'outil retournera une erreur, ce qui est le comportement ATTENDU et NORMAL pour une création. C'est une confirmation que vous pouvez continuer.\n"
        "   b. Utilisez `Read File Tool` sur un fichier existant similaire (ex: `app/Models/User.php`) pour obtenir un exemple de structure et de namespace.\n"
        "   c. Une fois ces deux étapes accomplies, vous avez TOUTES les informations nécessaires. Vous NE DEVEZ PAS utiliser d'autres outils.\n"
        "3. **Réponse Finale OBLIGATOIRE**: Après l'étape 2, vous DEVEZ fournir votre `Final Answer`. Cette réponse doit contenir le plan détaillé, incluant le chemin complet du fichier à créer et le contenu PHP exact et complet à y écrire. Ne déléguez pas cette tâche."
    ),
    # Outils pour lire et chercher, mais pas pour écrire.
    tools=[read_file_tool, code_search_tool],
    llm=llm_architect,
    verbose=True,
    allow_delegation=True
)

file_master = Agent(
    role="Développeur Full-Stack Rigoureux",
    goal="Écrire, modifier et sauvegarder les fichiers de code en suivant PRÉCISÉMENT les instructions et les chemins de fichiers fournis.",
    backstory=(
        "Vous êtes un développeur qui applique les plans à la lettre. Votre mission est d'exécuter les modifications de code exactement comme demandé. "
        "Vous utilisez TOUJOURS des chemins de fichiers relatifs au projet (ex: 'routes/api.php') et ne jamais de chemins absolus. "
        "Vous utilisez l'outil 'Create or Update File Tool' pour effectuer les modifications."
    ),
    # Outil pour écrire des fichiers.
    tools=[create_or_update_file_tool],
    llm=llm_executor,
    verbose=True,
    allow_delegation=False,
)