from threading import Timer

TIMEOUT = 10

class MessageSession:
    def __init__(self, sender, handler_func, cleanup_func=None, timeout=TIMEOUT):
        self.sender = sender
        self.messages = []
        self.timer = None
        self.handler_func = handler_func
        self.cleanup_func = cleanup_func
        self.timeout = timeout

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
        print(f"[Session] Proses pesan dari {self.sender}: {full_text}")
        skip_prompt = self.handler_func(self.sender, full_text)
        while skip_prompt:
            skip_prompt = self.handler_func(self.sender, full_text)
        self.messages.clear()
        self.timer = None

        if self.cleanup_func:
            self.cleanup_func(self.sender)
