import os
import pdfplumber
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from dotenv import load_dotenv

load_dotenv()
os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")

DATA_DIR = r"C:\Users\relinxx\Documents\geovision\geovison\concept_practice\zoning_agent\src\data"

def load_files(file_path: str):
    path = file_path.lower()
    if path.endswith(".pdf"):
        pdf_text = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pdf_text.append(text)
        return "\n".join(pdf_text)

def chunk_text(text):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=400, chunk_overlap=50, length_function=len
    )
    return text_splitter.split_text(text)

def insert_into_chroma():
    all_chunks = []

    for filename in os.listdir(DATA_DIR):
        if filename.lower().endswith(".pdf"):
            file_path = os.path.join(DATA_DIR, filename)
            print(f"Processing: {file_path}")
            text = load_files(file_path)
            chunks = chunk_text(text)
            all_chunks.extend(chunks)

    if not all_chunks:
        print("No text chunks found.")
        return

    embedding_function = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = Chroma.from_texts(
        texts=all_chunks,
        embedding=embedding_function,
        persist_directory="./chroma_db",
        collection_name="zoning_docs"
    )

    vectorstore.persist()

def retrieve_context(query, top_k=5):
    embedding_function = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = Chroma(
        persist_directory="./chroma_db",
        embedding_function=embedding_function,
        collection_name="zoning_docs"
    )
    
    # Use similarity_search_with_score to get scores
    results = vectorstore.similarity_search_with_score(query, k=top_k)
    
    print("\n" + "="*80)
    print(f"🔍 RETRIEVAL DEBUG: Query = '{query}'")
    print(f"📊 Retrieved {len(results)} chunks (requested top_k={top_k})")
    print("="*80)
    
    if not results:
        print("⚠️  WARNING: No chunks retrieved! Check if:")
        print("   - The chroma_db directory exists and has data")
        print("   - The collection_name matches what was used during insertion")
        print("   - The embedding model is the same as during insertion")
        return ""
    
    context_parts = []
    for i, (doc, score) in enumerate(results, 1):
        preview = doc.page_content[:150].replace('\n', ' ')
        print(f"\n📄 Chunk {i}:")
        print(f"   Similarity Score: {score:.4f} (lower is more similar)")
        print(f"   Preview: {preview}...")
        print(f"   Full Length: {len(doc.page_content)} chars")
        context_parts.append(doc.page_content)
    
    print("\n" + "="*80)
    print(f"✅ Total context length: {sum(len(p) for p in context_parts)} chars")
    print("="*80 + "\n")
    
    return "\n\n".join(context_parts)

def generate_response(query):
    context = retrieve_context(query)
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    prompt = f"""
You are a government authority who analyzes legal documents for urban planners,
focusing on zoning and land-use related questions.

Answer only using the provided context.
If the answer is not in the context, reply with:
"I don't know based on the provided context."

Context:
{context}

Question:
{query}
"""

    answer = llm.invoke(prompt)
    return getattr(answer, "content", str(answer))

if __name__ == "__main__":
    if not os.path.exists("./chroma_db"):
        insert_into_chroma()
    else:
        print("Chroma database already exists.  Skipping PDF processing.")

    query = input("Please ask your question related to zoning laws: \n")
    print(generate_response(query))
