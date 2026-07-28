from backend.agent.tools.rag_tool import search_dokumen_akademik
from backend.agent.tools.khs_tool import analisis_khs
from backend.agent.tools.jadwal_tool import (
    lihat_jadwal_perwalian,
    booking_perwalian,
    buat_jadwal_perwalian,
    kelola_booking_mahasiswa,
)
from backend.agent.tools.monitoring_tool import (
    get_daftar_mahasiswa,
    lihat_dosen_wali_saya,
    lihat_mata_kuliah_program_studi,
)
from backend.agent.tools.pengumuman_tool import (
    buat_pengumuman,
    lihat_pengumuman,
)


def get_tools_for_role(role: str) -> list:

    shared_tools = [
        search_dokumen_akademik,
        lihat_jadwal_perwalian,
        lihat_pengumuman,
        lihat_mata_kuliah_program_studi,
    ]

    if role == "mahasiswa":
        return shared_tools + [
            analisis_khs,
            lihat_dosen_wali_saya,
            booking_perwalian,      
        ]

    if role == "dosen_wali":
        return shared_tools + [
            get_daftar_mahasiswa,
            buat_pengumuman,
            buat_jadwal_perwalian,   # buka slot N hari
            kelola_booking_mahasiswa, # approve / tolak request
        ]

    return shared_tools
