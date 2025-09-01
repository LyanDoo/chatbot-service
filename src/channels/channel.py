class Channel():
    def send_message(self, recipient: str, message: str):
        raise NotImplementedError
    def send_pdf(self, recipient: str, filepath: str, filename: str, message: str):
        raise NotImplementedError
    def run(self):
        raise NotImplementedError