from dataclasses import dataclass
from typing import Literal

UserRole = Literal["mahasiswa", "dosen_wali"]

@dataclass(frozen=True)
class UserContext:

    user_id: int
    role: UserRole
    nama: str

    nim: str | None = None
    id_mahasiswa: int | None = None
    semester: str | None = None

    nip: int | None = None
    id_dosen_wali: int | None = None

    id_program_studi: int | None = None
