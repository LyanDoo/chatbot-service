from langchain_huggingface import HuggingFaceEmbeddings
from langchain_milvus import Milvus
from src.core.config import Config
import logging

logger = logging.getLogger('database')

ORDER_DB_PATH = "milvus_orders.json"
INVOICE_DIR = "public/invoices"

# Main Service Classes
class VectorDatabase:
    """Handles Milvus vector database."""

    def __init__(self, config: Config):
        self.config = config
        self._init_embeddings()
        self._init_vector_db()
    
    def _init_embeddings(self):
        self.embedding_model = HuggingFaceEmbeddings(
            model_name=self.config.EMBEDDING_MODEL,
            model_kwargs={"device": "cuda" if self.config.USE_CUDA else "cpu"}
        )
    
    def _init_vector_db(self):
        try: 
            self.vector_db = Milvus(
                embedding_function=self.embedding_model,
                connection_args={"uri": self.config.MILVUS_URI},
                vector_field='embedding',
                text_field='nama_barang',
                collection_name=self.config.MILVUS_COLLECTION_NAME,
                drop_old=False
            )
            logger.info('Milvus DB has been initialized')
        except Exception as e:
            logger.error(f'Milvus DB fail to initialize. Error Message: {e}')
            raise



if __name__ == "__main__":
    try:
        config = Config()
        db = VectorDatabase(config)
        print("Milvus connection initialized successfully.")
    except Exception as e:
        print(f"Failed to initialize Milvus: {e}")
        raise