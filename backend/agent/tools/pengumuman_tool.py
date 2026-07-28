from __future__ import annotations

from datetime import date, datetime

from langchain.tools import ToolRuntime, tool

from backend.agent.context import UserContext
from backend.core.database import get_connection
from backend.core.logger import log_step


@tool
def buat_pengumuman(
    judul: str,
    isi: str,
    runtime: ToolRuntime[UserContext],
    tanggal_pengumuman: str | None = None,
) -> str:
    """Buat atau perbarui pengumuman untuk mahasiswa bimbingan.

    GUARDRAIL: Judul dan isi pengumuman WAJIB berasal dari permintaan pengguna.
    Jangan pernah mengarang argumen atau mengisinya dengan "-" atau "dummy".

    Args yang harus ada:
        judul: Judul pengumuman (singkat dan jelas).
        isi: Isi pengumuman lengkap.
        tanggal_pengumuman: Tanggal pengumuman (YYYY-MM-DD). Kosong tidak apa apa.
    """
    ctx = runtime.context

    if ctx.role != "dosen_wali":
        return "Hanya dosen wali yang dapat membuat pengumuman."

    if not ctx.id_dosen_wali:
        return "Data dosen wali tidak ditemukan."

    # ── Guardrail: Validasi input kosong atau sekadar simbol ──
    if (
        not judul
        or len(judul.strip()) < 3
        or judul.strip() in ["-", ".", "None", "null"]
    ):
        return (
            "GAGAL: Judul pengumuman tidak valid atau kosong. "
            "Tolong tanyakan kepada dosen wali apa judul pengumuman yang ingin dibuat."
        )

    if not isi or len(isi.strip()) < 3 or isi.strip() in ["-", ".", "None", "null"]:
        return (
            "GAGAL: Isi pengumuman tidak valid atau kosong. "
            "Tolong tanyakan kepada dosen wali apa isi pengumuman yang ingin disampaikan."
        )

    now = datetime.now()
    published_at = now
    if tanggal_pengumuman:
        # ── Guardrail: Validasi format tanggal ──
        if tanggal_pengumuman.strip() in ["-", ".", "None", "null"]:
            return "GAGAL: Format tanggal tidak valid. Tanyakan kembali tanggal yang benar atau kosongkan argumen ini."

        try:
            parsed_date = date.fromisoformat(tanggal_pengumuman)
            published_at = datetime.combine(
                parsed_date, now.time().replace(microsecond=0)
            )
        except ValueError:
            return f"Format tanggal pengumuman tidak valid: '{tanggal_pengumuman}'. Gunakan format YYYY-MM-DD."

    log_step(f"Pengumuman: dosen {ctx.nip} menyimpan pengumuman '{judul}'")

    # Ambil semua perwalian milik dosen ini
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_perwalian
                FROM perwalian
                WHERE id_dosen_wali = %s
                """,
                (ctx.id_dosen_wali,),
            )
            perwalian_rows = cur.fetchall()

    if not perwalian_rows:
        return "Belum ada data perwalian. Tidak dapat membuat pengumuman."

    inserted = 0
    updated = 0
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                for (id_perwalian,) in perwalian_rows:
                    cur.execute(
                        """
                        SELECT id_pengumuman
                        FROM pengumuman
                        WHERE id_perwalian = %s
                        ORDER BY COALESCE(published_at, created_at) DESC, id_pengumuman DESC
                        LIMIT 1
                        """,
                        (id_perwalian,),
                    )
                    existing_row = cur.fetchone()

                    if existing_row:
                        cur.execute(
                            """
                            UPDATE pengumuman
                            SET judul = %s,
                                isi_pengumuman = %s,
                                updated_at = %s,
                                published_at = %s
                            WHERE id_pengumuman = %s
                            """,
                            (judul, isi, now, published_at, existing_row[0]),
                        )
                        updated += 1
                        continue

                    cur.execute(
                        """
                        INSERT INTO pengumuman
                            (judul, isi_pengumuman, id_perwalian,
                             created_at, updated_at, published_at)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (judul, isi, id_perwalian, now, now, published_at),
                    )
                    inserted += 1
                conn.commit()
    except Exception as e:
        log_step(f"Pengumuman: error — {e}")
        return f"Gagal membuat pengumuman: {e}"

    log_step(
        f"Pengumuman: berhasil disimpan untuk {updated} diperbarui dan {inserted} baru."
    )

    # Return format yang konsisten seperti booking_perwalian (raw list)
    return (
        f"- Status: Berhasil disimpan\n"
        f"- Judul: {judul}\n"
        f"- Isi: {isi}\n"
        f"- Diperbarui: {updated} mahasiswa bimbingan\n"
        f"- Ditambahkan baru: {inserted} mahasiswa bimbingan\n"
        f"- Tanggal tampil: {published_at.strftime('%d-%m-%Y %H:%M')}\n"
    )


