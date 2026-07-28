from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from langchain.tools import ToolRuntime, tool

from backend.agent.context import UserContext
from backend.core.database import get_connection
from backend.core.logger import log_step


_JAKARTA_TZ = ZoneInfo("Asia/Jakarta")


def _today() -> date:
    return datetime.now(_JAKARTA_TZ).date()


def _now() -> datetime:
    return datetime.now(_JAKARTA_TZ).replace(tzinfo=None)


def _is_weekend(value: date) -> bool:
    return value.weekday() >= 5


def _normalize_text(value: str) -> str:
    return " ".join(value.strip().lower().replace("/", " ").split())

def _get_dosen_wali_for_mahasiswa(id_mahasiswa: int) -> int | None:
    """Ambil id_dosen_wali dari tabel perwalian untuk mahasiswa tertentu."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_dosen_wali
                FROM perwalian
                WHERE id_mahasiswa = %s
                ORDER BY id_perwalian DESC
                LIMIT 1
                """,
                (id_mahasiswa,),
            )
            row = cur.fetchone()
    return row[0] if row else None


def _count_pending_booking(id_mahasiswa: int) -> int:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM booking_perwalian bp
                JOIN perwalian p ON bp.id_perwalian = p.id_perwalian
                LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                WHERE p.id_mahasiswa = %s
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


def _fmt_date(v) -> str:
    return v.strftime("%d-%m-%Y") if isinstance(v, date) else str(v or "-")


def _fmt_time(v) -> str:
    return v.strftime("%H:%M") if isinstance(v, time) else str(v or "-")


def _parse_time(value: str, label: str) -> time:
    normalized = _normalize_text(value)

    try:
        return time.fromisoformat(normalized)
    except ValueError:
        match = re.match(
            r"^(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?(?:\s*(?P<period>pagi|siang|sore|malam))?$",
            normalized,
        )
        if not match:
            raise ValueError(
                f"Format {label} tidak valid: '{value}'. Gunakan format HH:MM atau seperti '10 pagi'."
            )

        hour = int(match.group("hour"))
        minute = int(match.group("minute") or 0)
        period = match.group("period")

        if not (0 <= minute <= 59):
            raise ValueError(
                f"Format {label} tidak valid: '{value}'. Gunakan format HH:MM."
            )

        if period is None:
            if not (0 <= hour <= 23):
                raise ValueError(
                    f"Format {label} tidak valid: '{value}'. Gunakan format HH:MM."
                )
            return time(hour=hour, minute=minute)

        if not (1 <= hour <= 12):
            raise ValueError(
                f"Format {label} tidak valid: '{value}'. Gunakan format HH:MM atau seperti '10 pagi'."
            )

        if period == "pagi":
            resolved_hour = 0 if hour == 12 else hour
        elif period == "siang":
            resolved_hour = 12 if hour == 12 else hour + 12
        elif period == "sore":
            resolved_hour = 12 if hour == 12 else hour + 12
        else:
            resolved_hour = 0 if hour == 12 else hour + 12

        if resolved_hour > 23:
            raise ValueError(
                f"Format {label} tidak valid: '{value}'. Gunakan format HH:MM."
            )

        return time(hour=resolved_hour, minute=minute)


def _parse_date(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"Format {label} tidak valid: '{value}'. Gunakan format YYYY-MM-DD."
        ) from exc


