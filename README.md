# Cahier des Charges : Assistant IA pour le Développement Laravel

**Version :** 1.0
**Date :** 22 juillet 2025
**Auteur :** Eric

-----

## 1\. Vision et Objectifs du Projet

### 1.1. Vision

Créer un assistant de développement local, intelligent et autonome, spécialisé dans l'écosystème Laravel. L'assistant doit agir comme un "pair programmer" (programmeur en binôme) capable de comprendre une base de code existante, d'interagir avec elle de manière sécurisée et d'exécuter des tâches de développement complexes sur demande, en langage naturel.

### 1.2. Objectifs Principaux

  - **Accélérer le développement :** Automatiser les tâches répétitives (création de routes, contrôleurs, modèles, etc.).
  - **Améliorer la maintenabilité :** Assurer que l'assistant comprend et respecte les conventions du projet existant.

-----

## 2\. Architecture Générale

### 2.1. Composants Clés

1.  **Orchestrateur d'Agents (CrewAI) :** Le framework central pour définir, coordonner et faire collaborer une équipe d'agents IA spécialisés.
2.  **Modèle de Langage (à définir) :** Une api externe (ex: `groq/llama3-8b-8192`) qui fournit l'intelligence de "raisonnement" à chaque agent, garantissant un fonctionnement hors ligne, on peut avoir plusieurs modèles pour optimiser la quantité de token en fonction des agents et de leur tâches.
3.  **Base de Connaissances (ChromaDB ou autre si mieux) :** Une base de données vectorielles locale utilisée pour stocker les "embeddings" (représentations numériques) du code source du projet Laravel. C'est la mémoire à long terme de l'assistant sur la structure du code.

### 2.2. Flux de Fonctionnement

1.  **Démarrage :** Le script principal est lancé.
2.  **Synchronisation :** Une fonction vérifie l'état de l'index ChromaDB par rapport aux fichiers du projet Laravel. Les fichiers nouveaux, modifiés ou supprimés sont automatiquement mis à jour dans l'index.
3.  **Interaction :** L'assistant demande une instruction à l'utilisateur en ligne de commande.
4.  **Planification :** L'agent `Planner` reçoit la requête, la décompose en un plan d'action et assigne les tâches aux agents spécialisés.
5.  **Analyse :** L'agent `Architect` utilise l'outil `CodeSearchTool` pour interroger l'index ChromaDB et comprendre le contexte du code pertinent à la tâche.
6.  **Exécution :** L'agent `FileMaster` reçoit les instructions pour créer ou modifier des fichiers.
7.  **Mise à jour de l'Index :** Si un fichier est modifié, déclenche automatiquement sa ré-indexation dans ChromaDB via le `embedding_manager`.
8.  **Fin :** L'assistant confirme la complétion de la tâche et attend une nouvelle instruction.

-----

## 3\. Spécifications Fonctionnelles Détaillées

### 3.1. Gestion de la Connaissance (Embedding)

  - **F.1.1 - Synchronisation Intelligente au Démarrage :** Au lancement, le système doit :
      - Comparer la liste des fichiers du projet Laravel avec la liste des fichiers présents dans l'index ChromaDB.
      - Indexer automatiquement tout nouveau fichier.
      - Supprimer de l'index tout fichier qui n'existe plus sur le disque.
      - Ré-indexer tout fichier dont la date de dernière modification sur le disque est plus récente que celle enregistrée dans l'index.
  - **F.1.2 - Ré-indexation Automatique Post-Modification :** Après chaque opération d'écriture réussie par l'outil, le fichier concerné doit être immédiatement et automatiquement ré-indexé pour que l'assistant ait conscience de ses propres modifications.
  - **F.1.3 - Ré-indexation Manuelle sur Demande :** L'assistant doit disposer d'un outil (`ReindexFileTool`) permettant à l'utilisateur de demander explicitement la ré-indexation d'un fichier via une commande en langage naturel (ex: "Ré-indexe le fichier `routes/web.php`").


### 3.3. Équipe d'Agents (Crew)

  - **F.3.1 - Agent `Planner` (Chef de Projet) :**
      - **Rôle :** Comprendre la demande utilisateur et la traduire en un plan technique.
      - **Capacité :** Déléguer les tâches aux autres agents. Ne possède pas d'outils d'action directe.
  - **F.3.2 - Agent `LaravelArchitect` (Architecte Logiciel) :**
      - **Rôle :** Comprendre la structure du code et fournir des analyses techniques.
      - **Outils :** `CodeSearchTool`, `ReadFileTool`, `ReindexFileTool`.
  - **F.3.3 - Agent `FileMaster` (Développeur) :**
      - **Rôle :** Appliquer les plans en modifiant le code.
      - **Outils :** `ReadFileTool`, `CreateOrUpdateFileTool`.

-----



<!-- end list -->