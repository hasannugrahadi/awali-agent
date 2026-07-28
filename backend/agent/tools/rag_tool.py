import re

from langchain.tools import tool

from backend.core.config import settings
from backend.core.database import get_connection
from backend.core.logger import log_step
from backend.pipeline.embedding import get_embedding_model

_embedding_model = None

_DOCUMENT_HINTS = {
    "skripsi": "Pedoman Skripsi dan Tugas Akhir",
    "ta": "Pedoman Skripsi dan Tugas Akhir",
    "tugas akhir": "Pedoman Skripsi dan Tugas Akhir",
    "magang": "Pedoman Magang",
    "cuti": "Peraturan Akademik",
    "semester": "Peraturan Akademik",
    "nilai": "Peraturan Akademik",
    "etik": "Kode Etik Mahasiswa",
}

def _get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        log_step("RAG: Memuat embedding model...")
        _embedding_model = get_embedding_model()
        log_step("RAG: Embedding model siap.")
    return _embedding_model


def init_rag_embedding():
    _get_embedding_model()


def _search_chunks(query: str, limit: int):
    normalized = query.lower()
    
    # 1. Kumpulkan dokumen target
    target_documents = []
    for keyword, document in _DOCUMENT_HINTS.items():
        if re.search(rf"\b{re.escape(keyword)}\b", normalized):
            target_documents.append(document)
            
    target_documents = list(dict.fromkeys(target_documents))
    
    target_ilike = [f"%{doc}%" for doc in target_documents]

    if target_ilike:
        log_step(f"RAG: Keyword terdeteksi! Memfilter pencarian hanya pada dokumen mirip: {target_ilike}")
    else:
        log_step("RAG: Keyword tidak terdeteksi. Mencari di SEMUA dokumen (rentan bias).")

    query_embedding = _get_embedding_model().embed_query(
        f"passage: {query}"
    )

    # --- TAMBAHAN: Cetak 10 vektor pertama dari Kueri ---
    print(f"\nQuery Embedding: {query_embedding[:10]}\n")

    embedding_str = "[" + ",".join(map(str, query_embedding)) + "]"

    with get_connection() as conn:
        with conn.cursor() as cur:
            # --- MODIFIKASI: Menambahkan c.embedding::text pada SELECT ---
            if target_ilike:
                sql = """
                    SELECT
                        c.id_chunk,
                        c.isi_chunk,
                        d.nama_dokumen,
                        1 - (c.embedding <=> %s::vector) AS similarity,
                        c.embedding::text 
                    FROM chunk_dokumen c
                    JOIN dokumen_akademik d
                        ON d.id_dokumen = c.id_dokumen
                    WHERE d.nama_dokumen ILIKE ANY(%s)
                    ORDER BY c.embedding <=> %s::vector ASC
                    LIMIT %s;
                """
                cur.execute(sql, (embedding_str, target_ilike, embedding_str, limit))
            else:
                sql = """
                    SELECT
                        c.id_chunk,
                        c.isi_chunk,
                        d.nama_dokumen,
                        1 - (c.embedding <=> %s::vector) AS similarity,
                        c.embedding::text
                    FROM chunk_dokumen c
                    JOIN dokumen_akademik d
                        ON d.id_dokumen = c.id_dokumen
                    ORDER BY c.embedding <=> %s::vector ASC
                    LIMIT %s;
                """
                cur.execute(sql, (embedding_str, embedding_str, limit))

            rows = cur.fetchall()

    # --- TAMBAHAN: Ekstrak, cetak, dan rapikan kembali hasil ---
    final_rows = []
    for row in rows:
        id_chunk = row[0]
        isi_chunk = row[1]
        nama_dokumen = row[2]
        similarity = row[3]
        chunk_embedding_str = row[4] # Menangkap hasil c.embedding::text

        # Mengubah string array pgvector ("[0.12, -0.34, ...]") menjadi list float Python
        chunk_embedding_list = [float(x) for x in chunk_embedding_str.strip('[]').split(',')]

        # Cetak 10 vektor pertama dari chunk yang didapat
        print(f"[INFO] Chunk ID: {id_chunk} | Dokumen: {nama_dokumen}")
        print(f"       Chunk Embedding (Top 10): {chunk_embedding_list[:10]}")

        # Masukkan kembali ke list tanpa kolom embedding agar struktur kembalian (return)
        # tetap sama seperti fungsi orisinal (id_chunk, isi_chunk, nama_dokumen, similarity)
        final_rows.append((id_chunk, isi_chunk, nama_dokumen, similarity))

    return final_rows


def _preview_chunk(text: str, max_length: int = 220) -> str:
    preview = " ".join(str(text or "").split())
    if len(preview) <= max_length:
        return preview
    return preview[: max_length - 3] + "..."


def _prepare_chunk_for_context(text: str, max_length: int) -> str:
    content = " ".join(str(text or "").replace("|", "/").split())
    if len(content) <= max_length:
        return content
    return content[: max_length - 3] + "..."


def _log_retrieved_chunks(rows) -> None:
    for index, row in enumerate(rows, start=1):
        id_chunk, isi_chunk, nama_dokumen, distance = row
        log_step(
            "RAG: chunk "
            f"#{index} id_chunk={id_chunk} dokumen='{nama_dokumen}' "
            f"distance={distance} preview='{_preview_chunk(isi_chunk)}'"
        )


def _format_search_results(rows) -> str:
    lines = [
        "Gunakan hanya sumber berikut."
        "JAWABAN KELUARAN HARUS SESUAI DENGAN HASIL DOKUMEN YANG DIDAPAT DAN PERTANYAAN YANG DIBERIKAN, JANGAN MENYISIPKAN INFORMASI YANG TIDAK RELEVAN"
        "Berikan sumber nama dokumen yang sesuai dengan hasil pencarian."
        "jangan keluarkan tag html seperti <br>"
    ]

    for i, row in enumerate(rows, start=1):
        id_chunk, isi_chunk, nama_dokumen, distance = row

        context = _prepare_chunk_for_context(
            isi_chunk,
            settings.retrieval_chunk_max_chars,
        )

        log_step(
            f"{nama_dokumen} | chunk={id_chunk} | distance={distance:.4f}"
        )

        lines.append(
            f"Sumber {i}\n"
            f"Dokumen: {nama_dokumen}\n"
            f"ID chunk: {id_chunk}\n"
            f"Jarak: {distance:.4f}\n"
            f"Isi: {context}"
        )

    return "\n\n".join(lines)


@tool
def search_dokumen_akademik(
    query: str,
) -> str:
    """Mencari informasi pada dokumen akademik kampus atau menampilkan daftar dokumen yang tersedia."""
    log_step(f"RAG: mencari dokumen untuk: '{query}'")
    rows = _search_chunks(query, settings.retrieval_top_k)
    if not rows:
        return "Tidak ditemukan informasi yang relevan pada dokumen akademik."

    log_step(f"RAG: ditemukan {len(rows)} chunk.")
    _log_retrieved_chunks(rows)
    return _format_search_results(rows)
