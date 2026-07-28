from datetime import date, datetime, time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.api.auth import get_user_context_by_id
from backend.core.database import get_connection

router = APIRouter(prefix="/booking", tags=["Booking"])


class StatusUpdate(BaseModel):
    user_id: int
    status: str
    catatan_dosen: str | None = None


class BookingCreate(BaseModel):
    user_id: int
    tanggal_usulan: str
    jam_mulai: str
    keterangan: str
    id_jadwal: int | None = None


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(
            400, "Format tanggal tidak valid. Gunakan YYYY-MM-DD."
        ) from exc


def _parse_time(value: str) -> time:
    try:
        return time.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(400, "Format jam tidak valid. Gunakan HH:MM.") from exc


def _display_status(status: str, tanggal_usulan, jam_mulai) -> str:
    if status == "menunggu" and tanggal_usulan and jam_mulai:
        proposed_at = datetime.combine(tanggal_usulan, jam_mulai)
        if proposed_at < datetime.now():
            return "terlambat"
    return status


def _get_active_perwalian(id_mahasiswa: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_perwalian, id_dosen_wali
                FROM perwalian
                WHERE id_mahasiswa = %s
                ORDER BY id_perwalian DESC
                LIMIT 1
                """,
                (id_mahasiswa,),
            )
            return cur.fetchone()


def _count_pending_booking(id_mahasiswa: int) -> int:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM booking_perwalian bp
                JOIN perwalian pw ON bp.id_perwalian = pw.id_perwalian
                LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                WHERE pw.id_mahasiswa = %s
                  AND bp.status = 'menunggu'
                  AND (
                    COALESCE(bp.tanggal_usulan, jp.tanggal)
                    + COALESCE(bp.jam_mulai, jp.jam_mulai)
                  ) >= NOW()
                """,
                (id_mahasiswa,),
            )
            row = cur.fetchone()
            return int(row[0]) if row else 0


