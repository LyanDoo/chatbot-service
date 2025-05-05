import json
import os
from datetime import datetime
from pymilvus import connections, Collection
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("backup_data")

def backup_milvus_data():
    try:
        # Create backups directory if not exists
        backup_dir = "backups"
        os.makedirs(backup_dir, exist_ok=True)

        # Connect to Milvus
        connections.connect(host='localhost', port='19530')
        collection = Collection("produk_oli")
        collection.load()

        # Query all data
        results = collection.query(
            expr="kode != ''",
            output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
        )

        # Create backup filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(backup_dir, f"milvus_backup_{timestamp}.json")

        # Save to JSON file
        with open(backup_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        logger.info(f"Backup completed successfully: {backup_file}")
        print(f"✅ Backup created: {backup_file}")

    except Exception as e:
        logger.error(f"Backup failed: {str(e)}")
        print(f"❌ Backup failed: {str(e)}")

    finally:
        connections.disconnect()

if __name__ == "__main__":
    backup_milvus_data()
