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
  - **Garantir le contrôle utilisateur :** L'utilisateur final doit avoir le contrôle total sur les actions de l'assistant, en particulier les modifications de fichiers.
  - **Assurer la confidentialité :** Le projet doit fonctionner entièrement en local, sans envoyer de code à des services externes.

-----

## 2\. Architecture Générale

### 2.1. Composants Clés

1.  **Orchestrateur d'Agents (CrewAI) :** Le framework central pour définir, coordonner et faire collaborer une équipe d'agents IA spécialisés.
2.  **Modèle de Langage (Ollama) :** Un serveur de LLM local (ex: `codellama:34b`) qui fournit l'intelligence de "raisonnement" à chaque agent, garantissant un fonctionnement hors ligne.
3.  **Base de Connaissances (ChromaDB) :** Une base de données vectorielles locale utilisée pour stocker les "embeddings" (représentations numériques) du code source du projet Laravel. C'est la mémoire à long terme de l'assistant sur la structure du code.

### 2.2. Flux de Fonctionnement

1.  **Démarrage :** Le script principal (`main.py`) est lancé.
2.  **Synchronisation :** Une fonction vérifie l'état de l'index ChromaDB par rapport aux fichiers du projet Laravel. Les fichiers nouveaux, modifiés ou supprimés sont automatiquement mis à jour dans l'index.
3.  **Interaction :** L'assistant demande une instruction à l'utilisateur en ligne de commande.
4.  **Planification :** L'agent `Planner` reçoit la requête, la décompose en un plan d'action et assigne les tâches aux agents spécialisés.
5.  **Analyse :** L'agent `Architect` utilise l'outil `CodeSearchTool` pour interroger l'index ChromaDB et comprendre le contexte du code pertinent à la tâche.
6.  **Exécution :** L'agent `FileMaster` reçoit les instructions pour créer ou modifier des fichiers.
7.  **Validation Humaine :** Avant toute écriture sur le disque, l'agent `FileMaster` présente l'action à l'utilisateur via la fonctionnalité `ask_human_input`. L'utilisateur doit confirmer (`y`), refuser (`n`) ou arrêter (`s`).
8.  **Mise à jour de l'Index :** Si un fichier est modifié, l'outil `CreateOrUpdateFileTool` déclenche automatiquement sa ré-indexation dans ChromaDB via le `embedding_manager`.
9.  **Fin :** L'assistant confirme la complétion de la tâche et attend une nouvelle instruction.

-----

## 3\. Spécifications Fonctionnelles Détaillées

### 3.1. Gestion de la Connaissance (Embedding)

  - **F.1.1 - Synchronisation Intelligente au Démarrage :** Au lancement de `main.py`, le système doit :
      - Comparer la liste des fichiers du projet Laravel avec la liste des fichiers présents dans l'index ChromaDB.
      - Indexer automatiquement tout nouveau fichier.
      - Supprimer de l'index tout fichier qui n'existe plus sur le disque.
      - Ré-indexer tout fichier dont la date de dernière modification sur le disque est plus récente que celle enregistrée dans l'index.
  - **F.1.2 - Ré-indexation Automatique Post-Modification :** Après chaque opération d'écriture réussie par l'outil `CreateOrUpdateFileTool`, le fichier concerné doit être immédiatement et automatiquement ré-indexé pour que l'assistant ait conscience de ses propres modifications.
  - **F.1.3 - Ré-indexation Manuelle sur Demande :** L'assistant doit disposer d'un outil (`ReindexFileTool`) permettant à l'utilisateur de demander explicitement la ré-indexation d'un fichier via une commande en langage naturel (ex: "Ré-indexe le fichier `routes/web.php`").

### 3.2. Interaction Utilisateur et Sécurité

  - **F.2.1 - Interface en Ligne de Commande :** L'interaction principale se fait via un REPL (Read-Eval-Print Loop) dans le terminal.
  - **F.2.2 - Mécanisme de Confirmation Obligatoire :** Aucune action d'écriture (`CreateOrUpdateFileTool`) ne doit être exécutée sans une validation explicite de l'utilisateur. Le système doit proposer les options suivantes :
      - **`y` (oui) :** Exécute l'action.
      - **`n` (non) :** Annule l'action et force l'agent à reconsidérer sa stratégie.
      - **`s` (stop) :** Annule la tâche en cours et remet l'assistant en attente d'une nouvelle instruction.
  - **F.2.3 - Confinement des Opérations :** Les outils de manipulation de fichiers doivent être confinés au répertoire du projet Laravel et ne doivent en aucun cas pouvoir lire ou écrire dans des répertoires parents ou système.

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

## 4\. Spécifications Techniques

  - **Langage :** Python 3.12+
  - **Gestion de l'environnement :** `venv`
  - **Librairies Principales :**
      - `crewai` : Orchestration des agents.
      - `langchain`, `langchain-community` : Intégration avec le LLM et utilitaires.
      - `chromadb` : Base de données vectorielles.
      - `python-dotenv` : Gestion des variables d'environnement.
  - **Modèle de Langage :** `codellama:34b` (ou autre modèle compatible) servi localement par Ollama.
  - **Persistance des données :** L'index ChromaDB est stocké sur le disque dans le sous-dossier `laravel_llm_agent/chroma_db/`.

-----

## 5\. Évolutions Possibles (Post-V1)

  - **Intégration de nouveaux outils :**
      - Un outil pour exécuter des commandes `php artisan`.
      - Un outil pour lancer des tests `pest` ou `phpunit` et analyser les résultats.
      - Un outil pour interagir avec la base de données du projet Laravel.
  - **Amélioration de la mémoire :** Intégrer une mémoire conversationnelle à long terme pour que l'assistant se souvienne des échanges entre plusieurs sessions.
  - **Interface Graphique :** Développer une interface utilisateur (web ou desktop) pour une interaction plus conviviale.
  - **Gestion des branches Git :** Permettre à l'assistant de créer des branches, de commiter son travail et de proposer des pull requests.

<!-- end list -->