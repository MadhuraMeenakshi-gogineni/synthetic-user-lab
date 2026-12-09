class UserMemory:
    """Store questions and answers linked to a specific persona."""

    def __init__(self):
        self.memory = []

    def add_memory(self, question, answer, persona):
        self.memory.append({
            "persona": dict(persona),
            "question": question,
            "answer": answer,
        })

    def show_memory(self):
        return self.memory