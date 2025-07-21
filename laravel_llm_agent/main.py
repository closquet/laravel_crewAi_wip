# main.py

from langchain_ollama import OllamaLLM
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.agents import AgentExecutor, create_react_agent
from langchain import hub
from langchain_core.messages import HumanMessage, AIMessage

import config
from exceptions import TaskStopped, ActionRejected
from callbacks import HumanApprovalCallbackHandler
import rag_handler
import agent_tools
from langchain_ollama import OllamaEmbeddings

def initialize_agent(tools: list):
    """Initialise le LLM, le prompt et l'AgentExecutor."""
    print("DEBUG: Initializing LLM and ReAct agent...")
    try:
        llm = OllamaLLM(model=config.OLLAMA_AGENT_MODEL)
    except Exception as e:
        print(f"CRITICAL ERROR: Could not initialize Ollama LLM: {e}")
        raise

    prompt = hub.pull("hwchase17/react-chat")
    # Vous pouvez personnaliser le prompt ici si nécessaire
    
    agent = create_react_agent(llm, tools, prompt)
    
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        # Passez de True à False pour que l'agent s'arrête net en cas d'erreur
        handle_parsing_errors=False, 
        callbacks=[HumanApprovalCallbackHandler()]
    )

def main():
    # ... (début de la fonction inchangé) ...
    # 1. Initialiser les composants de base
    embeddings = OllamaEmbeddings(model=config.OLLAMA_EMBEDDING_MODEL)
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)

    # 2. Créer ou charger la base de connaissances (RAG)
    try:
        vectorstore = rag_handler.create_vector_store(embeddings, text_splitter)
        if not vectorstore:
            raise RuntimeError("Vector store could not be created.")
    except Exception as e:
        print(f"CRITICAL ERROR during vector store creation: {e}")
        return

    # 3. Injecter les dépendances dans les outils
    # 👇 MODIFIÉ pour passer toutes les dépendances
    agent_tools.set_tools_dependencies(vectorstore, embeddings, text_splitter)

    # 4. Initialiser l'agent
    try:
        agent_executor = initialize_agent(agent_tools.all_tools)
    except Exception as e:
        print(f"CRITICAL ERROR during agent initialization: {e}")
        return

    print("\n✅ Agent is ready. Type 'exit' to quit.")
    
    chat_history = []

    # 5. Boucle d'interaction
    while True:
        try:
            user_input = input("\n> ")
            if user_input.lower() == 'exit':
                break

            print("--- Agent is thinking... ---")
            
            response = agent_executor.invoke({
                "input": user_input,
                "chat_history": chat_history 
            })
            
            final_answer = response.get("output", "Task completed.")
            print("\n--- AGENT'S FINAL RESPONSE ---\n" + final_answer)

            chat_history.extend([
                HumanMessage(content=user_input),
                AIMessage(content=final_answer)
            ])

        except (ActionRejected, TaskStopped) as e:
            print(f"\n🟡 INFO: {e}")
            print("Please provide a new instruction.")
        except Exception as e:
            print(f"\n--- 🚨 UNEXPECTED ERROR ---\n{e}")

if __name__ == "__main__":
    main()