def _parse_date_natural(value: str, label: str, today: date | None = None) -> date:
    normalized = _normalize_text(value)
    reference_day = today or _today()

    if not normalized:
        raise ValueError(
            f"Format {label} tidak valid: '{value}'. Gunakan format YYYY-MM-DD."
        )

    for separator in (" sampai ", " hingga ", " s/d ", " - "):
        if separator in normalized:
            normalized = normalized.split(separator, 1)[0].strip()
            break

    try:
        return date.fromisoformat(normalized)
    except ValueError:
        pass

    if normalized in {"hari ini", "sekarang"}:
        return reference_day
    if normalized == "besok":
        return reference_day + timedelta(days=1)
    if normalized == "lusa":
        return reference_day + timedelta(days=2)
    if normalized in {"minggu depan", "pekan depan"}:
        return reference_day + timedelta(days=7)

    match = re.match(
        r"^(?P<count>\d+)\s+hari(?:\s+(?:dari\s+)?(?:sekarang|hari\s+ini)|\s+lagi)?$",
        normalized,
    )
    if match:
        return reference_day + timedelta(days=int(match.group("count")))

    raise ValueError(
        f"Format {label} tidak valid: '{value}'. Gunakan format YYYY-MM-DD atau frasa seperti 'minggu depan' / '5 hari dari sekarang'."
    )


def _build_slot_dates(start: date, jumlah_hari: int) -> list[date]:
    return [start + timedelta(days=i) for i in range(jumlah_hari)]


def _format_weekend_dates(slot_dates: list[date]) -> str:
    return ", ".join(_fmt_date(slot_date) for slot_date in slot_dates if _is_weekend(slot_date))


def _get_active_perwalian_for_mahasiswa(id_mahasiswa: int) -> tuple[int, int] | None:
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
            row = cur.fetchone()
    return row if row else None


def _validate_jadwal_window(
    id_jadwal: int | None,
    id_dosen_wali: int,
    tanggal_usulan: date,
    jam_usulan: time,
) -> str | None:
    if id_jadwal is None:
        return None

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
        return "Jadwal yang dipilih tidak ditemukan, sudah lewat, atau bukan milik dosen wali Anda."

    tanggal_jadwal, jam_mulai, jam_selesai, status = row
    if status != "tersedia":
        return "Jadwal yang dipilih tidak tersedia untuk booking."
    if tanggal_jadwal != tanggal_usulan:
        return "Tanggal usulan harus sama dengan tanggal jadwal yang dipilih."
    if not (jam_mulai <= jam_usulan <= jam_selesai):
        return "Jam usulan harus berada dalam rentang jadwal dosen wali."

    return None

# ── Tool 1: Lihat jadwal ────────────────────────────────────────────

@tool
def lihat_jadwal_perwalian(
    runtime: ToolRuntime[UserContext],
    filter_waktu: str = "mendatang",
) -> str:
    """Lihat jadwal perwalian (slot waktu) yang dibuat oleh dosen wali.
    
    GUARDRAIL:
    1. Tool ini HANYA menampilkan daftar ketersediaan waktu/slot jadwal. 

    Args:
        filter_waktu: Gunakan "mendatang" (default) untuk jadwal hari ini ke depan.
                      Gunakan "lalu" jika pengguna menanyakan jadwal yang terlewat/masa lalu.
                      Gunakan "semua" jika pengguna menanyakan riwayat keseluruhan bulan ini/tahun ini.
    """
    ctx = runtime.context
    log_step(f"Jadwal: mengambil jadwal perwalian (filter={filter_waktu})...")

    if ctx.role == "dosen_wali":
        id_dosen_wali = ctx.id_dosen_wali
    elif ctx.role == "mahasiswa" and ctx.id_mahasiswa:
        id_dosen_wali = _get_dosen_wali_for_mahasiswa(ctx.id_mahasiswa)
    else:
        return "Tidak dapat menentukan dosen wali."

    if not id_dosen_wali:
        return "Data perwalian belum tersedia. Pastikan data perwalian sudah terdaftar."

    # Tentukan klausa waktu berdasarkan parameter AI
    if filter_waktu == "lalu":
        time_clause = "AND jp.tanggal < CURRENT_DATE"
    elif filter_waktu == "semua":
        time_clause = "" # Tarik semua riwayat
    else:
        time_clause = "AND jp.tanggal >= CURRENT_DATE"

    with get_connection() as conn:
        with conn.cursor() as cur:
            query = f"""
                SELECT
                    jp.id_jadwal,
                    jp.tanggal,
                    jp.jam_mulai,
                    jp.jam_selesai,
                    jp.jenis_perwalian,
                    jp.status,
                    jp.keterangan,
                    dw.nama AS nama_dosen
                FROM jadwal_perwalian jp
                JOIN dosen_wali dw ON jp.id_dosen_wali = dw.id_dosen_wali
                WHERE jp.id_dosen_wali = %s
                  {time_clause}
                ORDER BY jp.tanggal, jp.jam_mulai
            """
            cur.execute(query, (id_dosen_wali,))
            rows = cur.fetchall()

    if not rows:
        return f"Tidak ada jadwal perwalian dengan filter '{filter_waktu}' yang tersedia."

    lines = [f"Jadwal Perwalian ({filter_waktu}):"]
    for row in rows:
        (
            id_jadwal,
            tanggal,
            jam_mulai,
            jam_selesai,
            jenis,
            status,
            keterangan,
            nama_dosen,
        ) = row
        lines.append(
            f"- ID Jadwal: {id_jadwal} | {_fmt_date(tanggal)} "
            f"({_fmt_time(jam_mulai)}–{_fmt_time(jam_selesai)}) | "
            f"Jenis: {jenis or '-'} | Status: {status} | Dosen: {nama_dosen}"
        )
        if keterangan:
            lines.append(f"  Keterangan: {keterangan}")

    log_step(f"Jadwal: ditemukan {len(rows)} jadwal.")
    return "\n".join(lines)

