# Fichier : src/mycrew/main.py

#!/usr/bin/env python
import sys
from mycrew.crew import Mycrew

def run():
    """
    Exécute le crew de développement de manière interactive.
    """
    # On demande à l'utilisateur ce qu'il veut faire
    user_prompt = input("🤖 Que doit faire le développeur Laravel ?\n> ")

    if not user_prompt:
        print("Aucune instruction donnée. Arrêt du script.")
        sys.exit(0)

    # On prépare les variables pour la tâche
    inputs = {
        'user_prompt': user_prompt
    }

    # On lance le crew de développement avec les instructions de l'utilisateur
    try:
        # Notez qu'on appelle .developer_crew() et non .crew()
        Mycrew().developer_crew().kickoff(inputs=inputs)
    except Exception as e:
        # Affiche une erreur plus détaillée
        print(f"Une erreur est survenue lors de l'exécution du crew : {e}")
        # Affiche la "trace" de l'erreur pour le débogage
        import traceback
        traceback.print_exc()