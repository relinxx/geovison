"""
Initialize RAG system by processing PDFs and creating ChromaDB.

Run this script to set up the RAG system:
    python -m agent.zoning_agent.init_rag
"""
import os
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def init_rag_database():
    """Initialize ChromaDB with zoning PDF documents."""
    try:
        from langchain_chroma import Chroma
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        from langchain_openai import OpenAIEmbeddings
        import pdfplumber
    except ImportError as e:
        logger.error(f"RAG dependencies not installed: {e}")
        logger.error("Install with: pip install langchain-chroma langchain-openai pdfplumber python-dotenv")
        return False
    
    # Check for OpenAI API key
    if not os.getenv("OPENAI_API_KEY"):
        logger.error("OPENAI_API_KEY not set. Please set it in your environment or .env file")
        return False
    
    base_dir = Path(__file__).resolve().parent
    data_dir = base_dir / "src" / "data"
    chroma_db_path = base_dir / "chroma_db"
    
    if not data_dir.exists():
        logger.error(f"Data directory not found: {data_dir}")
        return False
    
    logger.info(f"Processing PDFs from: {data_dir}")
    logger.info(f"ChromaDB will be created at: {chroma_db_path}")
    
    # Load and process PDFs
    all_chunks = []
    pdf_files = list(data_dir.glob("*.pdf"))
    
    if not pdf_files:
        logger.warning(f"No PDF files found in {data_dir}")
        return False
    
    logger.info(f"Found {len(pdf_files)} PDF files")
    
    for pdf_file in pdf_files:
        logger.info(f"Processing: {pdf_file.name}")
        try:
            with pdfplumber.open(pdf_file) as pdf:
                text_parts = []
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
                full_text = "\n".join(text_parts)
                
                if full_text:
                    # Split into chunks
                    text_splitter = RecursiveCharacterTextSplitter(
                        chunk_size=400,
                        chunk_overlap=50,
                        length_function=len
                    )
                    chunks = text_splitter.split_text(full_text)
                    all_chunks.extend(chunks)
                    logger.info(f"  Extracted {len(chunks)} chunks from {pdf_file.name}")
        except Exception as e:
            logger.error(f"  Error processing {pdf_file.name}: {e}")
            continue
    
    if not all_chunks:
        logger.error("No text chunks extracted from PDFs")
        return False
    
    logger.info(f"Total chunks extracted: {len(all_chunks)}")
    
    # Create ChromaDB
    try:
        logger.info("Creating ChromaDB vector store...")
        embedding_function = OpenAIEmbeddings(model="text-embedding-3-small")
        
        vectorstore = Chroma.from_texts(
            texts=all_chunks,
            embedding=embedding_function,
            persist_directory=str(chroma_db_path),
            collection_name="zoning_docs"
        )
        
        vectorstore.persist()
        logger.info(f"✅ ChromaDB created successfully at {chroma_db_path}")
        logger.info(f"   Collection: zoning_docs")
        logger.info(f"   Total documents: {len(all_chunks)}")
        return True
        
    except Exception as e:
        logger.error(f"Error creating ChromaDB: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    success = init_rag_database()
    if success:
        print("\n✅ RAG system initialized successfully!")
        print("You can now use the RAG endpoint in the API.")
    else:
        print("\n❌ Failed to initialize RAG system.")
        print("Check the logs above for details.")

