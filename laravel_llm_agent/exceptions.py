# exceptions.py

class TaskStopped(Exception):
    """Exception levée quand l'utilisateur stoppe la tâche en cours avec 's'."""
    pass

class ActionRejected(Exception):
    """Exception levée quand l'utilisateur rejette une action de l'agent avec 'n'."""
    pass