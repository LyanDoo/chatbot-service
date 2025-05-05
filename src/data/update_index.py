from pymilvus import connections, Collection
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("update_index")

def update_vector_index():
    try:
        # Connect to Milvus
        connections.connect(host='localhost', port='19530')
        collection = Collection("produk_oli")

        # Drop existing index
        collection.drop_index()
        logger.info("Dropped existing index")
        print("🗑️ Dropped existing index")

        # Create new index
        index_params = {
            "index_type": "IVF_FLAT",
            "metric_type": "L2",
            "params": {"nlist": 128}
        }

        collection.create_index(
            field_name="embedding",
            index_params=index_params
        )

        # Load collection with new index
        collection.load()

        logger.info("Vector index updated successfully")
        print("✅ Vector index updated successfully")

    except Exception as e:
        logger.error(f"Index update failed: {str(e)}")
        print(f"❌ Index update failed: {str(e)}")

    finally:
        connections.disconnect()

if __name__ == "__main__":
    update_vector_index()
