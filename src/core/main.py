from src.utils.tui_utils import TUIChannel
from src.utils.whatsapp_utils import WhatsappChannel
import sys

channel = None
channel_type = sys.argv[1]
print(f'Using {channel_type} as channel')

if channel_type == 'whatsapp':
    channel = WhatsappChannel()
if channel_type == 'tui':
    channel = TUIChannel()

if __name__ == "__main__":
    channel.run()