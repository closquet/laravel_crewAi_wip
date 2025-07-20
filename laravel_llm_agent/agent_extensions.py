# agent_extensions.py

# Cet en-tête est nécessaire pour que les nouvelles fonctions soient reconnues comme des outils
from langchain_core.tools import tool

# Laissez ce fichier prêt à accueillir les nouvelles fonctions que l'agent créera.
# Par exemple, l'agent pourrait ajouter ici :
# @tool
# def dire_bonjour(nom: str) -> str:
#     """Dit bonjour à quelqu'un."""
#     return f"Bonjour, {nom} !"