"""
RAG Service for Zoning Questions

This module provides RAG (Retrieval-Augmented Generation) functionality
for answering zoning-related questions using ChromaDB and OpenAI.
"""
import os
import logging
from pathlib import Path
from typing import Optional

try:
    from langchain_chroma import Chroma
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
    RAG_AVAILABLE = True
except ImportError:
    RAG_AVAILABLE = False
    logging.warning("RAG dependencies not available. Install langchain-chroma and langchain-openai")

logger = logging.getLogger(__name__)


class ZoningRAGService:
    """RAG service for zoning questions."""
    
    def __init__(self, chroma_db_path: Optional[Path] = None, data_dir: Optional[Path] = None):
        """
        Initialize the RAG service.
        
        Parameters
        ----------
        chroma_db_path : Path, optional
            Path to ChromaDB database. Defaults to agent/zoning_agent/chroma_db
        data_dir : Path, optional
            Path to PDF data directory. Defaults to agent/zoning_agent/src/data
        """
        if not RAG_AVAILABLE:
            self.available = False
            logger.warning("RAG service not available - dependencies missing")
            return
            
        self.available = True
        base_dir = Path(__file__).resolve().parent
        
        # Set up paths
        self.chroma_db_path = chroma_db_path or (base_dir / "chroma_db")
        self.data_dir = data_dir or (base_dir / "src" / "data")
        
        # Check for OpenAI API key
        self.openai_key = os.getenv("OPENAI_API_KEY")
        if not self.openai_key:
            logger.warning("OPENAI_API_KEY not set. RAG will use fallback responses.")
            self.available = False
            return
        
        # Initialize embedding function
        try:
            self.embedding_function = OpenAIEmbeddings(model="text-embedding-3-small")
        except Exception as e:
            logger.error(f"Failed to initialize embeddings: {e}")
            self.available = False
    
    def retrieve_context(self, query: str, top_k: int = 5) -> str:
        """
        Retrieve relevant context from ChromaDB for a query.
        
        Parameters
        ----------
        query : str
            The question to search for
        top_k : int
            Number of chunks to retrieve
            
        Returns
        -------
        str
            Retrieved context text, or empty string if unavailable
        """
        if not self.available:
            return ""
        
        if not self.chroma_db_path.exists():
            logger.warning(f"ChromaDB not found at {self.chroma_db_path}. RAG will use fallback.")
            return ""
        
        try:
            vectorstore = Chroma(
                persist_directory=str(self.chroma_db_path),
                embedding_function=self.embedding_function,
                collection_name="zoning_docs"
            )
            
            results = vectorstore.similarity_search_with_score(query, k=top_k)
            
            if not results:
                logger.warning("No chunks retrieved from ChromaDB")
                return ""
            
            context_parts = [doc.page_content for doc, score in results]
            logger.info(f"Retrieved {len(context_parts)} chunks for query: {query[:50]}...")
            
            return "\n\n".join(context_parts)
            
        except Exception as e:
            logger.error(f"Error retrieving context: {e}", exc_info=True)
            return ""
    
    def generate_response(self, query: str, parcel_context: Optional[dict] = None) -> str:
        """
        Generate a response using RAG.
        
        Parameters
        ----------
        query : str
            The question to answer
        parcel_context : dict, optional
            Parcel properties to include in context (APN, ZONING_CODE, etc.)
            
        Returns
        -------
        str
            Generated answer
        """
        if not self.available:
            return self._fallback_response(query, parcel_context)
        
        # Retrieve context from ChromaDB
        context = self.retrieve_context(query)
        
        if not context:
            logger.info("No context retrieved, using fallback response")
            return self._fallback_response(query, parcel_context)
        
        try:
            # Build context string with parcel info if available
            context_str = context
            if parcel_context:
                parcel_info = self._format_parcel_context(parcel_context)
                context_str = f"{parcel_info}\n\n{context}"
            
            # Generate response using LLM
            llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
            
            prompt = f"""You are a government authority who analyzes legal documents for urban planners,
focusing on zoning and land-use related questions.

Answer the question using the provided context from zoning regulations and legal documents.
If the answer is not in the context, say "I don't have enough information in the provided documents to answer this question."

Context from zoning documents:
{context_str}

Question: {query}

Provide a clear, concise answer based on the context:"""
            
            answer = llm.invoke(prompt)
            response = getattr(answer, "content", str(answer))
            
            logger.info(f"Generated RAG response for query: {query[:50]}...")
            return response
            
        except Exception as e:
            logger.error(f"Error generating RAG response: {e}", exc_info=True)
            return self._fallback_response(query, parcel_context)
    
    def _format_parcel_context(self, parcel_context: dict) -> str:
        """Format parcel context for inclusion in prompt."""
        lines = ["Parcel Information:"]
        if parcel_context.get("APN"):
            lines.append(f"  APN: {parcel_context['APN']}")
        if parcel_context.get("ZONING_CODE"):
            lines.append(f"  Zoning Code: {parcel_context['ZONING_CODE']}")
        if parcel_context.get("JURISDICTION"):
            lines.append(f"  Jurisdiction: {parcel_context['JURISDICTION']}")
        if parcel_context.get("MAX_HEIGHT"):
            lines.append(f"  Max Height: {parcel_context['MAX_HEIGHT']}")
        if parcel_context.get("MAX_FAR"):
            lines.append(f"  Max FAR: {parcel_context['MAX_FAR']}")
        if parcel_context.get("MIN_LOT_SIZE"):
            lines.append(f"  Min Lot Size: {parcel_context['MIN_LOT_SIZE']}")
        return "\n".join(lines)
    
    def _fallback_response(self, query: str, parcel_context: Optional[dict] = None) -> str:
        """Generate a fallback response when RAG is unavailable."""
        lines = [f"Question: {query}"]
        
        if parcel_context:
            lines.append("\nParcel Information:")
            if parcel_context.get("APN"):
                lines.append(f"  APN: {parcel_context.get('APN')}")
            if parcel_context.get("ZONING_CODE"):
                lines.append(f"  Zoning Code: {parcel_context.get('ZONING_CODE')}")
            if parcel_context.get("JURISDICTION"):
                lines.append(f"  Jurisdiction: {parcel_context.get('JURISDICTION')}")
            if parcel_context.get("MAX_HEIGHT"):
                lines.append(f"  Max Height: {parcel_context.get('MAX_HEIGHT')}")
            if parcel_context.get("MAX_FAR"):
                lines.append(f"  Max FAR: {parcel_context.get('MAX_FAR')}")
            if parcel_context.get("MIN_LOT_SIZE"):
                lines.append(f"  Min Lot Size: {parcel_context.get('MIN_LOT_SIZE')}")
        
        lines.append("\nNote: This is a placeholder response. The RAG system is not fully configured.")
        lines.append("To enable full RAG functionality:")
        lines.append("1. Set OPENAI_API_KEY environment variable")
        lines.append("2. Initialize ChromaDB with zoning documents")
        lines.append("3. Ensure langchain-chroma and langchain-openai are installed")
        
        return "\n".join(lines)


# Global RAG service instance
_rag_service: Optional[ZoningRAGService] = None


def get_rag_service() -> ZoningRAGService:
    """Get or create the global RAG service instance."""
    global _rag_service
    if _rag_service is None:
        _rag_service = ZoningRAGService()
    return _rag_service