# ── Tool 2: Booking oleh mahasiswa ─────────────────────────────────


@tool
def booking_perwalian(
    tanggal_usulan: str,
    jam_mulai: str,
    keterangan: str,
    runtime: ToolRuntime[UserContext],
    id_jadwal: int | None = None,
) -> str:
    """Ajukan booking perwalian berbasis tanggal dan jam usulan.
    Gunakan tool ini ketika mahasiswa ingin mengajukan booking perwalian.
    
    GUARDRAIL: Mahasiswa hanya boleh memiliki 1 booking berstatus 'menunggu' sekaligus.
    Jika sudah ada, arahkan mahasiswa untuk menunggu konfirmasi atau membatalkan yang lama.
    Tanyakan jika ada argumen yang kurang, jangan pernah mengarang

    Args yang harus ada:
        tanggal_usulan: format YYYY-MM-DD.
        jam_mulai: HH:MM.
        keterangan: Alasan atau catatan untuk booking.
    """
    ctx = runtime.context

    if ctx.role != "mahasiswa":
        return "Hanya mahasiswa yang dapat melakukan booking perwalian."

    if not ctx.id_mahasiswa:
        return "Data mahasiswa tidak ditemukan."

    try:
        tanggal = _parse_date(tanggal_usulan, "tanggal usulan")
        jam = _parse_time(jam_mulai, "jam mulai")
    except ValueError as e:
        return str(e)

    if datetime.combine(tanggal, jam) < _now():
        return "Tanggal dan jam booking tidak boleh di masa lalu."

    log_step(
        f"Booking: mahasiswa {ctx.nim} mengajukan booking "
        f"{tanggal_usulan} {jam_mulai} id_jadwal={id_jadwal or '-'}"
    )

    # ── Guardrail: cek booking pending ────────────────────────────
    pending = _count_pending_booking(ctx.id_mahasiswa)
    if pending > 0:
        return (
            "Kamu sudah memiliki 1 booking perwalian yang masih menunggu konfirmasi dosen wali. "
            "Tidak dapat mengajukan booking baru sebelum booking sebelumnya diproses. "
            "Silakan tunggu konfirmasi atau tanyakan kepada dosen wali."
        )

    perwalian_row = _get_active_perwalian_for_mahasiswa(ctx.id_mahasiswa)

    if not perwalian_row:
        return "Data perwalian Anda belum terdaftar. Hubungi bagian akademik."

    id_perwalian, id_dosen_wali = perwalian_row
    validation_error = _validate_jadwal_window(id_jadwal, id_dosen_wali, tanggal, jam)
    if validation_error:
        return validation_error

    # Insert booking
    # Insert booking
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                tipe_booking = "jadwal dosen" if id_jadwal else "request_mahasiswa"
                cur.execute(
                    """
                    INSERT INTO booking_perwalian
                        (status, keterangan, id_perwalian, id_jadwal,
                            tipe_booking, tanggal_usulan, jam_mulai, created_at, catatan_dosen)
                    VALUES
                        ('menunggu', %s, %s, %s,
                            %s, %s, %s, NOW(), '') 
                    RETURNING id_booking
                    """,
                    (keterangan, id_perwalian, id_jadwal, tipe_booking, tanggal, jam),
                )
                result = cur.fetchone()
                conn.commit()
    except Exception as e:
        log_step(f"Booking: error — {e}")
        return f"Gagal melakukan booking: {e}"

    booking_id = result[0] if result else "?"
    log_step(f"Booking: berhasil, id_booking={booking_id}")
    return (
        f"- ID Booking: {booking_id}\n"
        f"- Tanggal: {_fmt_date(tanggal)}\n"
        f"- Jam: {_fmt_time(jam)}\n"
        f"- ID Jadwal: {id_jadwal or '-'}\n"
        f"- Status: menunggu (menunggu konfirmasi dosen wali)\n"
        f"- Keterangan: {keterangan}"
    )


