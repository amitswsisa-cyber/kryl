from __future__ import annotations

import os

from kryl.models import RawItem

try:
    from datasketch import MinHash, MinHashLSH
except ImportError:
    MinHash = None
    MinHashLSH = None

try:
    from google import genai
except ImportError:
    genai = None

try:
    import numpy as np
except ImportError:
    np = None


class Deduplicator:
    def __init__(self) -> None:
        self.exact_threshold = 0.7  # For MinHash (exact duplicates/paraphrases)
        self.semantic_threshold = 0.85  # For Embeddings (same topic)
        
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key and genai:
            self.client = genai.Client(api_key=api_key)
        else:
            self.client = None

    def deduplicate(self, items: list[RawItem]) -> list[RawItem]:
        if not items:
            return []
            
        # 1. MinHash Deduplication (Fast)
        unique_items = self._minhash_dedup(items) if MinHash and MinHashLSH else self._simple_dedup(items)
        print(f"[Dedup] After MinHash exact dedup: {len(unique_items)} items (from {len(items)})")
        
        # 2. Semantic Clustering (Deep)
        if self.client and np is not None and len(unique_items) > 1:
            clustered_items = self._semantic_clustering(unique_items)
            print(f"[Dedup] After Semantic clustering: {len(clustered_items)} items")
            return clustered_items
            
        return unique_items

    def _create_minhash(self, text: str, num_perm: int = 128):
        m = MinHash(num_perm=num_perm)
        words = text.lower().split()
        for i in range(max(1, len(words) - 2)):
            shingle = " ".join(words[i : i + 3])
            m.update(shingle.encode("utf8"))
        return m

    def _minhash_dedup(self, items: list[RawItem]) -> list[RawItem]:
        lsh = MinHashLSH(threshold=self.exact_threshold, num_perm=128)
        unique_items: list[RawItem] = []
        
        for idx, item in enumerate(items):
            text = item.content or item.title or ""
            m = self._create_minhash(text)
            
            result = lsh.query(m)
            if not result:
                # Not a duplicate, add it
                key = f"item_{idx}"
                lsh.insert(key, m)
                unique_items.append(item)
            else:
                # It's a duplicate. We keep the first one we saw
                pass
                
        return unique_items

    def _simple_dedup(self, items: list[RawItem]) -> list[RawItem]:
        seen: set[str] = set()
        unique_items: list[RawItem] = []
        for item in items:
            key = " ".join((item.title or item.url).lower().split())
            if key in seen:
                continue
            seen.add(key)
            unique_items.append(item)
        return unique_items

    def _semantic_clustering(self, items: list[RawItem]) -> list[RawItem]:
        texts = [item.title for item in items]
        
        # Fetch embeddings concurrently (High speed for Paid Tier)
        try:
            from concurrent.futures import ThreadPoolExecutor
            
            def get_embedding(text):
                res = self.client.models.embed_content(
                    model="gemini-embedding-2",
                    contents=text,
                )
                return res.embeddings[0].values
                
            # Increase workers for faster processing on paid tier
            with ThreadPoolExecutor(max_workers=20) as executor:
                embeddings = list(executor.map(get_embedding, texts))
                
        except Exception as e:
            print(f"[Dedup] Embedding failed: {e}. Falling back to MinHash only.")
            return items
            
        # Convert to numpy for fast cosine similarity
        emb_matrix = np.array(embeddings)
        
        # Normalize vectors to calculate cosine similarity via dot product
        norms = np.linalg.norm(emb_matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1
        emb_matrix = emb_matrix / norms
        
        # Compute pairwise similarities
        similarity_matrix = np.dot(emb_matrix, emb_matrix.T)
        
        clusters = []
        visited = set()
        
        for i in range(len(items)):
            if i in visited:
                continue
                
            current_cluster = [items[i]]
            visited.add(i)
            
            for j in range(i + 1, len(items)):
                if j not in visited and similarity_matrix[i, j] >= self.semantic_threshold:
                    current_cluster.append(items[j])
                    visited.add(j)
                    
            clusters.append(current_cluster)
            
        # Select representative from each cluster
        representatives = []
        for cluster in clusters:
            if len(cluster) == 1:
                representatives.append(cluster[0])
            else:
                # Pick highest engagement
                best_item = max(cluster, key=lambda x: x.engagement)
                representatives.append(best_item)
                
        return representatives
