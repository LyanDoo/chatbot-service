from src.core.db import VectorDatabase
import logging

logger = logging.getLogger('database')

def search_products(vector_db: VectorDatabase, query: str, k: int = 5) -> str:
    """Search for products in the vector database."""
    try:
        logger.info("Searching product in database")
        results = vector_db.vector_db.similarity_search(
            query, 
            k=k,
        )
        
        if not results:
            logger.warning("Product not found")
            return "Tidak ada produk yang ditemukan untuk pencarian Anda."
        
        logger.info("Product found")
        # Store search results in context for later use
        search_results = []
        formatted_results = []
        
        for i, result in enumerate(results, 1):
            metadata = result.metadata if hasattr(result, 'metadata') else {}
            price = metadata.get('harga', 'N/A')
            stock = metadata.get('stok', 'N/A')
            product_id = metadata.get('kode', f'PROD{i:03d}')
            category = metadata.get('kategori', 'Umum')

            search_results.append({
                'kode': product_id,
                'nama': result.page_content,
                'harga': price,
                'stok': stock,
                'kategori': category
            })
            
            formatted_results.append(
                f"{i}. **{result.page_content}** (ID: {product_id})\n"
                f"   - Harga: Rp {price:,.0f}" if isinstance(price, (int, float)) else f"   - Harga: {price}\n"
                f"   - Stok: {stock}\n" 
                f"   - Kategori: {category}\n"
            )
        
        # # This will be stored in state context
        # self._last_search_results = search_results
        
        return f"Hasil pencarian untuk '{query}':\n\n" + "\n".join(formatted_results)
        
    except Exception as e:
        logger.error("Error while searching product")
        return f"Terjadi kesalahan saat mencari produk: {str(e)}"