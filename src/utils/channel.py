class Channel():
    def send_message(self, recipient, message):
        raise NotImplementedError
    def send_pdf(self, recipient, filepath, filename, message):
        raise NotImplementedError
    def run(self):
        raise NotImplementedError

class ChannelHandler():
    def __init__(self, channel):
        self.channel = channel
    def send_message(self, recipient, message):
        self.channel.send_message(recipient, message)
    def send_pdf(self, recipient, filepath, filename, message=""):
        self.channel.send_pdf(recipient, filepath, filename, message)
    def run(self):
        self.channel.run()