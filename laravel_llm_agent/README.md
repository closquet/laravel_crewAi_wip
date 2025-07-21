L'objectif de ce script est de créer un assistant IA local pour le développement de projets Laravel. Il doit être capable de : 

     Connaître le code : Lire et indexer tous les fichiers pertinents d'un projet Laravel pour comprendre sa structure (RAG avec ChromaDB). 

     Agir sur les fichiers : Créer, modifier ou lire des fichiers sur demande (create_or_update_file, read_file, etc.). 

     Être contrôlé par l'utilisateur : Avant toute action "dangereuse", il doit demander une confirmation. L'utilisateur doit pouvoir dire : 

         Oui (y) : pour exécuter l'action. 

         Non (n) : pour rejeter l'action et forcer l'agent à proposer une alternative. 

         Stop (s) : pour annuler la tâche en cours et attendre une nouvelle instruction. 

     Avoir une mémoire : Se souvenir des échanges précédents pour comprendre les requêtes de suivi. 

     Être stable : Ne pas planter à cause d'erreurs internes. 

 Le projet laravel tourne sous docker. 

arborescance du projet :

projet laravel => /home/eric/projets_dev/laravel1/
projet agent LLM de programmation (contient les script python et l'embedding chroma) => /home/eric/projets_dev/laravel1/laravel_llm_agent