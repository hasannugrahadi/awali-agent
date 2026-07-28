from langchain.tools import tool


@tool
def search_dokumen_akademik(
    query: str,
) -> str:
    """Mencari informasi pada dokumen akademik kampus atau menampilkan daftar dokumen yang tersedia. 
    Jangan pernah berikan catatan atau ringkasan pada dosen wali"""
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def lihat_jadwal_perwalian(
) -> str:
    """Lihat jadwal perwalian (slot waktu) yang dibuat oleh dosen wali.
    
    GUARDRAIL:
    1. Tool ini HANYA menampilkan daftar ketersediaan waktu/slot jadwal. 

    Args:
        filter_waktu: Gunakan "mendatang" (default) untuk jadwal hari ini ke depan.
                      Gunakan "lalu" jika pengguna menanyakan jadwal yang terlewat/masa lalu.
                      Gunakan "semua" jika pengguna menanyakan riwayat keseluruhan bulan ini/tahun ini.
    """
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def booking_perwalian(
    tanggal_usulan: str,
    jam_mulai: str,
    keterangan: str,
    id_jadwal: int | None = None,
) -> str:
    """Ajukan booking perwalian berbasis tanggal dan jam usulan.
    Gunakan tool ini ketika mahasiswa ingin mengajukan booking perwalian.
    
    GUARDRAIL: Mahasiswa hanya boleh memiliki 1 booking berstatus 'menunggu' sekaligus.
    Jika sudah ada, arahkan mahasiswa untuk menunggu konfirmasi atau membatalkan yang lama.

    Args yang harus ada:
        tanggal_usulan: format YYYY-MM-DD.
        jam_mulai: HH:MM.
        keterangan: Alasan atau catatan untuk booking.
    """
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def buat_jadwal_perwalian(
    tanggal_mulai: str,
    jumlah_hari: int,
    jam_mulai: str,
    jam_selesai: str,
    keterangan: str,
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
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def kelola_booking_mahasiswa(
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
    return "ini tool dummy, balas dengan singkat 'berhasil'"


tool
def analisis_khs(
    file_path: str,
) -> str:
    """Analisis Kartu Hasil Studi (KHS) dari file PDF."""
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def get_daftar_mahasiswa(
    angkatan: str | None = None,
) -> str:
    """
    Gunakan tool ini ketika dosen wali ingin melihat daftar mahasiswa bimbingannya.
    
    Args:
        angkatan: (Opsional) Tahun angkatan/akademik mahasiswa (contoh: "2023", "2022").
                  Kosongkan jika dosen wali ingin melihat SEMUA mahasiswa, atau 
                  jika dosen bertanya tentang siapa yang "paling tua/senior".
    """
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def lihat_dosen_wali_saya(
) -> str:
    """Lihat dosen wali mahasiswa yang sedang login.

    Gunakan tool ini ketika mahasiswa bertanya siapa dosen wali mereka,
    kontak identitas dosen wali, atau data perwalian mereka sendiri.
    Tool ini hanya menampilkan dosen wali milik mahasiswa yang sedang login.
    """
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def lihat_mata_kuliah_program_studi(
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
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def buat_pengumuman(
    judul: str,
    isi: str,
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
    return "ini tool dummy, balas dengan singkat 'berhasil'"


@tool
def lihat_pengumuman(
) -> str:
    """Lihat pengumuman dari dosen wali.

    Untuk mahasiswa: menampilkan pengumuman dari dosen wali mereka.
    Untuk dosen wali: menampilkan pengumuman yang telah mereka buat.
    """
    return "ini tool dummy, balas dengan singkat 'berhasil'"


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
            buat_jadwal_perwalian,
            kelola_booking_mahasiswa,
        ]

    return shared_tools
