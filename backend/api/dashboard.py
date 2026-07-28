from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.core.database import get_connection
from backend.api.auth import get_user_context_by_id

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


class PengumumanUpdateRequest(BaseModel):
    judul: str = Field(..., min_length=3)
    isi_pengumuman: str = Field(..., min_length=3)
    published_at: str | None = None

@router.get("/pengumuman")
def get_pengumuman(user_id: int):
    """Ambil pengumuman terbaru untuk dashboard."""
    ctx = get_user_context_by_id(user_id)
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            if ctx.role == "mahasiswa" and ctx.id_mahasiswa:
                cur.execute(
                    """
                    SELECT
                        p.id_pengumuman,
                        p.judul,
                        p.isi_pengumuman,
                        COALESCE(p.published_at, p.created_at) AS published_at
                    FROM pengumuman p
                    JOIN perwalian pw ON p.id_perwalian = pw.id_perwalian
                    WHERE pw.id_mahasiswa = %s
                      AND COALESCE(p.published_at, p.created_at) <= NOW()
                    ORDER BY published_at DESC
                    LIMIT 5
                    """,
                    (ctx.id_mahasiswa,)
                )
            elif ctx.role == "dosen_wali" and ctx.id_dosen_wali:
                # Ambil pengumuman dari semua perwalian dosen ini
                cur.execute(
                    """
                    SELECT DISTINCT
                        p.id_pengumuman,
                        p.judul,
                        p.isi_pengumuman,
                        COALESCE(p.published_at, p.created_at) AS published_at
                    FROM pengumuman p
                    JOIN perwalian pw ON p.id_perwalian = pw.id_perwalian
                    WHERE pw.id_dosen_wali = %s
                    ORDER BY COALESCE(p.published_at, p.created_at) DESC
                    LIMIT 5
                    """,
                    (ctx.id_dosen_wali,)
                )
            else:
                return []
                
            rows = cur.fetchall()
            
    return [
        {
            "id": r[0],
            "judul": r[1],
            "isi": r[2],
            "tanggal": r[3].strftime("%Y-%m-%d %H:%M"),
            "published_at": r[3].isoformat(timespec="minutes"),
        }
        for r in rows
    ]


@router.patch("/pengumuman/{id_pengumuman}")
def update_pengumuman(id_pengumuman: int, payload: PengumumanUpdateRequest, user_id: int):
    """Perbarui pengumuman milik dosen wali dan semua duplikatnya di perwalian yang sama."""
    ctx = get_user_context_by_id(user_id)

    if ctx.role != "dosen_wali" or not ctx.id_dosen_wali:
        raise HTTPException(status_code=403, detail="Hanya dosen wali yang dapat mengubah pengumuman")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    p.judul,
                    p.isi_pengumuman,
                    p.created_at,
                    COALESCE(p.published_at, p.created_at) AS published_at
                FROM pengumuman p
                JOIN perwalian pw ON p.id_perwalian = pw.id_perwalian
                WHERE p.id_pengumuman = %s
                  AND pw.id_dosen_wali = %s
                """,
                (id_pengumuman, ctx.id_dosen_wali),
            )
            target = cur.fetchone()

            if not target:
                raise HTTPException(status_code=404, detail="Pengumuman tidak ditemukan")

            old_judul, old_isi, old_created_at, old_published_at = target

            published_at = old_published_at
            if payload.published_at:
                try:
                    published_at = datetime.fromisoformat(payload.published_at)
                except ValueError:
                    raise HTTPException(
                        status_code=400,
                        detail="Format published_at tidak valid. Gunakan format datetime lokal.",
                    )

            cur.execute(
                """
                UPDATE pengumuman p
                SET
                    judul = %s,
                    isi_pengumuman = %s,
                    published_at = %s,
                    updated_at = NOW()
                FROM perwalian pw
                WHERE p.id_perwalian = pw.id_perwalian
                  AND pw.id_dosen_wali = %s
                  AND p.judul = %s
                  AND p.isi_pengumuman = %s
                  AND p.created_at = %s
                  AND COALESCE(p.published_at, p.created_at) = %s
                RETURNING p.id_pengumuman
                """,
                (
                    payload.judul.strip(),
                    payload.isi_pengumuman.strip(),
                    published_at,
                    ctx.id_dosen_wali,
                    old_judul,
                    old_isi,
                    old_created_at,
                    old_published_at,
                ),
            )
            updated_rows = cur.fetchall()
            conn.commit()

    return {
        "status": "success",
        "updated_count": len(updated_rows),
        "id_pengumuman": id_pengumuman,
    }

@router.get("/jadwal")
def get_jadwal(user_id: int):
    """Ambil jadwal perwalian untuk kalender mini."""
    ctx = get_user_context_by_id(user_id)
    
    with get_connection() as conn:
        with conn.cursor() as cur:
            if ctx.role == "dosen_wali":
                id_dosen_wali = ctx.id_dosen_wali
            elif ctx.role == "mahasiswa" and ctx.id_mahasiswa:
                cur.execute(
                    "SELECT id_dosen_wali FROM perwalian WHERE id_mahasiswa = %s ORDER BY id_perwalian DESC LIMIT 1",
                    (ctx.id_mahasiswa,)
                )
                row = cur.fetchone()
                id_dosen_wali = row[0] if row else None
            else:
                return []

            if not id_dosen_wali:
                return []

            cur.execute(
                """
                SELECT 
                    jp.id_jadwal, 
                    jp.tanggal, 
                    jp.jam_mulai, 
                    jp.jam_selesai, 
                    jp.status,
                    COALESCE(
                        json_agg(
                            json_build_object(
                                'nama', m.nama, 
                                'nim', m.nim,
                                'status', bp.status
                            )
                        ) FILTER (WHERE bp.id_booking IS NOT NULL AND bp.status IN ('menunggu', 'disetujui')), 
                        '[]'
                    ) as pendaftar
                FROM jadwal_perwalian jp
                LEFT JOIN booking_perwalian bp ON jp.id_jadwal = bp.id_jadwal
                LEFT JOIN perwalian pw ON bp.id_perwalian = pw.id_perwalian
                LEFT JOIN mahasiswa m ON pw.id_mahasiswa = m.id_mahasiswa
                WHERE jp.id_dosen_wali = %s AND jp.tanggal >= CURRENT_DATE
                GROUP BY jp.id_jadwal
                ORDER BY jp.tanggal, jp.jam_mulai
                LIMIT 10
                """,
                (id_dosen_wali,)
            )
            rows = cur.fetchall()
            
    return [
        {
            "id": r[0],
            "tanggal": r[1].strftime("%Y-%m-%d"),
            "jam_mulai": r[2].strftime("%H:%M") if r[2] else "",
            "jam_selesai": r[3].strftime("%H:%M") if r[3] else "",
            "status": r[4],
            "pendaftar": r[5]
        }
        for r in rows
    ]
