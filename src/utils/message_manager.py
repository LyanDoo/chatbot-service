import json
import os
from threading import Timer
from datetime import datetime

TIMEOUT = 8

class MessageSession:
    def __init__(self, sender, handler_func, timestamp=None, cleanup_func=None, timeout=TIMEOUT):
        self.sender = sender
        self.messages = []
        self.timer = None
        self.timestamp = timestamp
        self.handler_func = handler_func
        self.cleanup_func = cleanup_func
        self.timeout = timeout
        self.chat_history_manager = ChatHistoryManager()

    def add_message(self, text):
        self.messages.append(text)
        self.reset_timer()

    def reset_timer(self):
        if self.timer:
            self.timer.cancel()
        self.timer = Timer(self.timeout, self.process_messages)
        self.timer.start()

    def process_messages(self):
        full_text = "\n".join(self.messages)
        self.chat_history_manager.add_message(self.sender, 'user', full_text, self.timestamp)
        print(f"[Session] Proses pesan dari {self.sender}: \n{full_text}")
        skip_prompt = self.handler_func(full_text, self.sender)
        while skip_prompt:
            skip_prompt = self.handler_func(full_text, self.sender)
        self.messages.clear()
        self.timer = None

        if self.cleanup_func:
            self.cleanup_func(self.sender)

class LLMHistoryManager:
    def __init__(self, filepath="data/llm_history.json"):
        self.filepath = filepath
        self.histories = self._load_histories()

    def _load_histories(self):
        if os.path.exists(self.filepath):
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _save_histories(self):
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.histories, f, indent=2, ensure_ascii=False)

    def add_message(self, phone_number, bot_type, role, content):
        if phone_number not in self.histories:
            self.histories[phone_number] = {"cs_bot": [], "task_bot": []}
        if bot_type not in self.histories[phone_number]:
            self.histories[phone_number][bot_type] = []

        self.histories[phone_number][bot_type].append({
            "role": role,
            "content": content
        })

        self._save_histories()

    def get_history(self, phone_number, bot_type=None):
        if phone_number not in self.histories:
            return None

        if bot_type:
            return self.histories[phone_number].get(bot_type, [])
        return self.histories[phone_number]

    def clear_history(self, phone_number):
        if phone_number in self.histories:
            del self.histories[phone_number]
            self._save_histories()

class ChatHistoryManager:
    def __init__(self, filepath="data/chat_history.json"):
        self.filepath = filepath
        self.histories = self._load_histories()

    def _load_histories(self):
        try:
            if os.path.exists(self.filepath):
                with open(self.filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
        except json.JSONDecodeError:
            return {}

    def _save_histories(self):
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.histories, f, indent=2, ensure_ascii=False)

    def add_message(self, phone_number, role, content, timestamp=None):
        """role = 'user', 'assistant_cs', 'assistant_task', dll"""
        if self.histories is None:
            self.histories = {}

        if phone_number not in self.histories:
            self.histories[phone_number] = []

        if timestamp is None:
            timestamp = datetime.utcnow().isoformat() + 'Z'

        self.histories[phone_number].append({
            "role": role,
            "timestamp": timestamp,
            "content": content,
        })

        self._save_histories()

    def get_history(self, phone_number):
        return self.histories.get(phone_number, [])

    def clear_history(self, phone_number):
        if phone_number in self.histories:
            del self.histories[phone_number]
            self._save_histories()
