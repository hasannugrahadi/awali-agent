# Awali

Awali merupakan AI Agent berbasis large language model yang dibuat sebagai asisten dalam perwalian mahasiswa dan dosen wali. Poyek ini dikembangkan sebagai skripsi D4-Teknik Informatika Politeknik Negeri Jember dengan judul:

**_Pengembangan AI Agent Sebagai Pendamping Tugas Dosen Wali Berbasis Large Language Model Menggunakan Framework LangChain_**

Untuk abstrak dan lebih lengkapnya ada di [sini](https://sipora.polije.ac.id/58819/).

## Tech Stack:
- LLM: gpt-oss-20b (Groq, Openrouter sebagai fallback)
- Embedding Model: all-indo-e5-small-v4
- Database: Postgresql 17 dengan pgvector
- Orchestration: LangChain
- REST API: FastAPI
- Presentation: React+Vite
- Tool-calling evaluation: Scikit-learn
- RAG evaluation: Ragas (gemma-4-31b-it & gemini-embedding-2)

Keseluruhan library python dan versi ada di requirements.txt


## Note:
- Dikarenakan sistem informasi untuk perwalian yang ada pada pada tempat penelitian belum memadai, data pengguna yang digunakan dalam penelitian seperti nama, KHS, dan data pribadi lainnya bersifat buatan.
- Menyambung dari poin pertama, AI Agent ini tidak memilki definisi migration. Repository kodingan ini hanya ditujukan untuk base code yang telah dikembangkan.
- RAG pipeline yang dikembangkan belum membentuk pipeline utuh yang dapat berjalan secara otomatis mulai dari penambahan data hingga evaluasi. Saya harap apabila pengembangan dilanjutkan dapat mengintegrasikan pra-pemrosesan terhadap dokumen yang ada pada sistem informasi hingga evaluasi dengan Ragas.

Jika ada yang ingin ditanyakan atau ada saran jangan sungkan untuk menghubungi saya, salam 👋.


___


# Awali

Awali is a large language model-based AI Agent created as an assistant for academic advising between students and academic advisors. This project was developed as an undergraduate thesis for the Applied Bachelor of Informatics Engineering at Politeknik Negeri Jember (State Polytechnic of Jember), titled:

**_Development Of A Large Language Model-based AI Agent For Assisting Academic Advisors Using The LangChain Framework_**

For the abstract and further details, you can click [here](https://sipora.polije.ac.id/58819/).

## Tech Stack:
- LLM: gpt-oss-20b (Groq, Openrouter as fallback)
- Embedding Model: all-indo-e5-small-v4
- Database: Postgresql 17 with pgvector
- Orchestration: LangChain
- REST API: FastAPI
- Presentation: React+Vite
- Tool-calling evaluation: Scikit-learn
- RAG evaluation: Ragas (gemma-4-31b-it & gemini-embedding-2)

All python libraries and their version are in the requirements.txt

## Note:
- Because the existing academic advising information system at the research location is not yet adequate, the user data used in the research, such as names, study result cards (KHS), and other personal data, are synthetic
- Following up on the first point, this AI Agent does not have migration definitions. This code repository is only intended for the base code that has been developed.
- The developed RAG pipeline has not yet formed a complete pipeline that can run automatically from data ingestion to evaluation. I hope that if development continues, it can integrate the pre-process for existing documents in the information system through to the evaluation with Ragas.

If you have any questions or advice, please feel free to contact me, cheers 👋.
