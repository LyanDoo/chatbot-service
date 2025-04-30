class DisplayManager:
    @staticmethod
    def show_collection_details(details):
        """Menampilkan detail koleksi dalam format yang mudah dibaca"""
        if not details:
            return

        print(f"\n📊 Detail Koleksi: {details['name']}")
        print("=" * 50)
        print(f"📈 Jumlah entitas: {details['num_entities']}")

        print("\n🔍 Fields:")
        for name, dtype in details['schema']:
            print(f"  • {name} (tipe: {dtype})")

        if details['indexes']:
            print("\n🔑 Indexes:")
            for idx in details['indexes']:
                print(f"  • Field: {idx['field_name']}")
                print(f"    Type: {idx['index_type']}")
                print(f"    Metric: {idx['metric_type']}")
                if idx['params']:
                    print("    Parameters:")
                    for k, v in idx['params'].items():
                        print(f"      - {k}: {v}")
        else:
            print("\n⚠️ Tidak ada index yang dikonfigurasi")

        if details['partitions']:
            print("\n📑 Partisi:")
            for part in details['partitions']:
                print(f"  • {part}")

    @staticmethod
    def show_collection_data(coll_name, data):
        """Menampilkan data koleksi dalam format tabel"""
        if not data:
            print(f"\n📭 Tidak ada data dalam koleksi {coll_name}")
            return

        print(f"\n📋 Data dalam koleksi {coll_name} (showing {len(data)} entries):")
        print("=" * 80)
        print(f"{'KODE':<15} {'NAMA BARANG':<30} {'HARGA':>10} {'STOK':>5} {'KATEGORI':<10}")
        print("-" * 80)

        for item in data:
            print(
                f"{item['kode']:<15} {item['nama_barang']:<30} "
                f"{item['harga']:>10} {item['stok']:>5} {item['kategori']:<10}"
            )
