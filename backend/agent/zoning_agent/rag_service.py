from __future__ import annotations

import os
import re
import uuid
import time
import shutil
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import chromadb
from chromadb.utils import embedding_functions
from pypdf import PdfReader
from chromadb.config import Settings

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None  # type: ignore


class OpenAIAuthError(RuntimeError):
    """Raised when OpenAI authentication fails (invalid or missing API key)."""


@dataclass
class RetrievedChunk:
    id: str
    text: str
    score: float
    metadata: Dict[str, Any]


class RagService:
    """Enhanced RAG with jurisdiction-aware filtering, zone detection, and better chunking.

    Improvements:
    - Auto-detects jurisdiction (City vs County) from PDF filename and content
    - Extracts zone codes (A72, RS-1-7, S80, etc.) and section numbers from chunks
    - Filters retrieval by jurisdiction and zone category
    - Better chunking with section boundary detection
    - Enhanced prompt with jurisdiction enforcement and structured responses
    - Hybrid search combining vector and keyword retrieval
    - Expanded zone pattern recognition
    """

    

    # Zone category patterns (expanded)
    ZONE_PATTERNS = {
        "Agricultural": re.compile(r'\bA\d{2}\b'),  # A70, A72
        "Residential": re.compile(r'\b(RS|RD|RM|RV|RU|RMH|RR|RRO|RC|RZ|RH|RL)[-\s]?\d*\b'),
        "Commercial": re.compile(r'\b(C|CN|CC|CV|CM|CP)\d*\b'),  # C30, CN-1, etc.
        "Industrial": re.compile(r'\b(M|MP|ML)\d*\b'),  # M50, MP-1, etc.
        "Special": re.compile(r'\b(S|SP|SC|SR|SPP)\d*\b'),  # S80, SP-1, etc.
        "Open Space": re.compile(r'\b(OS|OP|OR)\d*\b'),  # OS-1, etc.
        "Public Facilities": re.compile(r'\b(PF|PFM|PFR)\d*\b'),  # PF-1, etc.
        "Mixed Use": re.compile(r'\b(MU|MX)\d*\b'),  # MU-1, etc.
    }

    def __init__(
        self,
        persist_dir: Path,
        collection_name: str = "zoning_docs",
        openai_model: str = "gpt-4o-mini",
        embedding_model: str = "text-embedding-3-small",
    ) -> None:
        # Load .env file from zoning agent directory if dotenv is available
        if load_dotenv is not None:
            override_missing = not bool(os.environ.get("OPENAI_API_KEY"))
            # Get the directory where this file (rag_service.py) is located
            current_file = Path(__file__).resolve()
            # Go up to the zoning_agent directory
            zoning_agent_dir = current_file.parent
            # Look for .env file in zoning_agent directory or src subdirectory
            env_paths = [
                zoning_agent_dir / ".env",
                zoning_agent_dir / "src" / ".env",
            ]
            for env_path in env_paths:
                if env_path.exists():
                    load_dotenv(dotenv_path=env_path, override=override_missing)
                    break
            else:
                # If no .env found, try loading from current directory (standard behavior)
                load_dotenv(override=override_missing)
        
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        # Initialize Chroma persistent client and collection
        anonymized_telemetry = True
        telemetry_env = os.environ.get("CHROMA_TELEMETRY")
        if telemetry_env is not None and telemetry_env.strip().lower() in {"false", "0", "no", "off"}:
            anonymized_telemetry = False
            # Chroma's telemetry toggles have changed names across versions.
            # Set the common env vars as a best-effort suppression of PostHog.
            os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
            os.environ.setdefault("CHROMA_ANONYMIZED_TELEMETRY", "False")
            # Also silence noisy telemetry logger (production-friendly).
            logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)

        def _new_client(db_path: Path) -> chromadb.PersistentClient:
            return chromadb.PersistentClient(
                path=str(db_path),
                settings=Settings(anonymized_telemetry=anonymized_telemetry),
            )

        self.client = _new_client(self.persist_dir)
        
        # Ensure both OpenAI SDK and Chroma embedding function can find a key.
        def _clean_api_key(val: str) -> str:
            cleaned = val.strip()
            if (cleaned.startswith('"') and cleaned.endswith('"')) or (
                cleaned.startswith("'") and cleaned.endswith("'")
            ):
                cleaned = cleaned[1:-1].strip()
            return cleaned

        openai_key = os.environ.get("OPENAI_API_KEY")
        chroma_key = os.environ.get("CHROMA_OPENAI_API_KEY")
        if openai_key:
            os.environ["OPENAI_API_KEY"] = _clean_api_key(openai_key)
        if chroma_key:
            os.environ["CHROMA_OPENAI_API_KEY"] = _clean_api_key(chroma_key)
        openai_key = os.environ.get("OPENAI_API_KEY")
        chroma_key = os.environ.get("CHROMA_OPENAI_API_KEY")
        if openai_key and not chroma_key:
            os.environ["CHROMA_OPENAI_API_KEY"] = openai_key
        elif chroma_key and not openai_key:
            os.environ["OPENAI_API_KEY"] = chroma_key

        # Chroma's OpenAIEmbeddingFunction uses `openai.api_key` internally
        # (legacy OpenAI SDK behavior). To work reliably with OpenAI SDK v1+, we
        # pass the API key explicitly.
        embedding_api_key = os.environ.get("OPENAI_API_KEY")
        
        self.embedding_fn = embedding_functions.OpenAIEmbeddingFunction(
            api_key=embedding_api_key,
            model_name=embedding_model,
        )
        try:
            self.collection = self.client.get_collection(
                name=collection_name,
                embedding_function=self.embedding_fn,
            )
        except KeyError as e:
            # Chroma persistence schema mismatch/corruption (commonly shows up as KeyError: '_type').
            # Auto-heal by backing up the existing DB directory and creating a fresh one.
            if str(e).strip("'") != "_type":
                raise

            backup_dir = self.persist_dir.with_name(
                f"{self.persist_dir.name}_backup_{int(time.time())}"
            )

            def _reset_db_dir() -> Path:
                # 1) Try to move the old directory out of the way.
                if self.persist_dir.exists():
                    try:
                        shutil.move(str(self.persist_dir), str(backup_dir))
                        return self.persist_dir
                    except Exception:
                        # 2) If move fails, try to delete it.
                        try:
                            shutil.rmtree(self.persist_dir)
                            return self.persist_dir
                        except Exception:
                            # 3) If delete fails, use a brand-new directory.
                            return self.persist_dir.with_name(
                                f"{self.persist_dir.name}_fresh_{int(time.time())}"
                            )
                return self.persist_dir

            new_dir = _reset_db_dir()
            new_dir.mkdir(parents=True, exist_ok=True)
            self.persist_dir = new_dir
            self.client = _new_client(self.persist_dir)
            self.collection = self.client.create_collection(
                name=collection_name,
                embedding_function=self.embedding_fn,
            )
        except Exception:
            self.collection = self.client.create_collection(
                name=collection_name,
                embedding_function=self.embedding_fn,
            )

            

        self.openai_model = openai_model
        self.embedding_model = embedding_model
        self._client_openai = OpenAI(api_key=os.environ.get("OPENAI_API_KEY")) if OpenAI else None

    def _embed(self, text: str) -> List[float]:
        """Embed a single string using the official OpenAI client.

        This avoids Chroma's internal OpenAI integration (which can produce hard-to-handle
        exception shapes across dependency versions).
        """
        if not self._client_openai:
            raise OpenAIAuthError("OpenAI client not available")
        try:
            resp = self._client_openai.embeddings.create(model=self.embedding_model, input=text)
            return list(resp.data[0].embedding)
        except Exception as e:
            # Normalize common auth failures.
            status = getattr(e, "status_code", None)
            msg = ""
            try:
                msg = str(e)
            except Exception:
                msg = repr(e)
            if status == 401 or "401" in msg or "invalid_api_key" in msg or "Incorrect API key" in msg:
                raise OpenAIAuthError("OpenAI authentication failed (invalid OPENAI_API_KEY)") from e
            raise

    # -----------------------
    # Jurisdiction & Zone Detection
    # -----------------------
    def _detect_jurisdiction(self, pdf_path: Path, text_sample: str) -> str:
        """Detect if document is City or County based on filename and content."""
        filename = pdf_path.name.lower()
        text_lower = text_sample.lower()

        # Check filename first
        if "county" in filename or "unincorporated" in filename:
            return "San Diego County"
        if "municipal" in filename or "city" in filename or "chapter" in filename:
            return "City of San Diego"

        # Check content patterns
        county_markers = ["unincorporated", "county of san diego", "county zoning ordinance"]
        city_markers = ["municipal code", "city of san diego", "chapter 13"]

        county_score = sum(1 for marker in county_markers if marker in text_lower)
        city_score = sum(1 for marker in city_markers if marker in text_lower)

        if county_score > city_score:
            return "San Diego County"
        elif city_score > county_score:
            return "City of San Diego"
        
        return "Unknown"

    def _extract_zone_categories(self, text: str) -> List[str]:
        """Extract zone categories present in text."""
        categories = []
        for category, pattern in self.ZONE_PATTERNS.items():
            if pattern.search(text):
                categories.append(category)
        return categories

    def _extract_section_number(self, text: str) -> Optional[str]:
        """Extract section number like §1300, §6200, §131.0420, etc."""
        # County format: §1300, §6200
        match = re.search(r'§(\d{4})', text)
        if match:
            return match.group(1)
        
        # City format: §131.0420
        match = re.search(r'§(131\.\d{4})', text)
        if match:
            return match.group(1)
        
        # Alternative format: Section 1300, Section 6200
        match = re.search(r'\bSection\s+(\d{4})\b', text, re.IGNORECASE)
        if match:
            return match.group(1)
        
        return None

    # -----------------------
    # Enhanced Ingestion
    # -----------------------
    def ingest_dir(self, data_dir: Path) -> int:
        """Ingest all PDFs from data_dir with enhanced metadata extraction."""
        data_dir = Path(data_dir)
        if not data_dir.exists():
            return 0

        total_added = 0
        for pdf_path in data_dir.glob("*.pdf"):
            added = self._ingest_pdf(pdf_path)
            total_added += added
        return total_added

    def _ingest_pdf(self, pdf_path: Path, chunk_chars: int = 1000, overlap: int = 200) -> int:
        """Enhanced PDF ingestion with jurisdiction and zone detection."""
        reader = PdfReader(str(pdf_path))
        
        # Extract text per page
        pages = []
        for i, page in enumerate(reader.pages):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            pages.append((i + 1, text))

        # Sample first 3 pages for jurisdiction detection
        sample_text = "\n".join([text for _, text in pages[:3]])
        jurisdiction = self._detect_jurisdiction(pdf_path, sample_text)

        # Create chunks with enhanced metadata
        docs: List[str] = []
        metadatas: List[Dict[str, Any]] = []
        ids: List[str] = []

        buf = ""
        start_page = 1
        
        for (page_num, text) in pages:
            if not text:
                continue
            
            # Split by section headers for better boundaries
            paragraphs = self._split_with_sections(text)
            
            for para in paragraphs:
                para = para.strip()
                if not para or len(para) < 50:  # Skip very short chunks
                    continue
                
                # Add paragraph to buffer
                if buf:
                    buf += "\n\n" + para
                else:
                    buf = para
                
                if len(buf) >= chunk_chars:
                    # Extract metadata from chunk
                    zone_categories = self._extract_zone_categories(buf)
                    section_num = self._extract_section_number(buf)
                    
                    chunk_id = f"{pdf_path.stem}:{start_page}-{page_num}:{uuid.uuid4().hex[:8]}"
                    docs.append(buf)
                    metadatas.append({
                        "source": str(pdf_path.name),
                        "jurisdiction": jurisdiction,
                        "zone_categories": ",".join(zone_categories) if zone_categories else "",
                        "section": section_num or "",
                        "start_page": start_page,
                        "end_page": page_num,
                        "ingested_ts": int(time.time()),
                    })
                    ids.append(chunk_id)
                    
                    # Start next chunk with overlap
                    buf = buf[-overlap:]
                    start_page = page_num
        
        # Handle remaining buffer
        if buf and len(buf) >= 100:
            zone_categories = self._extract_zone_categories(buf)
            section_num = self._extract_section_number(buf)
            
            chunk_id = f"{pdf_path.stem}:{start_page}-{pages[-1][0]}:{uuid.uuid4().hex[:8]}"
            docs.append(buf)
            metadatas.append({
                "source": str(pdf_path.name),
                "jurisdiction": jurisdiction,
                "zone_categories": ",".join(zone_categories) if zone_categories else "",
                "section": section_num or "",
                "start_page": start_page,
                "end_page": pages[-1][0],
                "ingested_ts": int(time.time()),
            })
            ids.append(chunk_id)

        if not docs:
            return 0

        # Filter out already-added ids
        existing = set()
        try:
            for i in range(0, len(ids), 100):
                batch_ids = ids[i:i+100]
                got = self.collection.get(ids=batch_ids)
                existing.update(got.get("ids") or [])
        except Exception:
            existing = set()

        to_add = [i for i, _id in enumerate(ids) if _id not in existing]
        if not to_add:
            return 0

        self.collection.add(
            ids=[ids[i] for i in to_add],
            documents=[docs[i] for i in to_add],
            metadatas=[metadatas[i] for i in to_add],
        )
        return len(to_add)
    

    vector_ids = q_vector.get("ids", [[]])[0]
        vector_docs = q_vector.get("documents", [[]])[0]
        vector_metas = q_vector.get("metadatas", [[]])[0]
        vector_dists = q_vector.get("distances", [[]])[0]

        results = {}

        # Add vector results
        for _id, doc, meta, dist in zip(vector_ids, vector_docs, vector_metas, vector_dists):
            score = 1.0 - (dist if dist is not None else 0.0)
            results[_id] = {
                "text": doc,
                "metadata": meta or {},
                "vector_score": score,
                "keyword_score": 0.0
            }

        # Hybrid: add keyword search
        if hybrid:
            # Simple keyword search using where_document contains
            query_lower = query.lower()
            keywords = re.findall(r'\b\w+\b', query_lower)
            # Use the most important keywords (nouns, etc.), but for simplicity, all
            keyword_results = self.collection.query(
                query_texts=[query],  # Chroma can do text query
                n_results=over_k,
                where=where_filter if where_filter else None,
            )
            kw_ids = keyword_results.get("ids", [[]])[0]
            kw_docs = keyword_results.get("documents", [[]])[0]
            kw_metas = keyword_results.get("metadatas", [[]])[0]
            kw_dists = keyword_results.get("distances", [[]])[0]

            
    def _split_with_sections(self, text: str) -> List[str]:
        """Split text respecting section boundaries."""
        # Split on section headers (§1300, Section 1300, etc.)
        section_pattern = re.compile(r'(§\d{4}|Section\s+\d{4})', re.IGNORECASE)
        
        # If no sections found, fall back to paragraph split
        if not section_pattern.search(text):
            return text.split("\n\n")
        
        # Split keeping section headers
        parts = section_pattern.split(text)
        paragraphs = []
        
        for i in range(0, len(parts), 2):
            if i + 1 < len(parts):
                # Recombine section header with its content
                paragraphs.append(parts[i] + parts[i+1])
            else:
                paragraphs.append(parts[i])
        
        return paragraphs

    # -----------------------
    # Enhanced Retrieval with Filtering
    # -----------------------
    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        mmr: bool = True,
        jurisdiction_filter: Optional[str] = None,
        zone_filter: Optional[str] = None,
        hybrid: bool = False,
    ) -> List[RetrievedChunk]:
        """Enhanced retrieval with jurisdiction and zone filtering.
        
        Args:
            query: Search query
            top_k: Number of results to return
            mmr: Whether to use MMR reranking
            jurisdiction_filter: Filter by "San Diego County" or "City of San Diego"
            zone_filter: Filter by zone category ("Agricultural", "Residential", etc.)
            hybrid: Whether to use hybrid search (vector + keyword)
        """
        # Build where filter
        where_filter = {}
        if jurisdiction_filter:
            where_filter["jurisdiction"] = jurisdiction_filter
        
        # If zone filter specified, we'll post-filter since Chroma doesn't support "contains"
        # on comma-separated strings directly
        
        # First pass: overfetch with jurisdiction filter (smaller for speed)
        over_k = max(top_k * 2, 8)

        # Embed query ourselves (production: consistent exceptions & auth handling)
        q_emb = self._embed(query)

        # Vector search
        q_vector = self.collection.query(
            query_embeddings=[q_emb],
            n_results=over_k,
            where=where_filter if where_filter else None,
        )

        

        if not ids:
            return []

        # Post-filter by zone category if specified
        if zone_filter:
            filtered_ids = []
            filtered_docs = []
            filtered_metas = []
            for _id, doc, meta in zip(ids, docs, metas):
                zone_cats = meta.get("zone_categories", "")
                if zone_filter in zone_cats:
                    filtered_ids.append(_id)
                    filtered_docs.append(doc)
                    filtered_metas.append(meta)
            ids, docs, metas = filtered_ids, filtered_docs, filtered_metas

        if not ids:
            return []

        # Combine scores
        combined_scores = []
        for _id in ids:
            v_score = results[_id]["vector_score"]
            k_score = results[_id]["keyword_score"]
            combined = 0.7 * v_score + 0.3 * k_score  # Weight vector more
            combined_scores.append(combined)

        # Sort by combined score
        sorted_indices = sorted(range(len(combined_scores)), key=lambda i: combined_scores[i], reverse=True)

        ids = [ids[i] for i in sorted_indices]
        docs = [docs[i] for i in sorted_indices]
        metas = [metas[i] for i in sorted_indices]
        combined_scores = [combined_scores[i] for i in sorted_indices]

        # If MMR enabled, apply it
        if mmr and len(ids) > top_k:
            # Get embeddings for MMR
            got = self.collection.get(ids=ids[:top_k*2], include=["embeddings"])
            emb_list = got.get("embeddings")
            if emb_list is not None:
                try:
                    if hasattr(emb_list, "tolist"):
                        emb_list = emb_list.tolist()
                except Exception:
                    pass
                order = self._mmr(q_emb, emb_list, top_k=top_k, lambda_mult=0.4)
                selected_ids = [ids[i] for i in order]
                selected_docs = [docs[i] for i in order]
                selected_metas = [metas[i] for i in order]
                selected_scores = [combined_scores[i] for i in order]
                ids, docs, metas, combined_scores = selected_ids, selected_docs, selected_metas, selected_scores

        # Return top_k
        return [RetrievedChunk(
            id=_id,
            text=doc,
            score=score,
            metadata=meta,
        ) for _id, doc, score, meta in zip(ids[:top_k], docs[:top_k], combined_scores[:top_k], metas[:top_k])]

    def _mmr(self, query_vec: List[float], doc_vecs: List[List[float]], top_k: int, lambda_mult: float = 0.5) -> List[int]:
        """Simple MMR selection given query embedding and doc embeddings."""
        import numpy as np
        q = np.array(query_vec)
        D = np.array(doc_vecs)
        # Normalize
        q = q / (np.linalg.norm(q) + 1e-12)
        D = D / (np.linalg.norm(D, axis=1, keepdims=True) + 1e-12)
        sim_to_query = D @ q
        selected: List[int] = []
        candidates = set(range(len(doc_vecs)))
        while len(selected) < min(top_k, len(doc_vecs)) and candidates:
            if not selected:
                i = int(np.argmax(sim_to_query))
                selected.append(i)
                candidates.remove(i)
                continue
            # diversity term: max sim to already selected
            max_sim_selected = []
            for i in range(len(doc_vecs)):
                if i in candidates:
                    sims = []
                    for j in selected:
                        sims.append(D[i] @ D[j])
                    max_sim_selected.append(max(sims) if sims else 0.0)
                else:
                    max_sim_selected.append(-1e9)
            max_sim_selected = np.array(max_sim_selected)
            # MMR score
            scores = lambda_mult * sim_to_query + (1 - lambda_mult) * (1 - max_sim_selected)
            # mask out non-candidates
            mask = np.full_like(scores, -1e9, dtype=float)
            for i in candidates:
                mask[i] = scores[i]
            i_next = int(np.argmax(mask))
            selected.append(i_next)
            candidates.remove(i_next)
        return selected

    # -----------------------
    # Enhanced Answering
    # -----------------------
    def answer(
        self, 
        question: str, 
        parcel_ctx: Optional[Dict[str, Any]], 
        retrieved: List[RetrievedChunk]
    ) -> str:
        """Enhanced answer generation with jurisdiction-aware prompting."""
        if not self._client_openai:
            # Fallback: return a deterministic text
            lines = [f"Question: {question}"]
            if parcel_ctx:
                lines.append("Parcel Context:")
                for k in ["APN", "JURISDICTION", "ZONING_CODE", "GP_LAND_USE", "MAX_HEIGHT", "MIN_LOT_SIZE"]:
                    if k in parcel_ctx:
                        lines.append(f"- {k}: {parcel_ctx.get(k)}")
            lines.append("Relevant Chunks:")
            for r in retrieved[:4]:
                src = r.metadata.get("source")
                juris = r.metadata.get("jurisdiction")
                sect = r.metadata.get("section")
                lines.append(f"[{juris} - {src} §{sect}] {r.text[:200]}...")
            return "\n".join(lines)

        # Extract jurisdiction and zoning info
        jurisdiction = parcel_ctx.get("JURISDICTION", "") if parcel_ctx else ""
        zoning_code = parcel_ctx.get("ZONING_CODE", "") if parcel_ctx else ""
        
        # Determine zone category
        zone_category = self._get_zone_category(zoning_code)

        # Build enhanced system prompt
        system = f"""You are a San Diego zoning compliance expert.

**CRITICAL RULES:**
1. This parcel is in **{jurisdiction}**.
   - If County → cite ONLY County Zoning Ordinance sections (§1000-9999)
   - If City → cite ONLY San Diego Municipal Code Chapter 13 (§131.xxxx)
2. For {zoning_code} zone ({zone_category} category):
   - Explain allowed uses from the use table
   - State minimum lot size, maximum height, setbacks
   - Mention any special requirements or permits needed
3. ALWAYS cite specific section numbers (e.g., "County Ordinance §1300")
4. For suitability/feasibility questions:
   - Discuss development requirements based on regulations
   - Mention practical site constraints (utilities, access, slopes)
   - Avoid giving financial advice; suggest consulting professionals
5. If information is not in the provided context, say you don't have that specific regulation and suggest checking with County/City Planning.

**RESPONSE STRUCTURE:**
- Start with a direct answer to the question
- Cite relevant sections and explain key requirements
- Provide practical recommendations
- Use evidence from the retrieved excerpts

Answer based ONLY on the provided parcel context and retrieved excerpts."""

        # Build compact context string
        ctx_lines: List[str] = []
        if parcel_ctx:
            ctx_lines.append("**Parcel Context:**")
            for k in ["APN", "JURISDICTION", "ZONING_CODE", "GP_LAND_USE", "MAX_HEIGHT", "MIN_LOT_SIZE"]:
                v = parcel_ctx.get(k)
                if v is not None:
                    ctx_lines.append(f"- {k}: {v}")
        
        if retrieved:
            ctx_lines.append("\n**Relevant Zoning Regulations:**")
            for r in retrieved[:6]:
                src = r.metadata.get("source", "")
                juris = r.metadata.get("jurisdiction", "")
                sect = r.metadata.get("section", "")
                sp = r.metadata.get("start_page", "")
                ep = r.metadata.get("end_page", "")
                
                citation = f"[{juris}"
                if sect:
                    citation += f" §{sect}"
                citation += f", {src} p.{sp}-{ep}]"
                
                ctx_lines.append(f"{citation}\n{r.text}\n")

        user_prompt = (
            "\n".join(ctx_lines)
            + f"\n\n**Question:** {question}"
            + "\n\nProvide a clear, accurate answer with proper citations (Source §section, p.page)."
        )

        resp = self._client_openai.chat.completions.create(
            model=self.openai_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""

    def _get_zone_category(self, zoning_code: str) -> str:
        """Determine zone category from zoning code."""
        if not zoning_code:
            return "Unknown"
        
        for category, pattern in self.ZONE_PATTERNS.items():
            if pattern.search(zoning_code):
                return category
        
        return "Unknown"

    # -----------------------
    # Enhanced Query Construction
    # -----------------------
    def construct_query(self, question: str, parcel_ctx: Optional[Dict[str, Any]]) -> str:
        """Construct search query with jurisdiction and zone hints."""
        parts = [question]
        if parcel_ctx:
            z = parcel_ctx.get("ZONING_CODE")
            j = parcel_ctx.get("JURISDICTION") or parcel_ctx.get("Name")
            gp = parcel_ctx.get("GP_LAND_USE") or parcel_ctx.get("GP_LU_DESC")
            hints = []
            
            if j:
                # Normalize jurisdiction
                if "COUNTY" in j.upper():
                    hints.append("county zoning ordinance")
                elif "CITY" in j.upper() or "SAN DIEGO" in j.upper():
                    hints.append("municipal code")
                else:
                    hints.append(f"jurisdiction: {j}")
            
            if z:
                hints.append(f"{z} zone")
                # Add zone category hint
                category = self._get_zone_category(z)
                if category != "Unknown":
                    hints.append(f"{category.lower()} use")
            
            if gp:
                hints.append(f"general plan: {gp}")
            
            if hints:
                parts.append("(" + ", ".join(hints) + ")")
        
        return " ".join(parts)

    def get_jurisdiction_filter(self, parcel_ctx: Optional[Dict[str, Any]]) -> Optional[str]:
        """Extract jurisdiction filter from parcel context."""
        if not parcel_ctx:
            return None
        
        jurisdiction = parcel_ctx.get("JURISDICTION", "")
        if "COUNTY" in jurisdiction.upper():
            return "San Diego County"
        elif "CITY" in jurisdiction.upper() or "SAN DIEGO" in jurisdiction.upper():
            return "City of San Diego"
        
        return None

    def get_zone_filter(self, parcel_ctx: Optional[Dict[str, Any]]) -> Optional[str]:
        """Extract zone category filter from parcel context."""
        if not parcel_ctx:
            return None
        
        zoning_code = parcel_ctx.get("ZONING_CODE", "")
        category = self._get_zone_category(zoning_code)
        
        return category if category != "Unknown" else None


# Simple in-memory chat/session store
class ChatSessionStore:
    def __init__(self) -> None:
        self._store: Dict[str, Dict[str, Any]] = {}

    def ensure(self, session_id: Optional[str]) -> str:
        if session_id and session_id in self._store:
            return session_id
        sid = session_id or uuid.uuid4().hex
        if sid not in self._store:
            self._store[sid] = {"apn": None, "parcel_ctx": None, "ts": time.time()}
        return sid

    def set_parcel(self, session_id: str, apn: Optional[str], ctx: Optional[Dict[str, Any]]) -> None:
        entry = self._store.setdefault(session_id, {})
        entry["apn"] = apn
        entry["parcel_ctx"] = ctx
        entry["ts"] = time.time()

    def get_parcel(self, session_id: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        entry = self._store.get(session_id) or {}
        return entry.get("apn"), entry.get("parcel_ctx")
