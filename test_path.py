# test_path.py
import os

# Mettez ici le chemin exact que le script est censé utiliser
path_to_test = "/home/eric/projets_dev/laravel1"

print(f"Vérification du chemin : '{path_to_test}'")
print(f"Est-ce que le chemin existe ? : {os.path.exists(path_to_test)}")
print(f"Est-ce que c'est un dossier ? : {os.path.isdir(path_to_test)}")