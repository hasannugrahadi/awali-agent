from pydantic import BaseModel
from fastapi import APIRouter, HTTPException

from backend.core.database import get_connection
from backend.agent.context import UserContext

router = APIRouter(prefix="/auth", tags=["Auth"])

class LoginRequest(BaseModel):
    email: str
    password: str


def _serialize_user_context(ctx: UserContext) -> dict:
    return {
        "id_user": ctx.user_id,
        "role": ctx.role,
        "nama": ctx.nama,
        "display_name": ctx.nama,
        "nama_mahasiswa": ctx.nama if ctx.role == "mahasiswa" else None,
        "nama_dosen_wali": ctx.nama if ctx.role == "dosen_wali" else None,
        "nim": ctx.nim,
        "nip": ctx.nip,
        "id_mahasiswa": ctx.id_mahasiswa,
        "id_dosen_wali": ctx.id_dosen_wali,
        "id_program_studi": ctx.id_program_studi,
    }


def get_user_context_by_id(id_user: int) -> UserContext:
    """Helper untuk mendapatkan UserContext berdasarkan id_user dari database."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT nama, role FROM users WHERE id_user = %s", (id_user,))
            user_row = cur.fetchone()
            if not user_row:
                raise ValueError("User tidak ditemukan")
            nama_user, role = user_row
            
            kwargs = {
                "user_id": id_user,
                "nama": nama_user,
                "role": role,
            }
            
            if role == "mahasiswa":
                cur.execute(
                    """
                    SELECT id_mahasiswa, nim, id_program_studi, semester, nama
                    FROM mahasiswa
                    WHERE id_user = %s
                    """,
                    (id_user,)
                )
                mhs_row = cur.fetchone()
                if mhs_row:
                    kwargs["id_mahasiswa"] = mhs_row[0]
                    kwargs["nim"] = mhs_row[1]
                    kwargs["id_program_studi"] = mhs_row[2]
                    kwargs["semester"] = mhs_row[3]
                    kwargs["nama"] = mhs_row[4]
            elif role == "dosen_wali":
                cur.execute(
                    """
                    SELECT id_dosen_wali, nip, id_program_studi, nama
                    FROM dosen_wali
                    WHERE id_user = %s
                    """,
                    (id_user,)
                )
                dsn_row = cur.fetchone()
                if dsn_row:
                    kwargs["id_dosen_wali"] = dsn_row[0]
                    kwargs["nip"] = dsn_row[1]
                    kwargs["id_program_studi"] = dsn_row[2]
                    kwargs["nama"] = dsn_row[3]
                    
            return UserContext(**kwargs)

@router.post("/login")
def login(req: LoginRequest):
    """Mock login endpoint (uses plain text password matching)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Cari user
            cur.execute(
                "SELECT id_user, password_hash FROM users WHERE email = %s",
                (req.email,)
            )
            user_row = cur.fetchone()
            
            if not user_row:
                raise HTTPException(status_code=401, detail="Email tidak ditemukan")
                
            id_user, password_hash = user_row
            
            # Plain text check sesuai arahan user
            if password_hash != req.password:
                raise HTTPException(status_code=401, detail="Password salah")
                
            # Dapatkan detail context
            try:
                ctx = get_user_context_by_id(id_user)
            except ValueError as e:
                raise HTTPException(status_code=404, detail=str(e))
                
            return {
                "status": "success", 
                "user": _serialize_user_context(ctx)
            }


@router.get("/user/{id_user}")
def get_current_user(id_user: int):
    try:
        ctx = get_user_context_by_id(id_user)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return {"user": _serialize_user_context(ctx)}
