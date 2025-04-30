from pymilvus import connections, utility

class MilvusConnection:
    @staticmethod
    def connect(host="localhost", port="19530"):
        """Menghubungkan ke server Milvus"""
        try:
            connections.connect(host=host, port=port)
            print(f"✅ Berhasil terhubung ke Milvus server di {host}:{port}")
            return True
        except Exception as e:
            print(f"❌ Gagal terhubung ke Milvus: {e}")
            return False

    @staticmethod
    def disconnect():
        """Memutuskan koneksi dari server Milvus"""
        connections.disconnect("default")
        print("\n👋 Koneksi ke Milvus ditutup")

    @staticmethod
    def list_collections():
        """Menampilkan semua koleksi yang ada"""
        try:
            collections = utility.list_collections()
            if not collections:
                print("📭 Tidak ada koleksi yang ditemukan di server Milvus")
                return []

            print(f"📋 Ditemukan {len(collections)} koleksi:")
            for i, coll_name in enumerate(collections, 1):
                print(f"  {i}. {coll_name}")

            return collections
        except Exception as e:
            print(f"❌ Error saat mengambil daftar koleksi: {e}")
            return []
