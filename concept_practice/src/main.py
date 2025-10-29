import os
import pdfplumber
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from dotenv import load_dotenv


def create_vector_db():
    """
    Creates a Chroma vector database from PDF files using Gemini embeddings.
    
    Returns:
        Chroma: A Chroma vector store instance containing embedded PDF content.
    """
    # Step 1: Load environment variables from .env file
    load_dotenv()
    
    # Step 2: Get Gemini API key from environment
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise ValueError("GEMINI_API_KEY not found in environment variables")
    
    # Step 3: Initialize Gemini embeddings model
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/embedding-001",
        google_api_key=gemini_api_key
    )
    
    # Step 4: Define the data directory path
    data_dir = "data/"
    if not os.path.exists(data_dir):
        raise FileNotFoundError(f"Data directory '{data_dir}' not found")
    
    # Step 5: Read all PDF files from the data directory
    pdf_files = [f for f in os.listdir(data_dir) if f.endswith('.pdf')]
    if not pdf_files:
        raise ValueError(f"No PDF files found in '{data_dir}'")
    
    all_texts = []
    
    # Step 6: Extract text from each PDF using pdfplumber
    for pdf_file in pdf_files:
        pdf_path = os.path.join(data_dir, pdf_file)
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:  # Only add non-empty pages
                    all_texts.append(text)
    
    if not all_texts:
        raise ValueError("No text extracted from PDF files")
    
    # Step 7: Split text into manageable chunks
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        length_function=len
    )
    chunks = text_splitter.create_documents(all_texts)
    
    # Step 8: Create and persist Chroma vector database with embeddings
    vector_db = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory="chroma_db"
    )
    
    # Step 9: Return the vector store instance
    return vector_db
