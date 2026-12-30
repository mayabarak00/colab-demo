"""Small-corpus semantic retrieval. Embeddings persist in Store; no invented vectors.

Cosine scoring is Python-side, not pgvector ANN. lexical mode is an explicit,
offline baseline. A changed corpus or embedding model requires re-indexing.
"""
import hashlib
import math
import re
from pathlib import Path

EMBEDDING_MODEL = 'text-embedding-3-small'


def split_document(text):
    """Keep headings with their body and isolate numbered professional steps."""
    heading = ''
    chunks = []
    for paragraph in text.split('\n\n'):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if paragraph.startswith('#') and '\n' not in paragraph:
            heading = paragraph.lstrip('# ').strip()
            continue
        lines = paragraph.splitlines()
        numbered = any(re.match(r'^\d+\.\s', line) for line in lines)
        units = lines if numbered else [paragraph]
        for unit in units:
            if unit.strip():
                chunks.append((heading + '\n' + unit).strip())
    return chunks


class TrainingIndex:
    def __init__(self, store, workspace, directory, embeddings=None):
        self.store, self.embeddings = store, embeddings
        self.namespace = ('chef', workspace, 'knowledge')
        self.directory = Path(directory)

    def index(self):
        chunks = []
        for file in sorted(self.directory.glob('*.md')):
            # Only curated demo corpus, never scan private client files.
            for section, text in enumerate(split_document(file.read_text(encoding='utf-8')), 1):
                if text.strip():
                    chunks.append({'source': file.name, 'section': section, 'text': text,
                                   'provenance': 'synthetic_demo', 'status': 'demo_only'})
        vectors = self.embeddings.embed_documents([c['text'] for c in chunks]) if self.embeddings and chunks else [None] * len(chunks)
        if len(vectors) != len(chunks):
            raise ValueError('Embedding count mismatch')
        # Build new generation before switching active manifest.
        fingerprint = hashlib.sha256(repr((chunks, EMBEDDING_MODEL, bool(self.embeddings), 'step-chunks-v2')).encode()).hexdigest()[:20]
        for number, (chunk, vector) in enumerate(zip(chunks, vectors)):
            self.store.put(self.namespace + (fingerprint,), str(number), {**chunk, 'vector': vector})
        self.store.put(self.namespace, 'manifest', {'generation': fingerprint, 'count': len(chunks),
                                                   'mode': 'semantic' if self.embeddings else 'lexical',
                                                   'embedding_model': EMBEDDING_MODEL if self.embeddings else None})
        return {'chunks': len(chunks), 'mode': 'semantic' if self.embeddings else 'lexical'}

    def search(self, query, limit=4):
        manifest = self.store.get(self.namespace, 'manifest')
        if not manifest:
            return []
        info = manifest.value
        if (info['mode'] == 'semantic') != bool(self.embeddings):
            raise ValueError('Index/query mode mismatch; re-index explicitly')
        q = self.embeddings.embed_query(query) if self.embeddings else None
        words = set(re.findall(r'\w+', query.lower()))
        ranked = []
        for offset in range(0, info['count'], 100):
            for item in self.store.search(self.namespace + (info['generation'],), limit=100, offset=offset):
                row = item.value
                if q is not None:
                    v = row['vector']
                    if len(q) != len(v):
                        raise ValueError('Embedding dimensions mismatch')
                    divisor = math.sqrt(sum(x*x for x in q) * sum(x*x for x in v))
                    cosine = sum(a*b for a,b in zip(q,v))/divisor if divisor else 0
                    overlap = len(words & set(re.findall(r'\w+', row['text'].lower()))) / max(1,len(words))
                    score = cosine + 0.15 * overlap
                else:
                    score = len(words & set(re.findall(r'\w+', row['text'].lower())))
                if score > 0:
                    ranked.append({k: v for k,v in row.items() if k != 'vector'} | {'score': score, 'retrieval': info['mode']})
        return sorted(ranked, key=lambda x: (-x['score'], x['source'], x['section']))[:limit]
