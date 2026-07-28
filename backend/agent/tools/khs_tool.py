
from __future__ import annotations

import re
from pathlib import Path

import pdfplumber

from langchain.tools import tool, ToolRuntime

from backend.agent.context import UserContext
from backend.core.database import get_connection
from backend.core.logger import log_step

KHS_UPLOAD_DIR = Path("/tmp/awali_khs").resolve()

def _extract_header(text: str) -> dict[str, str]:
    """Ekstrak informasi header KHS dari teks halaman pertama."""
    patterns = {
        "nama": r"NAMA\s*:\s*(.+)",
        "nim": r"NIM\s*:\s*(.+)",
        "jurusan": r"JURUSAN\s*:\s*(.+)",
        "program_studi": r"PROGRAM STUDI\s*:\s*(.+)",
        "status": r"STATUS\s*:\s*(.+)",
        "semester_label": r"SEMESTER\s+(GANJIL|GENAP)\s+(\d{4}/\d{4})",
    }
    header: dict[str, str] = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            if key == "semester_label":
                header["jenis_semester"] = match.group(1).strip()
                header["tahun_akademik"] = match.group(2).strip()
            else:
                header[key] = match.group(1).strip()
    return header


def _parse_table(tables: list) -> list[dict]:
    """Parse tabel pdfplumber menjadi list of dict nilai."""
    if not tables:
        return []
        
    for table in tables:
        rows = [row for row in table if row and any(cell for cell in row)]
        if len(rows) < 2:
            continue

        header_idx = None
        for i, row in enumerate(rows):
            joined = " ".join(str(c or "") for c in row).upper()
            if "KODE" in joined and "MATA KULIAH" in joined:
                header_idx = i
                break

        if header_idx is None:
            continue

        data_rows: list[dict] = []
        for row in rows[header_idx + 1 :]:
            cells = [str(c or "").strip() for c in row]

            joined = " ".join(cells).lower()
            if "catatan" in joined or "jumlah" in joined or "rata" in joined:
                break

            if len(cells) < 7:
                continue
            if not cells[0].isdigit():
                continue

            try:
                data_rows.append(
                    {
                        "no": int(cells[0]),
                        "kode": cells[1],
                        "mata_kuliah": cells[2],
                        "hm": cells[3],
                        "am": float(cells[4]) if cells[4] else 0.0,
                        "k": int(cells[5]) if cells[5] else 0,
                        "m": int(cells[6]) if cells[6] else 0,
                    }
                )
            except (ValueError, IndexError):
                continue

        if data_rows:
            return data_rows

    return []


def _extract_khs(file_path: str) -> dict:
    """Ekstrak seluruh data dari file PDF KHS."""
    path = Path(file_path).expanduser().resolve()
    if not path.is_relative_to(KHS_UPLOAD_DIR):
        raise ValueError("Path KHS tidak valid. Upload file melalui tombol KHS terlebih dahulu.")
    if not path.exists():
        raise FileNotFoundError(f"File KHS tidak ditemukan: {file_path}")

    with pdfplumber.open(path) as pdf:
        if not pdf.pages:
            raise ValueError("File PDF kosong.")

        page = pdf.pages[0]
        text = page.extract_text() or ""
        tables = page.extract_tables()

    header = _extract_header(text)
    nilai_rows = _parse_table(tables)

    # Hitung IP
    total_k = sum(row["k"] for row in nilai_rows)
    total_m = sum(row["m"] for row in nilai_rows)
    ip = round(total_m / total_k, 2) if total_k > 0 else 0.0

    return {
        "header": header,
        "nilai": nilai_rows,
        "total_sks": total_k,
        "total_mutu": total_m,
        "ip_semester": ip,
    }


def _get_semester_mahasiswa(id_mahasiswa: int) -> int | None:
    """Ambil semester saat ini dari tabel mahasiswa."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT semester FROM mahasiswa WHERE id_mahasiswa = %s",
                (id_mahasiswa,),
            )
            row = cur.fetchone()
    if row and row[0]:
        try:
            return int(row[0])
        except ValueError:
            return None
    return None


def _get_matkul_semester(semester: int, id_program_studi: int) -> list[dict]:
    """Query mata kuliah untuk semester tertentu dari DB."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT kode_mk, nama_mk
                FROM matakuliah
                WHERE semester = %s AND id_program_studi = %s
                ORDER BY kode_mk
                """,
                (semester, id_program_studi),
            )
            rows = cur.fetchall()
    return [{"kode": r[0], "nama": r[1]} for r in rows]


# ── Tool ───────────────────────────────────────────────────────────

@tool
def analisis_khs(
    file_path: str,
    runtime: ToolRuntime[UserContext],
) -> str:
    """Analisis Kartu Hasil Studi (KHS) dari file PDF."""
    ctx = runtime.context

    if ctx.role != "mahasiswa":
        return "Tool ini hanya dapat digunakan oleh mahasiswa."

    log_step(f"KHS: mengekstrak data dari {file_path}")

    try:
        data = _extract_khs(file_path)
    except FileNotFoundError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error saat membaca file KHS: {e}"

    nilai = data["nilai"]

    if not nilai:
        return "Tidak dapat mengekstrak tabel nilai dari file KHS. Pastikan file PDF valid."

    lines: list[str] = []

    # 1. MASUKKAN SEMUA NILAI TERLEBIH DAHULU
    lines.append("DAFTAR SEMUA MATAKULIAH SEMESTER INI:")
    for row in nilai:
        lines.append(f"- {row['mata_kuliah']}: {row['hm']} (AM={row['am']})")
    lines.append("")

    # 2. HIGHLIGHT MATAKULIAH LEMAH
    weak = [r for r in nilai if r["am"] < 3.5]
    if weak:
        lines.append("MATAKULIAH YANG PERLU PERHATIAN KHUSUS (AM < 3.5):")
        for row in weak:
            lines.append(
                f"- {row['mata_kuliah']} ({row['hm']}, AM={row['am']})"
            )
        lines.append("")

    # 3. MASUKKAN MATAKULIAH SEMESTER DEPAN (Kodemu sudah benar)
    if ctx.id_mahasiswa and ctx.id_program_studi:
        current_sem = _get_semester_mahasiswa(ctx.id_mahasiswa)
        if current_sem:
            next_sem = current_sem + 1
            next_matkul = _get_matkul_semester(next_sem, ctx.id_program_studi)
            if next_matkul:
                lines.append(f"DAFTAR MATA KULIAH SEMESTER {next_sem} (SEMESTER DEPAN):")
                for i, mk in enumerate(next_matkul, start=1):
                    lines.append(f"{i}. {mk['kode']} — {mk['nama']}")
                lines.append("")

    # 4. PERTEGAS INSTRUKSI UNTUK LLM
    lines.append(
        "INSTRUKSI UNTUK AI:\n"
        "Berdasarkan data KHS di atas, berikan respons kepada mahasiswa dengan format dan urutan berikut:\n"
        "1. Berikan ulasan singkat dan apresiasi untuk SEMUA matakuliah yang diambil semester ini berdasarkan nilainya.\n"
        "2. Fokuskan evaluasi pada matakuliah yang perlu perhatian khusus (AM < 3.5).\n"
        "3. Berikan maksimal 3 saran terpenting yang spesifik. Saran INI WAJIB menyambungkan evaluasi kelemahan di semester ini dengan persiapan menghadapi 'DAFTAR MATA KULIAH SEMESTER DEPAN' yang relevan."
        "4. Ingat untuk selalu berdiskusi dengan dosen wali untuk lebih lanjut"
    )

    return "\n".join(lines)