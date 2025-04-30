from pymilvus import Collection

class CollectionManager:
    @staticmethod
    def get_details(coll_name):
        """Menampilkan detail dari koleksi tertentu"""
        try:
            collection = Collection(coll_name)
            collection.load()

            details = {
                "name": coll_name,
                "num_entities": CollectionManager._get_num_entities(collection),
                "schema": CollectionManager._get_schema(collection),
                "indexes": CollectionManager._get_indexes(collection),
                "partitions": CollectionManager._get_partitions(collection)
            }

            collection.release()
            return details
        except Exception as e:
            print(f"❌ Error saat mengambil detail koleksi {coll_name}: {e}")
            return None

    @staticmethod
    def get_data(coll_name, limit=10):
        """Mengambil data dari koleksi"""
        try:
            collection = Collection(coll_name)
            collection.load()

            results = collection.query(
                expr="",
                output_fields=["kode", "nama_barang", "harga", "stok", "kategori"],
                limit=limit
            )

            collection.release()
            return results
        except Exception as e:
            print(f"❌ Error saat mengambil data koleksi {coll_name}: {e}")
            return None

    @staticmethod
    def _get_num_entities(collection):
        try:
            return collection.num_entities
        except Exception:
            try:
                return collection.get_statistics()['row_count']
            except Exception:
                return None

    @staticmethod
    def _get_schema(collection):
        return [(field.name, field.dtype) for field in collection.schema.fields]

    @staticmethod
    def _get_indexes(collection):
        """Get detailed index information"""
        try:
            indexes = collection.indexes
            index_info = []
            for idx in indexes:
                params = idx.params
                info = {
                    'field_name': idx.field_name,
                    'index_type': params.get('index_type', 'Unknown'),
                    'metric_type': params.get('metric_type', 'Unknown'),
                    'params': {
                        k: v for k, v in params.items()
                        if k not in ['index_type', 'metric_type']
                    }
                }
                index_info.append(info)
            return index_info
        except Exception:
            return []

    @staticmethod
    def _get_partitions(collection):
        try:
            partitions = collection.partitions
            return [part.name for part in partitions if part.name != "_default"]
        except Exception:
            return []
