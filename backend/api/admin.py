"""API Admin — CRUD mahasiswa dan dosen_wali."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.core.config import settings
from backend.core.database import get_connection

router = APIRouter(prefix="/admin", tags=["Admin"])


class AdminLoginRequest(BaseModel):
    username: str
    password: str


class MahasiswaCreate(BaseModel):
    nim: str
    nama: str
    email: str
    semester: int
    id_program_studi: int
    id_dosen_wali: int
    tahun_akademik: str
    password: str


class MahasiswaUpdate(BaseModel):
    nim: str | None = None
    nama: str | None = None
    email: str | None = None
    semester: int | None = None
    id_program_studi: int | None = None


class DosenWaliCreate(BaseModel):
    nip: str
    nama: str
    email: str
    id_program_studi: int
    password: str


class DosenWaliUpdate(BaseModel):
    nip: str | None = None
    nama: str | None = None
    email: str | None = None
    id_program_studi: int | None = None


# ── Auth Admin ──────────────────────────────────────────────────────


@router.post("/login")
def admin_login(req: AdminLoginRequest):
    if (
        req.username == settings.admin_username
        and req.password == settings.admin_password
    ):
        return {
            "success": True,
            "user": {
                "id_user": 0,
                "nama": "Admin",
                "email": "admin@awali.local",
                "role": "admin",
            },
        }
    raise HTTPException(status_code=401, detail="Username atau password salah.")


# ── Program Studi (untuk dropdown) ──────────────────────────────────


@router.get("/program-studi")
def get_program_studi() -> list[dict[str, Any]]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_program_studi, kode_program_studi, nama_program_studi, jenjang
                FROM program_studi
                ORDER BY nama_program_studi
                """
            )
            rows = cur.fetchall()
    return [
        {
            "id": r[0],
            "kode": r[1],
            "nama": r[2],
            "jenjang": r[3],
        }
        for r in rows
    ]


# ── CRUD Mahasiswa ──────────────────────────────────────────────────


@router.get("/mahasiswa")
def list_mahasiswa():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    m.id_mahasiswa,
                    m.nim,
                    m.nama,
                    m.semester,
                    u.email,
                    ps.nama_program_studi,
                    ps.jenjang,
                    m.id_program_studi
                FROM mahasiswa m
                JOIN users u ON m.id_user = u.id_user
                JOIN program_studi ps ON m.id_program_studi = ps.id_program_studi
                ORDER BY m.nama
                """
            )
            rows = cur.fetchall()
    return [
        {
            "id_mahasiswa": r[0],
            "nim": r[1],
            "nama": r[2],
            "semester": r[3],
            "email": r[4],
            "program_studi": r[5],
            "jenjang": r[6],
            "id_program_studi": r[7],
        }
        for r in rows
    ]


@router.post("/mahasiswa")
def create_mahasiswa(payload: MahasiswaCreate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Cek NIM duplikat
            cur.execute(
                "SELECT id_mahasiswa FROM mahasiswa WHERE nim = %s", (payload.nim,)
            )
            if cur.fetchone():
                raise HTTPException(400, "NIM sudah terdaftar.")

            # Cek email duplikat
            cur.execute("SELECT id_user FROM users WHERE email = %s", (payload.email,))
            if cur.fetchone():
                raise HTTPException(400, "Email sudah terdaftar.")

            # Insert user
            cur.execute(
                """
                INSERT INTO users (nama, email, password_hash, role)
                VALUES (%s, %s, %s, 'mahasiswa')
                RETURNING id_user
                """,
                (payload.nama, payload.email, payload.password),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(500, "Gagal membuat user.")
            id_user = row[0]

            # Insert mahasiswa
            cur.execute(
                """
                INSERT INTO mahasiswa (nim, semester, id_user, id_program_studi, nama)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id_mahasiswa
                """,
                (
                    payload.nim,
                    payload.semester,
                    id_user,
                    payload.id_program_studi,
                    payload.nama,
                ),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(500, "Gagal membuat mahasiswa.")
            id_mahasiswa = row[0]

            # Insert perwalian agar relasi mahasiswa-dosen wali tersimpan
            cur.execute(
                """
                INSERT INTO perwalian (tahun_akademik, id_dosen_wali, id_mahasiswa)
                VALUES (%s, %s, %s)
                RETURNING id_perwalian
                """,
                (payload.tahun_akademik, payload.id_dosen_wali, id_mahasiswa),
            )
            perwalian_row = cur.fetchone()
            if not perwalian_row:
                raise HTTPException(500, "Gagal membuat data perwalian.")

            conn.commit()
            return {
                "success": True,
                "id_mahasiswa": id_mahasiswa,
                "id_perwalian": perwalian_row[0],
            }


@router.put("/mahasiswa/{id_mahasiswa}")
def update_mahasiswa(id_mahasiswa: int, payload: MahasiswaUpdate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Ambil id_user mahasiswa
            cur.execute(
                "SELECT id_user FROM mahasiswa WHERE id_mahasiswa = %s", (id_mahasiswa,)
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Mahasiswa tidak ditemukan.")
            id_user = row[0]

            # Update mahasiswa
            updates = []
            params = []
            if payload.nim is not None:
                updates.append("nim = %s")
                params.append(payload.nim)
            if payload.nama is not None:
                updates.append("nama = %s")
                params.append(payload.nama)
            if payload.semester is not None:
                updates.append("semester = %s")
                params.append(payload.semester)
            if payload.id_program_studi is not None:
                updates.append("id_program_studi = %s")
                params.append(payload.id_program_studi)

            if updates:
                params.append(id_mahasiswa)
                cur.execute(
                    f"UPDATE mahasiswa SET {', '.join(updates)} WHERE id_mahasiswa = %s",
                    tuple(params),
                )

            # Update users (nama, email)
            user_updates = []
            user_params = []
            if payload.nama is not None:
                user_updates.append("nama = %s")
                user_params.append(payload.nama)
            if payload.email is not None:
                user_updates.append("email = %s")
                user_params.append(payload.email)

            if user_updates:
                user_params.append(id_user)
                cur.execute(
                    f"UPDATE users SET {', '.join(user_updates)} WHERE id_user = %s",
                    tuple(user_params),
                )

            conn.commit()
            return {"success": True}


@router.delete("/mahasiswa/{id_mahasiswa}")
def delete_mahasiswa(id_mahasiswa: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Ambil id_user dulu
            cur.execute(
                "SELECT id_user FROM mahasiswa WHERE id_mahasiswa = %s", (id_mahasiswa,)
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Mahasiswa tidak ditemukan.")
            id_user = row[0]

            # Hapus mahasiswa (cascade akan hapus perwalian jika ada)
            cur.execute(
                "DELETE FROM mahasiswa WHERE id_mahasiswa = %s", (id_mahasiswa,)
            )
            # Hapus user
            cur.execute("DELETE FROM users WHERE id_user = %s", (id_user,))
            conn.commit()
            return {"success": True}


# ── CRUD Dosen Wali ─────────────────────────────────────────────────


@router.get("/dosen-wali")
def list_dosen_wali():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    dw.id_dosen_wali,
                    dw.nip,
                    dw.nama,
                    u.email,
                    ps.nama_program_studi,
                    ps.jenjang,
                    dw.id_program_studi
                FROM dosen_wali dw
                JOIN users u ON dw.id_user = u.id_user
                JOIN program_studi ps ON dw.id_program_studi = ps.id_program_studi
                ORDER BY dw.nama
                """
            )
            rows = cur.fetchall()
    return [
        {
            "id_dosen_wali": r[0],
            "nip": r[1],
            "nama": r[2],
            "email": r[3],
            "program_studi": r[4],
            "jenjang": r[5],
            "id_program_studi": r[6],
        }
        for r in rows
    ]


