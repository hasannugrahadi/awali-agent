from dataclasses import dataclass
from typing import Literal

UserRole = Literal["mahasiswa", "dosen_wali"]


@dataclass(frozen=True)
class EvalUserContext:

    user_id: int
    role: UserRole
    nama: str

    # Mahasiswa
    nim: str | None = None
    id_mahasiswa: int | None = None
    semester: int | None = None

    # Dosen wali
    nip: str | None = None
    id_dosen_wali: int | None = None

    # Shared
    id_program_studi: int | None = None
