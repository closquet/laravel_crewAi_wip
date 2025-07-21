# callbacks.py

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.agents import AgentAction
from exceptions import TaskStopped, ActionRejected

class HumanApprovalCallbackHandler(BaseCallbackHandler):
    """
    Callback qui intercepte chaque action de l'agent et demande la confirmation
    de l'utilisateur avant son exécution.
    """
    def on_agent_action(self, action: AgentAction, **kwargs) -> None:
        print(f"\n--- ACTION PLANIFIÉE ---\n"
              f"Outil       : {action.tool}\n"
              f"Arguments   : {action.tool_input}\n"
              f"--------------------------")
        
        response = ""
        while response.lower() not in ['y', 'n', 's']:
            response = input("Approuver [Y]es / Proposer autre chose [N]o / Stopper la tâche [S]top ? ")

        if response.lower() == 'y':
            print("--- Action approuvée. Exécution... ---")
            return
        elif response.lower() == 'n':
            raise ActionRejected("Action rejetée par l'utilisateur.")
        elif response.lower() == 's':
            raise TaskStopped("Tâche stoppée par l'utilisateur.")