@router.post("/dosen-wali")
def create_dosen_wali(payload: DosenWaliCreate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Cek NIP duplikat
            cur.execute(
                "SELECT id_dosen_wali FROM dosen_wali WHERE nip = %s", (payload.nip,)
            )
            if cur.fetchone():
                raise HTTPException(400, "NIP sudah terdaftar.")

            # Cek email duplikat
            cur.execute("SELECT id_user FROM users WHERE email = %s", (payload.email,))
            if cur.fetchone():
                raise HTTPException(400, "Email sudah terdaftar.")

            # Insert user
            cur.execute(
                """
                INSERT INTO users (nama, email, password_hash, role)
                VALUES (%s, %s, %s, 'dosen_wali')
                RETURNING id_user
                """,
                (payload.nama, payload.email, payload.password),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(500, "Gagal membuat user.")
            id_user = row[0]

            # Insert dosen_wali
            cur.execute(
                """
                INSERT INTO dosen_wali (nip, id_user, id_program_studi, nama)
                VALUES (%s, %s, %s, %s)
                RETURNING id_dosen_wali
                """,
                (payload.nip, id_user, payload.id_program_studi, payload.nama),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(500, "Gagal membuat dosen wali.")
            conn.commit()
            return {"success": True, "id_dosen_wali": row[0]}


@router.put("/dosen-wali/{id_dosen_wali}")
def update_dosen_wali(id_dosen_wali: int, payload: DosenWaliUpdate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Ambil id_user dosen
            cur.execute(
                "SELECT id_user FROM dosen_wali WHERE id_dosen_wali = %s",
                (id_dosen_wali,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Dosen wali tidak ditemukan.")
            id_user = row[0]

            # Update dosen_wali
            updates = []
            params = []
            if payload.nip is not None:
                updates.append("nip = %s")
                params.append(payload.nip)
            if payload.nama is not None:
                updates.append("nama = %s")
                params.append(payload.nama)
            if payload.id_program_studi is not None:
                updates.append("id_program_studi = %s")
                params.append(payload.id_program_studi)

            if updates:
                params.append(id_dosen_wali)
                cur.execute(
                    f"UPDATE dosen_wali SET {', '.join(updates)} WHERE id_dosen_wali = %s",
                    tuple(params),
                )

            # Update users (nama, email)
            user_updates = []
            user_params = []
            if payload.nama is not None:
                user_updates.append("nama = %s")
                user_params.append(payload.nama)
            if payload.email is not None:
                user_updates.append("email = %s")
                user_params.append(payload.email)

            if user_updates:
                user_params.append(id_user)
                cur.execute(
                    f"UPDATE users SET {', '.join(user_updates)} WHERE id_user = %s",
                    tuple(user_params),
                )

            conn.commit()
            return {"success": True}


@router.delete("/dosen-wali/{id_dosen_wali}")
def delete_dosen_wali(id_dosen_wali: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Ambil id_user dulu
            cur.execute(
                "SELECT id_user FROM dosen_wali WHERE id_dosen_wali = %s",
                (id_dosen_wali,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Dosen wali tidak ditemukan.")
            id_user = row[0]

            # Hapus dosen_wali (cascade akan hapus perwalian jika ada)
            cur.execute(
                "DELETE FROM dosen_wali WHERE id_dosen_wali = %s", (id_dosen_wali,)
            )
            # Hapus user
            cur.execute("DELETE FROM users WHERE id_user = %s", (id_user,))
            conn.commit()
            return {"success": True}
