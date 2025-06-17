from src.utils.tui_utils import TUIChannel
from src.utils.whatsapp_utils import WhatsappChannel

channel = None
channel_type = 'tui'

if channel_type == 'whatsapp':
    channel = WhatsappChannel()
if channel_type == 'tui':
    channel = TUIChannel()

if __name__ == "__main__":
    channel.run()