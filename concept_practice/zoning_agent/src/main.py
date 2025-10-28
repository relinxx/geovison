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
    docs = vectorstore.similarity_search(query, k=top_k)
    return "\n\n".join([doc.page_content for doc in docs])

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
        print("Chroma database already exists. Skipping PDF processing.")

    query = input("Please ask your question related to zoning laws: \n")
    print(generate_response(query))