def _validate_optional_jadwal(
    id_jadwal: int | None, id_dosen_wali: int, tanggal_usulan: date, jam_mulai: time
) -> None:
    if id_jadwal is None:
        return

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT tanggal, jam_mulai, jam_selesai, status
                FROM jadwal_perwalian
                WHERE id_jadwal = %s
                  AND id_dosen_wali = %s
                  AND tanggal >= CURRENT_DATE
                """,
                (id_jadwal, id_dosen_wali),
            )
            row = cur.fetchone()

    if not row:
        raise HTTPException(
            404,
            "Jadwal tidak ditemukan, sudah lewat, atau bukan milik dosen wali Anda.",
        )

    tanggal_jadwal, mulai_jadwal, selesai_jadwal, status = row
    if status != "tersedia":
        raise HTTPException(400, "Jadwal tersebut tidak tersedia untuk booking.")
    if tanggal_jadwal != tanggal_usulan:
        raise HTTPException(
            400, "Tanggal usulan harus sama dengan tanggal jadwal yang dipilih."
        )
    if not (mulai_jadwal <= jam_mulai <= selesai_jadwal):
        raise HTTPException(
            400, "Jam usulan harus berada dalam rentang jadwal dosen wali."
        )


@router.get("/")
def get_booking(user_id: int):
    """Ambil daftar booking (riwayat mhs / pending dosen)."""
    ctx = get_user_context_by_id(user_id)

    print(f"\n[DEBUG BOOKING] role={ctx.role} | id_dosen_wali={ctx.id_dosen_wali}")
    print(f"[DEBUG BOOKING] user_id={user_id}\n")

    with get_connection() as conn:
        with conn.cursor() as cur:
            if ctx.role == "mahasiswa" and ctx.id_mahasiswa:
                cur.execute(
                    """
                    SELECT
                        bp.id_booking,
                        COALESCE(bp.tanggal_usulan, jp.tanggal) AS tanggal,
                        COALESCE(bp.jam_mulai, jp.jam_mulai) AS jam_mulai,
                        bp.status,
                        bp.keterangan,
                        dw.nama,
                        bp.catatan_dosen,
                        bp.id_jadwal
                    FROM booking_perwalian bp
                    JOIN perwalian pw ON bp.id_perwalian = pw.id_perwalian
                    LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                    JOIN dosen_wali dw ON pw.id_dosen_wali = dw.id_dosen_wali
                    WHERE pw.id_mahasiswa = %s
                    ORDER BY bp.created_at DESC
                    LIMIT 20
                    """,
                    (ctx.id_mahasiswa,),
                )
                rows = cur.fetchall()
                return [
                    {
                        "id": r[0],
                        "tanggal": r[1].strftime("%Y-%m-%d"),
                        "jam_mulai": r[2].strftime("%H:%M") if r[2] else "",
                        "status": r[3],
                        "display_status": _display_status(r[3], r[1], r[2]),
                        "keterangan": r[4],
                        "nama_dosen": r[5],
                        "catatan_dosen": r[6],
                        "id_jadwal": r[7],
                    }
                    for r in rows
                ]

            elif ctx.role == "dosen_wali" and ctx.id_dosen_wali:
                # Menampilkan request yang masuk (semua status untuk riwayat, tapi 'menunggu' di atas)
                cur.execute(
                    """
                    SELECT
                        bp.id_booking,
                        COALESCE(bp.tanggal_usulan, jp.tanggal) AS tanggal,
                        COALESCE(bp.jam_mulai, jp.jam_mulai) AS jam_mulai,
                        bp.status,
                        bp.keterangan,
                        m.nama,
                        m.nim,
                        bp.catatan_dosen,
                        bp.id_jadwal
                    FROM booking_perwalian bp
                    JOIN perwalian pw ON bp.id_perwalian = pw.id_perwalian
                    LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                    JOIN mahasiswa m ON pw.id_mahasiswa = m.id_mahasiswa
                    WHERE pw.id_dosen_wali = %s
                    ORDER BY
                        CASE WHEN bp.status = 'menunggu' THEN 1 ELSE 2 END,
                        bp.created_at DESC
                    LIMIT 30
                    """,
                    (ctx.id_dosen_wali,),
                )
                rows = cur.fetchall()
                return [
                    {
                        "id": r[0],
                        "tanggal": r[1].strftime("%Y-%m-%d"),
                        "jam_mulai": r[2].strftime("%H:%M") if r[2] else "",
                        "status": r[3],
                        "display_status": _display_status(r[3], r[1], r[2]),
                        "keterangan": r[4],
                        "nama_mahasiswa": r[5],
                        "nim": r[6],
                        "catatan_dosen": r[7],
                        "id_jadwal": r[8],
                    }
                    for r in rows
                ]
            else:
                return []


@router.post("/")
def create_booking(payload: BookingCreate):
    """Ajukan booking perwalian berbasis tanggal dan jam usulan."""
    ctx = get_user_context_by_id(payload.user_id)
    if ctx.role != "mahasiswa":
        raise HTTPException(
            403, "Hanya mahasiswa yang dapat mengajukan booking perwalian."
        )
    if not ctx.id_mahasiswa:
        raise HTTPException(404, "Data mahasiswa tidak ditemukan.")

    tanggal_usulan = _parse_date(payload.tanggal_usulan)
    jam_mulai = _parse_time(payload.jam_mulai)
    if datetime.combine(tanggal_usulan, jam_mulai) < datetime.now():
        raise HTTPException(400, "Tanggal dan jam booking tidak boleh di masa lalu.")

    if _count_pending_booking(ctx.id_mahasiswa) > 0:
        raise HTTPException(
            400,
            "Anda sudah memiliki booking yang masih menunggu konfirmasi dosen wali.",
        )

    perwalian_row = _get_active_perwalian(ctx.id_mahasiswa)
    if not perwalian_row:
        raise HTTPException(404, "Data perwalian Anda belum terdaftar.")

    id_perwalian, id_dosen_wali = perwalian_row
    _validate_optional_jadwal(
        payload.id_jadwal, id_dosen_wali, tanggal_usulan, jam_mulai
    )

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                tipe_booking = (
                    "jadwal dosen" if payload.id_jadwal else "request_mahasiswa"
                )
                cur.execute(
                    """
                    INSERT INTO booking_perwalian
                        (status, keterangan, id_perwalian, id_jadwal,
                         tipe_booking, tanggal_usulan, jam_mulai, created_at)
                    VALUES
                        ('menunggu', %s, %s, %s,
                         %s, %s, %s, NOW())
                    RETURNING id_booking
                    """,
                    (
                        payload.keterangan.strip() or "-",
                        id_perwalian,
                        payload.id_jadwal,
                        tipe_booking,
                        tanggal_usulan,
                        jam_mulai,
                    ),
                )
                row = cur.fetchone()
                conn.commit()
    except Exception as e:
        raise HTTPException(500, f"Gagal membuat booking: {e}") from e

    return {
        "success": True,
        "id": row[0] if row else None,
        "status": "menunggu",
        "display_status": "menunggu",
    }


@router.put("/{id_booking}/status")
def update_booking_status(id_booking: int, payload: StatusUpdate):
    """Update status booking (khusus dosen wali)."""
    try:
        ctx = get_user_context_by_id(payload.user_id)
        if ctx.role != "dosen_wali":
            raise HTTPException(403, "Hanya dosen wali yang bisa mengubah status.")

        if payload.status not in ["disetujui", "ditolak"]:
            raise HTTPException(400, "Status tidak valid.")

        catatan_dosen = payload.catatan_dosen.strip() if payload.catatan_dosen else None
        if payload.status == "ditolak" and not catatan_dosen:
            raise HTTPException(400, "Catatan dosen wajib diisi saat booking ditolak.")

        with get_connection() as conn:
            with conn.cursor() as cur:
                # Verifikasi kepemilikan
                cur.execute(
                    """
                    SELECT
                        bp.id_booking,
                        bp.status,
                        COALESCE(bp.tanggal_usulan, jp.tanggal) AS tanggal,
                        COALESCE(bp.jam_mulai, jp.jam_mulai) AS jam_mulai
                    FROM booking_perwalian bp
                    JOIN perwalian pw ON bp.id_perwalian = pw.id_perwalian
                    LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                    WHERE bp.id_booking = %s AND pw.id_dosen_wali = %s
                    """,
                    (id_booking, ctx.id_dosen_wali),
                )
                booking_row = cur.fetchone()
                if not booking_row:
                    raise HTTPException(404, "Booking tidak ditemukan.")
                _id, status_saat_ini, tanggal_usulan, jam_mulai = booking_row
                if status_saat_ini != "menunggu":
                    raise HTTPException(
                        400, f"Booking ini sudah berstatus '{status_saat_ini}'."
                    )
                if (
                    _display_status(status_saat_ini, tanggal_usulan, jam_mulai)
                    == "terlambat"
                ):
                    raise HTTPException(
                        400, "Booking ini sudah terlambat dan tidak dapat diproses."
                    )

                cur.execute(
                    """
                    UPDATE booking_perwalian
                    SET status = %s::booking_status, catatan_dosen = %s
                    WHERE id_booking = %s
                    """,
                    (payload.status, catatan_dosen, id_booking),
                )
                conn.commit()

        return {"success": True, "status": payload.status, "catatan_dosen": catatan_dosen}
    except HTTPException:
        raise
    except Exception as e:
        # Prevent HTML 500 error from Starlette by manually throwing an HTTPException
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)} ({type(e).__name__})")