# ── Tool 3: Dosen buat jadwal (buka slot N hari) ───────────────────


@tool
def buat_jadwal_perwalian(
    tanggal_mulai: str,
    jumlah_hari: int,
    jam_mulai: str,
    jam_selesai: str,
    keterangan: str,
    runtime: ToolRuntime[UserContext],
) -> str:
    """Buat jadwal perwalian untuk beberapa hari ke depan (khusus dosen wali).

    Gunakan tool ini ketika dosen wali ingin membuka slot jadwal perwalian,

    GUARDRAIL: Tanggal mulai, jumlah hari, jam mulai, dan jam selesai WAJIB berasal dari permintaan pengguna.
    Jangan pernah mengarang argumen atau mengisinya dengan "-" atau "dummy".

    Args yang dibutuhkna:
        tanggal_mulai: dalam format YYYY-MM-DD.
        jumlah_hari: 1-14 hari, agar tidak terlalu panjang.
        jam_mulai: dalam format HH:MM.
        jam_selesai: dalam format HH:MM.
        keterangan: Catatan atau informasi tambahan.
    """
    ctx = runtime.context

    if ctx.role != "dosen_wali":
        return "Hanya dosen wali yang dapat membuat jadwal perwalian."

    if not ctx.id_dosen_wali:
        return "Data dosen wali tidak ditemukan."

    # Validasi jumlah_hari
    if not (1 <= jumlah_hari <= 14):
        return "Jumlah hari harus antara 1 sampai 14 hari."

    # Parse tanggal
    try:
        start = _parse_date_natural(tanggal_mulai, "tanggal mulai")
    except ValueError as e:
        return str(e)

    try:
        mulai = _parse_time(jam_mulai, "jam mulai")
        selesai = _parse_time(jam_selesai, "jam selesai")
    except ValueError as e:
        return str(e)

    if mulai >= selesai:
        return "Jam mulai harus lebih awal dari jam selesai."

    if start < _today():
        return "Tanggal mulai tidak boleh di masa lalu."

    slot_dates = _build_slot_dates(start, jumlah_hari)
    weekend_dates = [slot_date for slot_date in slot_dates if _is_weekend(slot_date)]
    if weekend_dates:
        return (
            "Jadwal tidak dapat dibuat karena ada slot yang jatuh pada akhir pekan: "
            f"{_format_weekend_dates(weekend_dates)}."
        )

    log_step(
        f"Jadwal: dosen {ctx.nip} membuat {jumlah_hari} hari jadwal "
        f"mulai {tanggal_mulai} ({jam_mulai}–{jam_selesai})"
    )

    inserted = 0
    jadwal_ids = []
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                for tgl in slot_dates:
                    cur.execute(
                        """
                        INSERT INTO jadwal_perwalian
                            (tanggal, jam_mulai, jam_selesai, jenis_perwalian,
                             status, keterangan, id_dosen_wali)
                        VALUES (%s, %s, %s, 'jadwal_dosen', 'tersedia', %s, %s)
                        RETURNING id_jadwal
                        """,
                        (tgl, mulai, selesai, keterangan, ctx.id_dosen_wali),
                    )
                    row = cur.fetchone()
                    if row:
                        jadwal_ids.append(row[0])
                        inserted += 1
                conn.commit()
    except Exception as e:
        log_step(f"Jadwal: error — {e}")
        return f"Gagal membuat jadwal: {e}"

    # Tampilkan ringkasan
    end_date = start + timedelta(days=jumlah_hari - 1)
    log_step(f"Jadwal: {inserted} slot berhasil dibuat.")
    return (
        f"- Periode  : {_fmt_date(start)} s/d {_fmt_date(end_date)}\n"
        f"- Jam      : {_fmt_time(mulai)}–{_fmt_time(selesai)}\n"
        f"- Total    : {inserted} hari\n"
        f"- ID Jadwal: {', '.join(str(x) for x in jadwal_ids)}\n"
        f"- Keterangan: {keterangan}\n\n"
        f"Semua mahasiswa bimbingan dapat melihat dan melakukan booking pada jadwal tersebut."
    )


