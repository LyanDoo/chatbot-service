#!/usr/bin/env python3
"""
Script untuk melihat dan memeriksa koleksi di Milvus
"""

import argparse
from milvus_tools.connection import MilvusConnection
from milvus_tools.collection import CollectionManager
from milvus_tools.display import DisplayManager

def main():
    parser = argparse.ArgumentParser(description='Alat untuk memeriksa koleksi Milvus')
    parser.add_argument('--host', default='localhost', help='Milvus server host')
    parser.add_argument('--port', default='19530', help='Milvus server port')
    parser.add_argument('--detail', action='store_true',
                       help='Tampilkan detail untuk semua koleksi')
    parser.add_argument('--collection', type=str,
                       help='Nama koleksi untuk melihat detail')
    parser.add_argument('--data', action='store_true',
                       help='Tampilkan isi data koleksi')
    parser.add_argument('--limit', type=int, default=10,
                       help='Batas jumlah data yang ditampilkan')

    args = parser.parse_args()

    if not MilvusConnection.connect(args.host, args.port):
        return

    collections = MilvusConnection.list_collections()
    if not collections:
        return

    if args.collection:
        details = CollectionManager.get_details(args.collection)
        DisplayManager.show_collection_details(details)

        if args.data:
            data = CollectionManager.get_data(args.collection, args.limit)
            DisplayManager.show_collection_data(args.collection, data)
    elif args.detail:
        for coll_name in collections:
            details = CollectionManager.get_details(coll_name)
            DisplayManager.show_collection_details(details)

    MilvusConnection.disconnect()

if __name__ == "__main__":
    main()
