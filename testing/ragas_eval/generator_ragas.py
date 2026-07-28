import json
import os
import random

from dotenv import load_dotenv

from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI

from ragas.embeddings import GoogleEmbeddings
from ragas.run_config import RunConfig
from ragas.testset import TestsetGenerator
from ragas.llms import LangchainLLMWrapper
from ragas.cache import DiskCacheBackend
from ragas.testset.persona import Persona
from ragas.testset.synthesizers.single_hop.specific import SingleHopSpecificQuerySynthesizer

load_dotenv()
google_api_key = os.getenv("GOOGLE_API_KEY") or ""
google_llm = os.getenv("GOOGLE_MODEL") or ""
google_embedding = os.getenv("GOOGLE_EMBEDDING_MODEL") or ""
local_chace = DiskCacheBackend()

base_llm = ChatGoogleGenerativeAI(
    model=google_llm, 
    google_api_key=google_api_key,
    temperature=0.3,
    max_retries=10,
)

generator_llm = LangchainLLMWrapper(base_llm)

generator_embeddings = GoogleEmbeddings(
    model=google_embedding,
)

selected_chunks = []
jsonl_list = [
    "jsonl/peraturan_akademik.jsonl",
    "jsonl/kode_etik_mahasiswa.jsonl",
    "jsonl/magang.jsonl",
    "jsonl/skripsi_tugas_akhir.jsonl"
]

for file_name in jsonl_list:
    try:
        with open(file_name, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                    
                data = json.loads(line)
                
                isi_teks = data.get("isi_chunk")
                metadata = data.get("metadata", {})
                
                if isi_teks and len(isi_teks.strip()) > 0:
                    doc = Document(
                        page_content=isi_teks,
                        metadata=metadata
                    )
                    selected_chunks.append(doc)
                    
    except FileNotFoundError:
        print(f"File not found: {file_name}")

total_chunk = len(selected_chunks)
testset_size = 50

if total_chunk > testset_size:
    selected_chunks = random.sample(selected_chunks, testset_size)


personas = [
    Persona(
        name="mahasiswa",
        role_description="seorangan mahasiswa yang ingin tahu tentang peraturan akademik dalam perkuliahan, kode etik mahasiswa, pedoman magang, dan pedoman tugas akhir",
    ),
    Persona(
        name="dosen wali",
        role_description="seorang dosen wali yang ingin tahu tentang peraturan akademik dalam perkuliahan, kode etik mahasiswa, pedoman magang, dan pedoman tugas akhir",
    ),
]

generator = TestsetGenerator(
    llm=generator_llm,
    embedding_model=generator_embeddings, # type: ignore
    persona_list=personas,
)

run_config = RunConfig(
    max_workers=1,
    max_retries=15,
    max_wait=60
)

distribution = [
        (SingleHopSpecificQuerySynthesizer(llm=generator_llm), 1.0),
    ]

testset = generator.generate_with_chunks(
    chunks=selected_chunks,
    testset_size=30,
    run_config=run_config,
    query_distribution=distribution
)

output_file = "testset.csv"
testset.to_csv(output_file)