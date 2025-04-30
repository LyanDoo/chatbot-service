from pymilvus import Collection, connections
from sentence_transformers import SentenceTransformer
import re
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("product_search.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("product_search")

# Initialize sentence transformer model
logger.info("Loading model...")
model = SentenceTransformer('sentence-transformers/paraphrase-multilingual-mpnet-base-v2')
logger.info("Model loaded successfully.")

# Connect to Milvus
logger.info("Connecting to Milvus...")
connections.connect(host='localhost', port='19530')
collection = Collection("produk_oli")
collection.load()
logger.info("Connected to Milvus and collection loaded.")

def identify_intent(query: str) -> dict:
    """
    Identify user intent and extract entities from the query
    """
    intent = {
        "action": "search",
        "product_type": None,
        "brand": None,
        "specific_model": None,
        "original_query": query
    }

    # Lowercase the query for consistent processing
    query_lower = query.lower()

    # Extract product type
    product_types = ["oli", "oil", "minyak", "pelumas"]
    for pt in product_types:
        if pt in query_lower:
            intent["product_type"] = pt
            break

    # Extract brand
    brands = ["shell", "pertamina", "motul", "castrol", "federal", "toyota", "honda", "yamaha"]
    for brand in brands:
        if brand in query_lower:
            intent["brand"] = brand
            break

    # Extract specific model (anything after brand that isn't common word)
    if intent["brand"]:
        brand_position = query_lower.find(intent["brand"])
        if brand_position >= 0:
            remaining = query_lower[brand_position + len(intent["brand"]):].strip()
            # Extract model numbers and names
            model_match = re.search(r'(\w+\s*\d*\w*)', remaining)
            if model_match:
                intent["specific_model"] = model_match.group(1).strip()

    logger.info(f"Identified intent: {intent}")
    return intent

def preprocess_query(query: str) -> str:
    """
    Preprocess the search query
    """
    # Convert to lowercase
    query = query.lower()

    # Remove question marks
    query = query.replace('?', '')

    # Normalize common product terms
    replacements = {
        'oli': 'oil',
        'minyak': 'oil',
        'pelumas': 'oil',
        'shell': 'shell',
        'pertamina': 'pertamina',
        'motul': 'motul',
        'matic': 'automatic',
        'motor': 'motorcycle',
        'mobil': 'car'
    }

    for old, new in replacements.items():
        query = re.sub(r'\b' + old + r'\b', new, query)

    logger.info(f"Preprocessed query: '{query}' (original: '{query}')")
    return query

def calculate_similarity_score(distance: float) -> float:
    """
    Convert L2 distance to a more intuitive similarity score (0-100%)
    """
    # Convert distance to similarity (inverse relationship)
    max_distance = 10.0  # Typical max L2 distance for normalized vectors
    similarity = max(0, (max_distance - distance) / max_distance)
    return similarity * 100

def search_documents(query: str, top_k: int = 5) -> None:
    """
    Search documents using vector similarity in Milvus
    Args:
    query (str): Search query
    top_k (int): Number of results to return
    """
    try:
        search_start_time = datetime.now()
        logger.info(f"Processing search query: '{query}'")

        # Identify intent first
        intent = identify_intent(query)

        # Preprocess query
        processed_query = preprocess_query(query)

        # Generate query embedding
        embedding_start = datetime.now()
        query_embedding = model.encode([processed_query])[0].tolist()
        logger.info(f"Embedding generated in {(datetime.now() - embedding_start).total_seconds():.2f} seconds")

        # Enhanced search parameters
        search_params = {
            "metric_type": "L2",
            "params": {
                "nprobe": 16,  # Increased from 10
                "ef": 64       # Adding search depth parameter
            }
        }

        # Perform search
        search_start = datetime.now()
        results = collection.search(
            data=[query_embedding],
            anns_field="vector",
            param=search_params,
            limit=top_k,
            output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
        )
        logger.info(f"Milvus search completed in {(datetime.now() - search_start).total_seconds():.2f} seconds")

        if not results or len(results[0]) == 0:
            logger.warning(f"No matching results found for query: '{query}'")
            print("No matching results found.")
            return

        print(f"\n🔍 Search results for: '{query}'")
        print("=" * 80)

        # Display and log results
        result_items = []
        for i, hits in enumerate(results):
            for hit in hits:
                similarity = calculate_similarity_score(hit.score)
                result_item = {
                    "kode": hit.entity.get('kode'),
                    "nama_barang": hit.entity.get('nama_barang'),
                    "harga": hit.entity.get('harga'),
                    "stok": hit.entity.get('stok'),
                    "kategori": hit.entity.get('kategori'),
                    "similarity": similarity
                }
                result_items.append(result_item)

                # Display to user
                print(f"\n📌 Result {i+1} (Match: {similarity:.1f}%)")
                print(f" {'Kode':<10}: {hit.entity.get('kode')}")
                print(f" {'Nama':<10}: {hit.entity.get('nama_barang')}")
                print(f" {'Harga':<10}: Rp{hit.entity.get('harga'):,}")
                print(f" {'Stok':<10}: {hit.entity.get('stok')}")
                print(f" {'Kategori':<10}: {hit.entity.get('kategori')}")

        logger.info(f"Returned {len(result_items)} results for query: '{query}'")
        logger.info(f"Top result: {result_items[0]['nama_barang']} with {result_items[0]['similarity']:.1f}% match")
        logger.info(f"Total search time: {(datetime.now() - search_start_time).total_seconds():.2f} seconds")

        print("\n" + "=" * 80 + "\n")

    except Exception as e:
        logger.error(f"Error during search: {e}", exc_info=True)
        print(f"❌ Error during search: {e}")

def main():
    logger.info("=== Starting Product Search Application ===")
    print("🔍 Milvus Oil Product Search")
    print("💡 Tips: Be specific with brand names and product types")
    print("Type 'exit' to quit\n")

    while True:
        query = input("🔎 Enter your search query: ").strip()
        if query.lower() == 'exit':
            logger.info("User requested to exit the application")
            print("\n👋 Closing connection and exiting...")
            collection.release()
            connections.disconnect("default")
            break

        if query:
            logger.info(f"User input query: '{query}'")
            search_documents(query)
        else:
            logger.warning("Empty query received")
            print("⚠️ Please enter a valid query.")

    logger.info("=== Application terminated ===")

if __name__ == "__main__":
    main()
