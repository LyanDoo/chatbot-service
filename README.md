# 🔍 Milvus Product Search & AI Assistant

> A powerful semantic search application for oil products powered by Milvus vector database and multilingual sentence transformers.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Milvus](https://img.shields.io/badge/Milvus-2.3.3-orange.svg)](https://milvus.io/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## ✨ Features

- 🤖 **Smart Search**: Natural language product search with semantic understanding
- 🌍 **Multilingual**: Supports queries in multiple languages
- 📊 **Real-time Results**: Instant search with similarity scores
- 🎯 **High Accuracy**: Powered by state-of-the-art transformer models
- 🚀 **Scalable**: Built on Milvus vector database for high performance

## 🚀 Quick Start

### Prerequisites

- 🐳 Docker & Docker Compose
- 🐍 Python 3.8+
- 📦 pip (Python package manager)

### Installation

1. **Clone the repository**

```bash
git clone https://github.com/yourusername/milvus-product-search.git
cd milvus-product-search
```

2. **Set up Python environment**

```bash
python -m venv milvus_env
source milvus_env/bin/activate  # Linux/Mac
# or
.\milvus_env\Scripts\activate   # Windows
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

4. **Launch Milvus**

```bash
mkdir -p milvus && cd milvus
wget https://github.com/milvus-io/milvus/releases/download/v2.3.3/milvus-standalone-docker-compose.yml -O docker-compose.yml
docker-compose up -d
```

## 💻 Usage

1. **Start the application**

```bash
python milvus_search.py
```

2. **Search Examples**

```
> "premium synthetic oil for motorcycles"
> "oli mesin diesel performa tinggi"
> "10W-40 engine oil"
```

## 🏗️ System Architecture

### Core Components

```
chatbot-AI/
├── 📦 Core
│   ├── ai_assistant.py        # AI chatbot logic & NLP processing
│   ├── milvus_search.py      # Vector search implementation
│   └── view_collection.py     # Data visualization & display
│
├── 📊 Data Management
│   ├── convert_milvus.py     # Data conversion & indexing
│   ├── backup_data.py        # Backup utilities
│   └── update_index.py       # Index maintenance
│
├── 📋 Order Processing
│   ├── invoice_generator.py   # Invoice creation system
│   └── orders.json           # Order data storage
│
├── 🗃️ Data Sources
│   ├── data_barang_untuk_AI.csv  # Product catalog
│   ├── data_oli.csv             # Oil products database
│   └── response_templates.json   # Chat response patterns
│
├── 🔧 Configuration
│   ├── .gitignore            # Git ignore rules
│   ├── requirements.txt      # Python dependencies
│   └── setup.py             # Installation script
│
└── 📝 Logs & Documentation
    ├── README.md             # Project documentation
    ├── milvus_search.log    # Search operation logs
    └── search.log           # General system logs
```

### Data Flow

```mermaid
graph TD
    A[User Input] --> B[AI Assistant]
    B --> C[Milvus Search]
    C --> D[Vector Database]
    D --> E[Search Results]
    E --> F[Response Generation]
    F --> G[User Output]

    H[Product Data] --> I[Data Conversion]
    I --> D
```

### Key Components Description

#### 🤖 AI Assistant Module

- Handles natural language processing
- Manages conversation flow
- Processes user queries
- Located in: `ai_assistant.py`

#### 🔍 Search Engine

- Vector similarity search
- Query processing
- Results ranking
- Located in: `milvus_search.py`

#### 📊 Data Management

- Data conversion and indexing
- Database maintenance
- Backup operations
- Located in: `convert_milvus.py`, `backup_data.py`

#### 🧾 Order Processing

- Invoice generation
- Order management
- Customer records
- Located in: `invoice_generator.py`

### Technology Stack

- **Database**: Milvus 2.3.3
- **AI/ML**: Sentence Transformers
- **Backend**: Python 3.8+
- **Container**: Docker & Docker Compose
- **Data Format**: CSV, JSON

### System Requirements

| Component | Requirement         |
| --------- | ------------------- |
| CPU       | 4+ cores            |
| RAM       | 8GB+                |
| Storage   | 20GB+               |
| OS        | Linux/MacOS/Windows |
| Docker    | 20.10+              |
| Python    | 3.8+                |

## ⚙️ Configuration

| Parameter         | Value                         | Description            |
| ----------------- | ----------------------------- | ---------------------- |
| Milvus Connection | localhost:19530               | Default server address |
| Collection        | produk_oli                    | Product database name  |
| Model             | intfloat/multilingual-e5-base | Transformer model      |
| Results Limit     | 5                             | Maximum search results |

## 🔍 Troubleshooting

- Check `search.log` for detailed error messages
- Ensure Milvus is running: `docker ps | grep milvus`
- Verify network connectivity: `curl localhost:19530`

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

---

Made with ❤️ by [GIT]
