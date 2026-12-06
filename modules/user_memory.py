class UserMemory:
    """Store and retrieve a user's previous questions and answers."""

    def __init__(self):
        self.memory = []

    def add_memory(self, question, answer):
        self.memory.append({
            "question": question,
            "answer": answer,
        })

    def show_memory(self):
        return self.memory