from __future__ import annotations

from langchain.tools import tool, ToolRuntime

from backend.agent.context import UserContext
from backend.core.database import get_connection
from backend.core.logger import log_step


def _fmt_value(value) -> str:
    return str(value) if value is not None else "-"


@tool
def lihat_dosen_wali_saya(
    runtime: ToolRuntime[UserContext],
) -> str:
    """Lihat dosen wali mahasiswa yang sedang login.

    Gunakan tool ini ketika mahasiswa bertanya siapa dosen wali mereka,
    kontak identitas dosen wali, atau data perwalian mereka sendiri.
    Tool ini hanya menampilkan dosen wali milik mahasiswa yang sedang login.
    """
    ctx = runtime.context

    if ctx.role != "mahasiswa":
        return "Tool ini hanya dapat digunakan oleh mahasiswa."

    if not ctx.id_mahasiswa:
        return "Data mahasiswa tidak ditemukan."

    log_step(f"Lookup: mahasiswa {ctx.nim} melihat dosen wali.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    dw.nama,
                    dw.nip,
                    ps.nama_program_studi,
                    p.tahun_akademik
                FROM perwalian p
                JOIN dosen_wali dw ON p.id_dosen_wali = dw.id_dosen_wali
                LEFT JOIN program_studi ps ON dw.id_program_studi = ps.id_program_studi
                WHERE p.id_mahasiswa = %s
                ORDER BY p.id_perwalian DESC
                LIMIT 1
                """,
                (ctx.id_mahasiswa,),
            )
            row = cur.fetchone()

    if not row:
        return "Data dosen wali Anda belum tersedia."

    nama, nip, prodi, tahun_akademik = row
    return (
        "DATA DOSEN WALI ANDA\n"
        f"- Nama: {_fmt_value(nama)}\n"
        f"- NIP: {_fmt_value(nip)}\n"
        f"- Program studi: {_fmt_value(prodi)}\n"
    )


@tool
def lihat_mata_kuliah_program_studi(
    runtime: ToolRuntime[UserContext],
    semester: int | None = None,
) -> str:
    """Lihat daftar mata kuliah pada program studi pengguna.

    GUARDRAIL:
    1. Tool ini HANYA bisa menampilkan mata kuliah untuk program studi milik pengguna saat ini. 
       Jika pengguna menanyakan kurikulum dari program studi LAIN, jangan panggil tool ini. Langsung tolak dan katakan Anda hanya bisa mengakses prodi pengguna.
    2. Jika pengguna menanyakan "semester depan", Anda WAJIB menghitung (semester pengguna saat ini + 1) dan memasukannya ke argumen `semester`.
    3. Tool ini tidak memiliki data tingkat kesulitan mata kuliah.

    Args:
        semester: (Opsional) Nomor semester (1-8) yang spesifik ingin dilihat. Kosongkan jika ingin melihat seluruh kurikulum prodi.
    """
    ctx = runtime.context

    if not ctx.id_program_studi:
        return "Data program studi pengguna tidak ditemukan."

    target_semester = semester
    if target_semester is None and ctx.role == "mahasiswa":
        target_semester = ctx.semester

    if target_semester is not None and not (1 <= int(target_semester) <= 8):
        return "Semester harus berada pada rentang 1 sampai 8."

    log_step(
        "Lookup: mengambil mata kuliah "
        f"prodi={ctx.id_program_studi} semester={target_semester or 'semua'}"
    )

    with get_connection() as conn:
        with conn.cursor() as cur:
            if target_semester is None:
                cur.execute(
                    """
                    SELECT mk.kode_mk, mk.nama_mk, mk.semester, ps.nama_program_studi
                    FROM matakuliah mk
                    JOIN program_studi ps ON mk.id_program_studi = ps.id_program_studi
                    WHERE mk.id_program_studi = %s
                    ORDER BY mk.semester, mk.kode_mk, mk.nama_mk
                    """,
                    (ctx.id_program_studi,),
                )
            else:
                cur.execute(
                    """
                    SELECT mk.kode_mk, mk.nama_mk, mk.semester, ps.nama_program_studi
                    FROM matakuliah mk
                    JOIN program_studi ps ON mk.id_program_studi = ps.id_program_studi
                    WHERE mk.id_program_studi = %s
                      AND mk.semester = %s
                    ORDER BY mk.kode_mk, mk.nama_mk
                    """,
                    (ctx.id_program_studi, target_semester),
                )
            rows = cur.fetchall()

    if not rows:
        if target_semester is None:
            return "Belum ada data mata kuliah untuk program studi Anda."
        return f"Belum ada data mata kuliah semester {target_semester} untuk program studi Anda."

    prodi = rows[0][3]
    if target_semester is None:
        lines = [f"DAFTAR MATA KULIAH {prodi}"]
    else:
        lines = [f"DAFTAR MATA KULIAH {prodi} SEMESTER {target_semester}"]

    current_semester = None
    for kode_mk, nama_mk, row_semester, _prodi in rows:
        if target_semester is None and row_semester != current_semester:
            current_semester = row_semester
            lines.append(f"Semester {_fmt_value(current_semester)}:")
        prefix = "- " if target_semester is not None else "  - "
        lines.append(f"{prefix}{_fmt_value(kode_mk)} — {_fmt_value(nama_mk)}")

    log_step(f"Lookup: ditemukan {len(rows)} mata kuliah.")
    return "\n".join(lines)


@tool
def get_daftar_mahasiswa(
    runtime: ToolRuntime[UserContext],
    angkatan: str | None = None,
) -> str:
    """
    Gunakan tool ini ketika dosen wali ingin melihat daftar mahasiswa bimbingannya.
    
    Args:
        angkatan: (Opsional) Tahun angkatan/akademik mahasiswa (contoh: "2023", "2022").
                  Kosongkan jika dosen wali ingin melihat SEMUA mahasiswa, atau 
                  jika dosen bertanya tentang siapa yang "paling tua/senior".
    """
    ctx = runtime.context

    if ctx.role != "dosen_wali":
        return "Tool ini hanya dapat digunakan oleh dosen wali."

    if not ctx.id_dosen_wali:
        return "Data dosen wali tidak ditemukan."

    log_step(f"Monitoring: mengambil daftar mahasiswa dosen {ctx.nip}, angkatan={angkatan}")

    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Base query
            query = """
                SELECT
                    m.nim,
                    m.nama,
                    m.semester,
                    ps.nama_program_studi,
                    p.tahun_akademik
                FROM perwalian p
                JOIN mahasiswa m ON p.id_mahasiswa = m.id_mahasiswa
                JOIN program_studi ps ON m.id_program_studi = ps.id_program_studi
                WHERE p.id_dosen_wali = %s
            """
            params = [ctx.id_dosen_wali]

            # 2. Tambahkan filter SQL jika agen mengirimkan argumen angkatan
            if angkatan:
                query += " AND p.tahun_akademik ILIKE %s"
                params.append(f"%{angkatan}%")

            query += " ORDER BY m.nama"

            cur.execute(query, tuple(params))
            rows = cur.fetchall()

    if not rows:
        if angkatan:
            return f"Belum ada mahasiswa bimbingan yang terdaftar untuk angkatan {angkatan}."
        return "Belum ada mahasiswa bimbingan yang terdaftar."

    # 3. Format output untuk LLM
    lines = [f"DAFTAR MAHASISWA BIMBINGAN ({len(rows)} mahasiswa)"]
    if angkatan:
        lines[0] += f" - Filter Angkatan: {angkatan}"
        
    for i, (nim, nama, semester, prodi, tahun_ak) in enumerate(rows, start=1):
        # Sekarang tahun_akademik ikut dicetak agar bisa dibaca LLM
        lines.append(
            f"{i}. {nama} (NIM: {nim}) — "
            f"Semester {semester or '-'} | "
            f"Angkatan/Tahun: {tahun_ak or '-'} | "
            f"{prodi}"
        )

    # 4. Tambahkan "Chain of Thought" tersembunyi agar LLM lebih pintar
    lines.append(
        "\nINSTRUKSI UNTUK AI: Jika user bertanya siapa yang 'paling tua' atau 'paling senior', "
        "evaluasilah berdasarkan 'Angkatan/Tahun' (Tahun yang lebih kecil/lampau berarti lebih tua)."
    )

    log_step(f"Monitoring: ditemukan {len(rows)} mahasiswa.")
    return "\n".join(lines)