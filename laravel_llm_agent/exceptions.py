# exceptions.py

class TaskStopped(BaseException):
    """Exception levée quand l'utilisateur stoppe la tâche en cours avec 's'."""
    pass

class ActionRejected(BaseException):
    """Exception levée quand l'utilisateur rejette une action de l'agent avec 'n'."""
    pass