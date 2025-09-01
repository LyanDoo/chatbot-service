import os
import logging
from threading import Timer
from dotenv import load_dotenv

logger = logging.getLogger('message_manager')

load_dotenv(override=True)
TIMEOUT = int(os.getenv("BUBBLE_TIMEOUT", "0"))

class MessageSession:
    def __init__(self, sender, handler_func, timestamp=None, cleanup_func=None, timeout=TIMEOUT):
        self.sender = sender
        self.messages = []
        self.img_message = None
        self.timer = None
        self.timestamp = timestamp
        self.handler_func = handler_func
        self.cleanup_func = cleanup_func
        self.timeout = timeout

    def add_message(self, text: str):
        self.messages.append(text)
        self.reset_timer()
    
    def add_img_message(self, image: bytes):
        self.img_message = image

    def reset_timer(self):
        if self.timer:
            self.timer.cancel()
        self.timer = Timer(self.timeout, self.process_messages)
        self.timer.start()

    def process_messages(self):
        full_text = "\n".join(self.messages)
        logger.info(f"[Session] Proses pesan dari {self.sender}: \n{full_text}")
        if self.img_message is not None:
            self.handler_func(full_text, self.sender, image=self.img_message.decode('utf-8'))
        else:
            self.handler_func(full_text, self.sender)
        self.messages.clear()
        self.img_message = None
        self.timer = None

        if self.cleanup_func:
            self.cleanup_func(self.sender)

