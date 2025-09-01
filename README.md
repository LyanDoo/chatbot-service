
# Chatbot Project

This repository contains a Python-based AI chatbot system managed with [uv](https://github.com/astral-sh/uv), a fast Python package and project manager. The project supports multi-channel communication, product/order management, invoice generation, and more.

## Features
- Multi-channel support (e.g., WhatsApp)
- AI assistant for natural language conversations
- Product and order management
- Invoice generation
- Rate limiting and credit usage tracking
- Logging and error tracking
- Fast dependency management with uv

## Project Structure
```
├── pyproject.toml
├── requirements.txt
├── setup.py
├── uv.lock
├── data/
│   ├── chat_history.json
│   ├── data_barang_untuk_AI.csv
│   ├── data_produk.csv
│   ├── orders.json
│   └── response_templates.json
├── logs/
│   ├── ai_assistant.log
│   ├── app.log
│   ├── database.log
│   ├── error.log
│   └── main.log
├── public/
│   └── invoices/
├── src/
│   ├── channels/
│   ├── core/
│   ├── data/
│   └── utils/
├── tests/
└── README.md
```

## Getting Started

### Prerequisites
- Python 3.10+
- [uv](https://github.com/astral-sh/uv)

### Installation
1. Clone the repository:
   ```zsh
   git clone <repo-url>
   cd Chatbot
   ```
2. Install uv (if not already installed):
   ```zsh
   pip install uv
   # or
   curl -Ls https://astral.sh/uv/install.sh | sh
   ```
3. Install dependencies with uv:
   ```zsh
   uv venv
   uv sync
   ```

### Running the Chatbot
Initialize dummy data:
```zsh
uv run -m src.core.main init
```
run the application:
```zsh
uv run -m src.core.main
```

## Configuration
- Edit `src/core/config.py` for environment and API settings.
- Data files are located in the `data/` directory.

## Logging
- Log files are stored in the `logs/` directory for debugging and monitoring.

## Contributing
Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

## License
This project is licensed under the MIT License.
