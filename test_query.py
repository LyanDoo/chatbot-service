from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

# Initialize HuggingFace embeddings
embeddings = HuggingFaceEmbeddings(
    model_name="intfloat/multilingual-e5-base",
    encode_kwargs={"normalize_embeddings": True}
)

# Load FAISS Index
print("Loading index...")
vectorstore = FAISS.load_local("faiss_index_produk", embeddings, allow_dangerous_deserialization=True)
print("Index loaded successfully. Ready for search.\n")

def search_documents(query: str, top_k: int = 5) -> None:
    """
    Search documents using similarity search
    Args:
        query (str): Search query
        top_k (int): Number of results to return
    """
    results = vectorstore.similarity_search_with_score(query, k=top_k)

    if not results:
        print("No matching results found.")
        return

    for index, (doc, score) in enumerate(results, 1):
        print(f"\nResult {index}")
        print(f"Similarity Score: {score:.4f}")
        print(f"Content: {doc.page_content}")
    print("\n" + "-" * 50 + "\n")

def main():
    while True:
        query = input("Enter your search query (type 'exit' to quit): ").strip()

        if query.lower() == 'exit':
            print("Exiting program.")
            break

        if query:
            search_documents(query)
        else:
            print("Please enter a valid query.")

if __name__ == "__main__":
    main()


