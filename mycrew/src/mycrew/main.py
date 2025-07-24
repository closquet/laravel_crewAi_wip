# Fichier : src/mycrew/main.py

#!/usr/bin/env python
import sys
from mycrew.crew import Mycrew

def run():
    """
    Exécute le crew de développement de manière interactive.
    """
    user_prompt = input("🤖 Que doit faire le développeur Laravel ?\n> ")

    if not user_prompt:
        print("Aucune instruction donnée. Arrêt du script.")
        sys.exit(0)

    inputs = {
        'user_prompt': user_prompt
    }

    try:
        # On appelle la méthode .crew() standard et corrigée
        Mycrew().crew().kickoff(inputs=inputs)
    except Exception as e:
        print(f"Une erreur est survenue lors de l'exécution du crew : {e}")
        import traceback
        traceback.print_exc()