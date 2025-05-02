from pymilvus import connections, Collection
from tabulate import tabulate
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("view_collection")

def view_collection_data():
  try:
    # Connect to Milvus
    connections.connect(alias='default', host='localhost', port='19530')

    # Get collection
    collection = Collection("produk_oli")
    collection.load()

    # Query all data (excluding embeddings for cleaner output)
    results = collection.query(
      expr="kode != ''",
      output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
    )

    # Format and display results
    if results:
      print(f"\n📊 Total products: {len(results)}\n")
      print(tabulate(
        results,
        headers="keys",
        tablefmt="grid",
        showindex=True
      ))
    else:
      print("❌ No data found in collection")

  except Exception as e:
    logger.error(f"Error viewing collection: {str(e)}")
    print(f"❌ Error: {str(e)}")

  finally:
    # Disconnect with alias
    connections.disconnect('default')

if __name__ == "__main__":
  view_collection_data()