@tool
def lihat_pengumuman(
    runtime: ToolRuntime[UserContext],
) -> str:
    """Lihat pengumuman dari dosen wali.

    Untuk mahasiswa: menampilkan pengumuman dari dosen wali mereka.
    Untuk dosen wali: menampilkan pengumuman yang telah mereka buat.
    """
    ctx = runtime.context
    log_step("Pengumuman: mengambil daftar pengumuman...")

    if ctx.role == "mahasiswa" and ctx.id_mahasiswa:
        # Mahasiswa: lihat pengumuman melalui perwalian
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT DISTINCT ON (p.judul, p.isi_pengumuman)
                        p.judul,
                        p.isi_pengumuman,
                        COALESCE(p.published_at, p.created_at) AS published_at,
                        dw.nama AS nama_dosen
                    FROM pengumuman p
                    JOIN perwalian pw ON p.id_perwalian = pw.id_perwalian
                    JOIN dosen_wali dw ON pw.id_dosen_wali = dw.id_dosen_wali
                    WHERE pw.id_mahasiswa = %s
                      AND COALESCE(p.published_at, p.created_at) <= NOW()
                    ORDER BY p.judul, p.isi_pengumuman, COALESCE(p.published_at, p.created_at) DESC
                    LIMIT 10
                    """,
                    (ctx.id_mahasiswa,),
                )
                rows = cur.fetchall()

    elif ctx.role == "dosen_wali" and ctx.id_dosen_wali:
        # Dosen: lihat pengumuman yang sudah dibuat
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT DISTINCT ON (p.judul, p.isi_pengumuman)
                        p.judul,
                        p.isi_pengumuman,
                        COALESCE(p.published_at, p.created_at) AS published_at,
                        '' AS nama_dosen
                    FROM pengumuman p
                    JOIN perwalian pw ON p.id_perwalian = pw.id_perwalian
                    WHERE pw.id_dosen_wali = %s
                    ORDER BY p.judul, p.isi_pengumuman, COALESCE(p.published_at, p.created_at) DESC
                    LIMIT 10
                    """,
                    (ctx.id_dosen_wali,),
                )
                rows = cur.fetchall()
    else:
        return "Tidak dapat menentukan data pengguna untuk melihat pengumuman."

    if not rows:
        return "Belum ada pengumuman saat ini."

    lines = [f"=== PENGUMUMAN ({len(rows)} terbaru) ==="]
    for judul, isi, published_at, nama_dosen in rows:
        tanggal_str = (
            published_at.strftime("%d-%m-%Y %H:%M")
            if isinstance(published_at, datetime)
            else str(published_at)
        )
        header = f"📢 {judul}"
        if nama_dosen:
            header += f" — Dari: {nama_dosen}"
        lines.append(header)
        lines.append(f"   Tanggal tampil: {tanggal_str}")
        lines.append(f"   {isi}")
        lines.append("")

    log_step(f"Pengumuman: ditemukan {len(rows)} pengumuman.")
    return "\n".join(lines)
