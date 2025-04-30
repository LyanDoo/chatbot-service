#!/usr/bin/env python3
"""
Script untuk melihat dan memeriksa koleksi di Milvus
"""

import argparse
from pymilvus import connections, Collection, utility

def connect_milvus(host="localhost", port="19530"):
    """Menghubungkan ke server Milvus"""
    try:
        connections.connect(host=host, port=port)
        print(f"✅ Berhasil terhubung ke Milvus server di {host}:{port}")
        return True
    except Exception as e:
        print(f"❌ Gagal terhubung ke Milvus: {e}")
        return False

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

def collection_details(coll_name):
    """Menampilkan detail dari koleksi tertentu"""
    try:
        collection = Collection(coll_name)
        collection.load()  # Load koleksi ke memori

        print(f"\n📊 Detail Koleksi: {coll_name}")
        print("=" * 50)

        try:
            # Info jumlah entity - metode baru
            num_entities = collection.num_entities
            print(f"📈 Jumlah entitas: {num_entities}")
        except Exception:
            try:
                # Info jumlah entity - metode alternatif
                stats = collection.get_statistics()
                print(f"📈 Jumlah entitas: {stats['row_count']}")
            except Exception:
                print("📈 Jumlah entitas: Tidak dapat diambil")

        # Schema
        schema = collection.schema
        print("\n🔍 Fields:")
        for field in schema.fields:
            print(f"  • {field.name} (tipe: {field.dtype})")

        # Indexes
        try:
            indexes = collection.indexes
            if indexes:
                print("\n🔑 Indexes:")
                for idx in indexes:
                    print(f"  • {idx}")
            else:
                print("\n⚠️ Tidak ada index yang dikonfigurasi")
        except Exception:
            print("\n⚠️ Tidak dapat mengambil informasi index")

        # Partisi
        try:
            partitions = collection.partitions
            if len(partitions) > 1:  # Selalu ada partisi "_default"
                print("\n📑 Partisi:")
                for part in partitions:
                    print(f"  • {part.name}")
        except Exception:
            print("\n📑 Partisi: Tidak dapat mengambil informasi partisi")

        collection.release()  # Release koleksi dari memori
        return True
    except Exception as e:
        print(f"❌ Error saat mengambil detail koleksi {coll_name}: {e}")
        return False

def show_collection_data(coll_name, limit=10):
    """Menampilkan isi data dari koleksi"""
    try:
        collection = Collection(coll_name)
        collection.load()

        # Query untuk mengambil semua data
        results = collection.query(
            expr="",  # Empty expression to get all data
            output_fields=["kode", "nama_barang", "harga", "stok", "kategori"],
            limit=limit
        )

        if not results:
            print(f"\n📭 Tidak ada data dalam koleksi {coll_name}")
            return

        print(f"\n📋 Data dalam koleksi {coll_name} (showing {len(results)} entries):")
        print("=" * 80)
        print(f"{'KODE':<15} {'NAMA BARANG':<30} {'HARGA':>10} {'STOK':>5} {'KATEGORI':<10}")
        print("-" * 80)

        for item in results:
            print(f"{item['kode']:<15} {item['nama_barang']:<30} {item['harga']:>10} {item['stok']:>5} {item['kategori']:<10}")

        collection.release()
        return True

    except Exception as e:
        print(f"❌ Error saat mengambil data koleksi {coll_name}: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description='Alat untuk memeriksa koleksi Milvus')
    parser.add_argument('--host', default='localhost', help='Milvus server host')
    parser.add_argument('--port', default='19530', help='Milvus server port')
    parser.add_argument('--detail', action='store_true', help='Tampilkan detail untuk semua koleksi')
    parser.add_argument('--collection', type=str, help='Nama koleksi untuk melihat detail')
    parser.add_argument('--data', action='store_true', help='Tampilkan isi data koleksi')
    parser.add_argument('--limit', type=int, default=10, help='Batas jumlah data yang ditampilkan')

    args = parser.parse_args()

    if not connect_milvus(args.host, args.port):
        return

    collections = list_collections()

    if not collections:
        return

    if args.collection:
        collection_details(args.collection)
        if args.data:
            show_collection_data(args.collection, args.limit)
    elif args.detail:
        for coll_name in collections:
            collection_details(coll_name)

    connections.disconnect("default")
    print("\n👋 Koneksi ke Milvus ditutup")

if __name__ == "__main__":
    main()
