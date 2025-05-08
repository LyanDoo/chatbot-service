from nlu import NLU
from states import OpeningState
from domain import KnowledgeBase
import logging

class Chatbot():
    def __init__(self):
        self.nlu = NLU()
        self.state = OpeningState(self)
        self.knowledge_base = KnowledgeBase()

    def set_state(self, state):
        self.state = state

    def handle_input(self, user_input):
        return self.state.handle(user_input)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("milvus_search.log"), logging.StreamHandler()]
)
logger = logging.getLogger("milvus_search")

if __name__ == "__main__":
    chatbot = Chatbot()
    response = chatbot.handle_input('')
    print(response)
    while True:
        user_input = input('Anda : ')
        response = chatbot.handle_input(user_input)
        print("Bot: ", response)