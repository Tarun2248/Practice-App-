"""Configuration and verified 83-chapter catalog for practice24x7."""

import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
PAGES_DIR = DATA_DIR / "pages"
EXTRACTED_DIR = DATA_DIR / "extracted"
IMAGES_DIR = DATA_DIR / "images"
DB_PATH = DATA_DIR / "pyq_tracker.db"
CHROMA_DIR = DATA_DIR / "chroma_db"
FRONTEND_DIR = PROJECT_DIR / "frontend"

load_dotenv(BACKEND_DIR / ".env")

OWNER_NAME = os.getenv("OWNER_NAME", "Obito").strip()
OWNER_ID = os.getenv("OWNER_ID", "Obito_2248").strip()
OWNER_PASS = os.getenv("OWNER_PASS", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_ROUTER_MODEL = os.getenv("GROQ_ROUTER_MODEL", "openai/gpt-oss-20b")
GROQ_CHAT_MODEL = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
GROQ_WHISPER_MODEL = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")

SOURCE_JSONS = {
    "biology": PROJECT_DIR / "KOHINOORBIOPYQ39NEET (1).json",
    "chemistry": PROJECT_DIR / "CHEMISTRY 39 YEARS PYQs BY TEAM KOHINOOR .json",
    "physics": PROJECT_DIR / "PHYSICS 39 PYQ BY TEAM KOHINOOR #TeamKohinoor .json",
}

# Verified 83-chapter catalog: (class_level, chapter_num, chapter_name, start_page, end_page, expected_questions)
CHAPTER_CATALOG = {
    "biology": [
        ("XI", 1, "The Living World", "A-1", "A-5", 35),
        ("XI", 2, "Biological Classification", "A-6", "A-20", 145),
        ("XI", 3, "Plant Kingdom", "A-21", "A-36", 158),
        ("XI", 4, "Animal Kingdom", "A-37", "A-54", 181),
        ("XI", 5, "Morphology of Flowering Plants", "A-55", "A-68", 136),
        ("XI", 6, "Anatomy of Flowering Plants", "A-69", "A-80", 121),
        ("XI", 7, "Structural Organisation in Animals", "A-81", "A-93", 91),
        ("XI", 8, "Cell: The Unit of Life", "A-94", "A-110", 150),
        ("XI", 9, "Biomolecules", "A-111", "A-124", 108),
        ("XI", 10, "Cell Cycle and Cell Division", "A-125", "A-136", 96),
        ("XI", 11, "Photosynthesis in Higher Plants", "A-137", "A-149", 119),
        ("XI", 12, "Respiration in Plants", "A-150", "A-159", 78),
        ("XI", 13, "Plant Growth and Development", "A-160", "A-168", 87),
        ("XI", 14, "Breathing and Exchange of Gases", "A-169", "A-177", 61),
        ("XI", 15, "Body Fluids and Circulation", "A-178", "A-190", 105),
        ("XI", 16, "Excretory Products and their Elimination", "A-191", "A-199", 58),
        ("XI", 17, "Locomotion and Movement", "A-200", "A-209", 69),
        ("XI", 18, "Neural Control and Coordination", "A-210", "A-215", 45),
        ("XI", 19, "Chemical Coordination and Integration", "A-216", "A-228", 116),
        ("XII", 1, "Sexual Reproduction in Flowering Plants", "B-1", "B-14", 148),
        ("XII", 2, "Human Reproduction", "B-15", "B-30", 122),
        ("XII", 3, "Reproductive Health", "B-31", "B-39", 62),
        ("XII", 4, "Principles of Inheritance and Variation", "B-40", "B-69", 264),
        ("XII", 5, "Molecular Basis of Inheritance", "B-70", "B-92", 228),
        ("XII", 6, "Evolution", "B-93", "B-111", 171),
        ("XII", 7, "Human Health and Disease", "B-112", "B-129", 160),
        ("XII", 8, "Microbes in Human Welfare", "B-130", "B-138", 79),
        ("XII", 9, "Biotechnology: Principles and Processes", "B-139", "B-153", 117),
        ("XII", 10, "Biotechnology and Its Applications", "B-154", "B-164", 90),
        ("XII", 11, "Organisms and Populations", "B-165", "B-179", 125),
        ("XII", 12, "Ecosystem", "B-180", "B-189", 81),
        ("XII", 13, "Biodiversity and Conservation", "B-190", "B-200", 103),
    ],
    "chemistry": [
        ("XI", 1, "Some Basic Concepts of Chemistry", "A-1", "A-11", 62),
        ("XI", 2, "Structure of Atom", "A-12", "A-23", 79),
        ("XI", 3, "Classification of Elements and Periodicity in Properties", "A-24", "A-31", 57),
        ("XI", 4, "Chemical Bonding and Molecular Structure", "A-32", "A-50", 147),
        ("XI", 5, "Thermodynamics", "A-51", "A-63", 89),
        ("XI", 6, "Equilibrium", "A-64", "A-82", 117),
        ("XI", 7, "Redox Reactions", "A-83", "A-86", 26),
        ("XI", 8, "The p-Block Elements (Group 13 and 14)", "A-87", "A-89", 19),
        ("XI", 9, "Organic Chemistry - Some Basic Principles and Techniques", "A-90", "A-102", 95),
        ("XI", 10, "Hydrocarbons", "A-103", "A-120", 117),
        ("XII", 1, "Solutions", "B-1", "B-10", 75),
        ("XII", 2, "Electrochemistry", "B-11", "B-23", 80),
        ("XII", 3, "Chemical Kinetics", "B-24", "B-39", 88),
        ("XII", 4, "The p-Block Elements (Group 15, 16, 17 and 18)", "B-40", "B-46", 54),
        ("XII", 5, "The d- and f- Block Elements", "B-47", "B-55", 80),
        ("XII", 6, "Coordination Compounds", "B-56", "B-70", 99),
        ("XII", 7, "Haloalkanes and Haloarenes", "B-71", "B-80", 59),
        ("XII", 8, "Alcohols, Phenols and Ethers", "B-81", "B-93", 70),
        ("XII", 9, "Aldehydes, Ketones and Carboxylic Acids", "B-94", "B-115", 118),
        ("XII", 10, "Amines", "B-116", "B-128", 73),
        ("XII", 11, "Biomolecules", "B-129", "B-136", 61),
        ("XII", 12, "Principles Related to Practical Chemistry", "B-137", "B-140", 21),
    ],
    "physics": [
        ("XI", 1, "Units and Measurements", "A-1", "A-10", 68),
        ("XI", 2, "Motion in a Straight Line", "A-11", "A-21", 63),
        ("XI", 3, "Motion in a Plane", "A-22", "A-30", 59),
        ("XI", 4, "Laws of Motion", "A-31", "A-44", 81),
        ("XI", 5, "Work, Energy and Power", "A-45", "A-60", 99),
        ("XI", 6, "System of Particles and Rotational Motion", "A-61", "A-80", 113),
        ("XI", 7, "Gravitation", "A-81", "A-93", 71),
        ("XI", 8, "Mechanical Properties of Solids", "A-94", "A-96", 15),
        ("XI", 9, "Mechanical Properties of Fluids", "A-97", "A-102", 31),
        ("XI", 10, "Thermal Properties of Matter", "A-103", "A-108", 30),
        ("XI", 11, "Thermodynamics", "A-109", "A-117", 53),
        ("XI", 12, "Kinetic Theory", "A-118", "A-125", 49),
        ("XI", 13, "Oscillations", "A-126", "A-137", 76),
        ("XI", 14, "Waves", "A-138", "A-148", 76),
        ("XII", 1, "Electric Charges and Fields", "B-1", "B-10", 48),
        ("XII", 2, "Electrostatic Potential and Capacitance", "B-11", "B-27", 83),
        ("XII", 3, "Current Electricity", "B-28", "B-49", 123),
        ("XII", 4, "Moving Charges and Magnetism", "B-50", "B-69", 108),
        ("XII", 5, "Magnetism and Matter", "B-70", "B-74", 30),
        ("XII", 6, "Electromagnetic Induction", "B-75", "B-83", 49),
        ("XII", 7, "Alternating Current", "B-84", "B-93", 64),
        ("XII", 8, "Electromagnetic Waves", "B-94", "B-100", 49),
        ("XII", 9, "Ray Optics and Optical Instruments", "B-101", "B-115", 86),
        ("XII", 10, "Wave Optics", "B-116", "B-123", 48),
        ("XII", 11, "Dual Nature of Radiation and Matter", "B-124", "B-135", 76),
        ("XII", 12, "Atoms", "B-136", "B-145", 62),
        ("XII", 13, "Nuclei", "B-146", "B-154", 60),
        ("XII", 14, "Semiconductor Electronics: Materials, Devices and Simple Circuits", "B-155", "B-169", 96),
        ("XII", 15, "Experimental Skills", "B-170", "B-172", 11),
    ],
}