# ── Tool 4: Dosen kelola booking mahasiswa ─────────────────────────


@tool
def kelola_booking_mahasiswa(
    runtime: ToolRuntime[UserContext],
    aksi: str = "lihat",
    id_booking: int | None = None,
    catatan_dosen: str | None = None,
) -> str:
    """Lihat mahasiswa yang mendaftar, setujui, atau tolak permintaan booking perwalian (khusus dosen wali).

    GUARDRAIL: Tanyakan jika ada argumen yang kurang, jangan pernah mengarang

    Args:
        aksi: Gunakan 'lihat' (default) untuk melihat daftar mahasiswa yang mem-booking. 
              Gunakan 'disetujui' untuk menerima, 'ditolak' untuk menolak.
        id_booking: ID booking yang ingin diproses. Wajib jika aksi 'disetujui' atau 'ditolak'.
        catatan_dosen: Catatan dari dosen wali. Wajib jika aksi 'ditolak'.a
    """
    ctx = runtime.context

    if ctx.role != "dosen_wali":
        return "Hanya dosen wali yang dapat mengelola booking perwalian."

    if not ctx.id_dosen_wali:
        return "Data dosen wali tidak ditemukan."

    if aksi == "lihat":
        log_step(f"Kelola booking: dosen {ctx.nip} melihat daftar booking")
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        bp.id_booking,
                        bp.status,
                        m.nama AS nama_mahasiswa,
                        m.nim,
                        COALESCE(bp.tanggal_usulan, jp.tanggal) AS tanggal,
                        COALESCE(bp.jam_mulai, jp.jam_mulai) AS jam_mulai,
                        bp.keterangan,
                        bp.tipe_booking,
                        bp.id_jadwal
                    FROM booking_perwalian bp
                    JOIN perwalian p ON bp.id_perwalian = p.id_perwalian
                    JOIN mahasiswa m ON p.id_mahasiswa = m.id_mahasiswa
                    LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                    WHERE p.id_dosen_wali = %s
                    ORDER BY tanggal, jam_mulai
                    """,
                    (ctx.id_dosen_wali,)
                )
                rows = cur.fetchall()

        if not rows:
            return "Belum ada daftar booking perwalian masuk."

        lines = ["Daftar Booking Masuk:"]
        for row in rows:
            (
                b_id, status, nama_mhs, nim, tgl, jam, ket, tipe_booking, id_jadwal
            ) = row
            info_jadwal = f"ID Jadwal {id_jadwal}" if tipe_booking == "jadwal dosen" else "Usulan Mandiri"
            lines.append(
                f"- ID Booking: {b_id} | Mahasiswa: {nama_mhs} ({nim}) | "
                f"Waktu: {_fmt_date(tgl)} {_fmt_time(jam)} | "
                f"Tipe: {info_jadwal} | Status: {status}"
            )
            if ket:
                lines.append(f"  Keterangan: {ket}")

        log_step(f"Kelola booking: ditemukan {len(rows)} data booking.")
        return "\n".join(lines)

    # Validasi untuk aksi disetujui / ditolak
    if aksi not in ("disetujui", "ditolak"):
        return "Nilai aksi tidak valid. Gunakan 'lihat', 'disetujui' atau 'ditolak'."
        
    if not id_booking:
        return "Argumen id_booking wajib diisi untuk menyetujui atau menolak."

    catatan = catatan_dosen.strip() if catatan_dosen else None
    if aksi == "ditolak" and not catatan:
        return (
            "Untuk menolak booking, mohon sertakan catatan dosen atau alasan penolakan."
        )

    log_step(f"Kelola booking: dosen {ctx.nip} → booking {id_booking} → {aksi}")

    # Verifikasi bahwa booking ini memang milik mahasiswa bimbingan dosen ini
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    bp.id_booking,
                    bp.status,
                    m.nama AS nama_mahasiswa,
                    m.nim,
                    COALESCE(bp.tanggal_usulan, jp.tanggal) AS tanggal,
                    COALESCE(bp.jam_mulai, jp.jam_mulai) AS jam_mulai
                FROM booking_perwalian bp
                JOIN perwalian p ON bp.id_perwalian = p.id_perwalian
                JOIN mahasiswa m ON p.id_mahasiswa = m.id_mahasiswa
                LEFT JOIN jadwal_perwalian jp ON bp.id_jadwal = jp.id_jadwal
                WHERE bp.id_booking = %s
                  AND p.id_dosen_wali = %s
                """,
                (id_booking, ctx.id_dosen_wali),
            )
            row = cur.fetchone()

    if not row:
        return f"Booking ID {id_booking} tidak ditemukan atau bukan milik mahasiswa bimbingan Anda."

    _id, status_saat_ini, nama_mhs, nim, tanggal, jam_mulai = row

    # Jangan proses ulang booking yang sudah final
    if status_saat_ini in ("disetujui", "ditolak", "dibatalkan", "selesai"):
        return f"Booking ini sudah berstatus '{status_saat_ini}' dan tidak dapat diubah lagi."
    if status_saat_ini == "menunggu" and tanggal and jam_mulai:
        if datetime.combine(tanggal, jam_mulai) < _now():
            return "Booking ini sudah terlambat dan tidak dapat diproses."

    # Update status
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE booking_perwalian
                    SET status = %s::booking_status, catatan_dosen = %s
                    WHERE id_booking = %s
                    """,
                    (aksi, catatan, id_booking),
                )
                conn.commit()
    except Exception as e:
        log_step(f"Kelola booking: error — {e}")
        return f"Gagal memperbarui status booking: {e}"

    label = "Disetujui" if aksi == "disetujui" else "Ditolak"
    log_step(f"Kelola booking: berhasil → {aksi}")
    return (
        f"Status booking berhasil diperbarui!\n"
        f"- ID Booking    : {id_booking}\n"
        f"- Mahasiswa     : {nama_mhs} ({nim})\n"
        f"- Jadwal        : {_fmt_date(tanggal)} {_fmt_time(jam_mulai)}\n"
        f"- Status baru   : {label}\n"
        f"- Catatan dosen : {catatan or '-'}\n"
    )
