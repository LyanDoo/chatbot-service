# Milvus Product Search

A semantic search application for oil products using Milvus vector database and multilingual sentence transformers.

## Prerequisites

- Docker & Docker Compose
- Python 3.8+
- pip (Python package manager)

## Installation

1. **Set up virtual environment**

```bash
python -m venv milvus_env
source milvus_env/bin/activate
```

2. **Install dependencies**

```bash
pip install pymilvus sentence-transformers
```

3. **Start Milvus**

```bash
mkdir milvus && cd milvus
wget https://github.com/milvus-io/milvus/releases/download/v2.3.3/milvus-standalone-docker-compose.yml -O docker-compose.yml
docker-compose up -d
```

## Usage

1. **Start the search application**

```bash
python milvus_search.py
```

2. **Enter search queries**

- Type product names, brands, or specifications
- Results show product details and match percentages
- Type 'exit' to quit

## Project Structure

```
chatbot-AI/
├── milvus/
│   └── docker-compose.yml
├── milvus_env/
├── milvus_search.py
├── search.log
└── README.md
```

## Configuration

- Default Milvus connection: localhost:19530
- Collection name: produk_oli
- Model: intfloat/multilingual-e5-base
- Search results limit: 5

## Error Handling

Check `search.log` for detailed error messages and application activity.

## License

MIT License
