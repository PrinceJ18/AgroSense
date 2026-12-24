import os
import re
import sqlite3
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from google import genai
except ImportError:
    genai = None


BASE_DIR = Path(__file__).resolve().parent.parent


def load_local_env():
    env_path = BASE_DIR / ".env"

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


class AgroSenseChatbot:
    """Improved hybrid RAG engine for AgroSense."""
    # ENAM_DIRECTORY_RAG_INTEGRATION_V1

    SIMILARITY_THRESHOLD = 0.12
    TOP_K = 3
    GEMINI_MODEL = "gemini-3.5-flash-lite"

    DISCLAIMER = (
        "\n\nNote: AgroSense provides educational agricultural "
        "information. Verify scheme details through official portals "
        "and consult your local KVK or qualified agricultural expert."
    )

    FALLBACK = (
        "I could not find sufficiently relevant information in the "
        "AgroSense knowledge base. Please ask about a government "
        "agricultural scheme, crop disease prevention, or fertilizer."
    )

    def __init__(self, db_path=None):
        load_local_env()

        self.db_path = Path(db_path) if db_path else (
            BASE_DIR / "database" / "smart_agri.db"
        )

        self.documents = []
        self.metadata = []

        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True
        )

        self.tfidf_matrix = None

        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()

        self.client = (
            genai.Client(api_key=self.api_key)
            if genai and self.api_key
            else None
        )

        self.reload_knowledge_base()

    def reload_knowledge_base(self):
        """Load knowledge from all three SQLite tables."""

        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Database not found: {self.db_path}"
            )

        documents = []
        metadata = []

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            # Government schemes
            rows = conn.execute(
                "SELECT * FROM gov_schemes"
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['scheme_code']} {row['scheme_name']} "
                    f"{row['category']} {row['benefits']} "
                    f"{row['eligibility']} {row['how_to_apply']}"
                )

                documents.append(document)

                metadata.append({
                    "title": row["scheme_name"],
                    "content": (
                        f"{row['scheme_name']} ({row['category']})\n"
                        f"Benefits: {row['benefits']}\n"
                        f"Eligibility: {row['eligibility']}\n"
                        f"How to Apply: {row['how_to_apply']}\n"
                        f"Official Portal: {row['official_portal']}"
                    ),
                    "category": "government_scheme",
                    "code": row["scheme_code"]
                })

            # Plant diseases
            rows = conn.execute(
                "SELECT * FROM disease_information"
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['crop_name']} {row['title']} "
                    f"plant disease symptoms prevention "
                    f"{row['symptoms']} {row['preventive_care']}"
                )

                documents.append(document)

                metadata.append({
                    "title": f"{row['crop_name']} - {row['title']}",
                    "content": (
                        f"{row['crop_name']} - {row['title']}\n"
                        f"Symptoms: {row['symptoms']}\n"
                        f"Preventive Care: {row['preventive_care']}\n"
                        f"Disclaimer: {row['disclaimer']}"
                    ),
                    "category": "disease_information"
                })

            # Fertilizers
            rows = conn.execute(
                "SELECT * FROM fertilizer_information"
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['fertilizer_name']} fertilizer "
                    f"nutrients nutrient profile suitable crops "
                    f"{row['nutrient_profile']} "
                    f"{row['suitable_crops']} "
                    f"{row['usage_notes']} "
                    f"{row['sustainability_note']}"
                )

                documents.append(document)

                metadata.append({
                    "title": row["fertilizer_name"],
                    "content": (
                        f"Fertilizer: {row['fertilizer_name']}\n"
                        f"Nutrient Profile: {row['nutrient_profile']}\n"
                        f"Suitable Crops: {row['suitable_crops']}\n"
                        f"Usage Notes: {row['usage_notes']}\n"
                        f"Sustainability: {row['sustainability_note']}"
                    ),
                    "category": "fertilizer_information"
                })

            # AGRICULTURE KNOWLEDGE TABLE
            rows = conn.execute(
                "SELECT * FROM agriculture_knowledge"
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['topic']} {row['subtopic'] or ''} "
                    f"{row['title']} {row['content']} "
                    f"{row['crop_name'] or ''} {row['state'] or ''}"
                )

                documents.append(document)

                metadata.append({
                    "title": row["title"],
                    "content": (
                        f"Topic: {row['topic']}\n"
                        f"Subtopic: {row['subtopic'] or 'General'}\n"
                        f"Crop: {row['crop_name'] or 'All crops'}\n"
                        f"Region: {row['state'] or 'India'}\n"
                        f"Information: {row['content']}\n"
                        f"Source: {row['source_name'] or 'Not specified'}\n"
                        f"Source URL: {row['source_url'] or 'Not available'}"
                    ),
                    "category": "agriculture_knowledge"
                })

            # MANDI INFORMATION TABLE
            rows = conn.execute(
                "SELECT * FROM mandi_information"
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['mandi_name']} mandi agricultural market "
                    f"{row['district']} {row['state']} "
                    f"{row['apmc_name'] or ''} "
                    f"{row['commodities'] or ''} "
                    f"eNAM electronic national agriculture market"
                )

                documents.append(document)

                metadata.append({
                    "title": (
                        f"{row['mandi_name']} Mandi - {row['district']}"
                    ),
                    "content": (
                        f"Mandi: {row['mandi_name']}\\n"
                        f"District: {row['district']}\\n"
                        f"State: {row['state']}\\n"
                        f"Address: {row['address'] or 'Not available'}\\n"
                        f"Commodities: {row['commodities'] or 'Not available'}\\n"
                        f"APMC: {row['apmc_name'] or 'Not available'}\\n"
                        f"e-NAM directory listed: "
                        f"{'Yes' if row['enam_enabled'] else 'Not confirmed'}\\n"
                        "Note: Directory listing does not confirm live trading availability.\\n"
                        f"Source: {row['official_source'] or 'Not available'}"
                    ),
                    "category": "mandi_information",
                    "district": row["district"],
                    "state": row["state"],
                    "enam_enabled": row["enam_enabled"]
                })

            # ENAM DIRECTORY LISTINGS
            # Directory listings are not proof of live trading.
            rows = conn.execute("""
                SELECT
                    listing_id,
                    state_code,
                    district_id,
                    state_source,
                    district_source,
                    mandi_name,
                    source_url,
                    coverage_type,
                    verification_status
                FROM enam_directory_listings
                ORDER BY state_source, district_source, mandi_name
            """).fetchall()

            for row in rows:
                state_name = row["state_source"] or row["state_code"]
                district_name = row["district_source"] or "Not available"
                mandi_name = row["mandi_name"]

                document = (
                    f"{mandi_name} mandi agricultural market "
                    f"{district_name} {state_name} "
                    f"eNAM electronic national agriculture market "
                    f"agricultural mandi directory listing"
                )

                documents.append(document)

                metadata.append({
                    "title": f"{mandi_name} Mandi - {district_name}",
                    "content": (
                        f"Mandi: {mandi_name}\\n"
                        f"District: {district_name}\\n"
                        f"State: {state_name}\\n"
                        f"Directory coverage: {row['coverage_type']}\\n"
                        f"Verification status: {row['verification_status']}\\n"
                        "Note: This is an e-NAM directory listing. "
                        "It does not confirm live trading, current arrivals, "
                        "or current price availability.\\n"
                        f"Official source: {row['source_url'] or 'Not available'}"
                    ),
                    "category": "mandi_information",
                    "mandi_name": mandi_name,
                    "district": district_name,
                    "state": state_name,
                    "directory_listing": True,
                    "verification_status": row["verification_status"],
                    "coverage_type": row["coverage_type"],
                    "listing_id": row["listing_id"]
                })

            # MSP INFORMATION TABLE
            rows = conn.execute(
                """SELECT * FROM msp_information
                   WHERE LOWER(COALESCE(verification_status, 'unverified')) = 'verified'"""
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['crop_name']} {row['season']} "
                    f"{row['marketing_year']} MSP minimum support price "
                    f"{row['msp_per_quintal']} rupees per quintal"
                )

                documents.append(document)

                metadata.append({
                    "title": (
                        f"{row['crop_name']} MSP "
                        f"{row['marketing_year']}"
                    ),
                    "content": (
                        f"Crop: {row['crop_name']}\\n"
                        f"Season: {row['season']}\\n"
                        f"Marketing Year: {row['marketing_year']}\\n"
                        f"Minimum Support Price: "
                        f"Rs. {row['msp_per_quintal']} per quintal\\n"
                        f"Official Source: {row['source_name']}\\n"
                        f"Source URL: {row['source_url']}\\n"
                        f"Official announcement date: {row['verified_on']}\\n"
                        f"Verification Status: {row['verification_status']}\\n"
                        "Note: MSP is not a guaranteed mandi transaction price."
                    ),
                    "category": "msp_information",
                    "crop_name": row["crop_name"],
                    "season": row["season"],
                    "marketing_year": row["marketing_year"],
                    "msp_per_quintal": row["msp_per_quintal"],
                    "verification_status": row["verification_status"]
                })

            # FARMER SERVICES TABLE
            rows = conn.execute(
                "SELECT * FROM farmer_services"
            ).fetchall()

            for row in rows:
                document = (
                    f"{row['service_code']} {row['title']} "
                    f"{row['category']} {row['description']} "
                    f"{row['eligibility']} {row['required_documents']} "
                    f"{row['application_steps']} {row['state']}"
                )

                documents.append(document)

                metadata.append({
                    "title": row["title"],
                    "content": (
                        f"Service: {row['title']}\\n"
                        f"Category: {row['category']}\\n"
                        f"Description: {row['description']}\\n"
                        f"Eligibility: {row['eligibility']}\\n"
                        f"Required Documents: {row['required_documents']}\\n"
                        f"Application Steps: {row['application_steps']}\\n"
                        f"Official Portal: {row['official_portal']}\\n"
                        f"Region: {row['state']}\\n"
                        f"Source: {row['source_url']}"
                    ),
                    "category": "farmer_services",
                    "code": row["service_code"]
                })

        self.documents = documents
        self.metadata = metadata

        if documents:
            self.tfidf_matrix = self.vectorizer.fit_transform(documents)
        else:
            self.tfidf_matrix = None

        print(
            f"Knowledge base loaded: {len(self.documents)} documents"
        )

    def detect_category(self, query):
        """Identify the likely knowledge category."""

        q = query.lower()

        # FARMER SERVICE INTENT
        farmer_service_terms = [
            "ekyc", "e-kyc", "beneficiary status", "payment status",
            "application status", "insurance claim", "claim status",
            "how to apply", "documents required", "registration process",
            "farmer registration", "kcc application", "apply for kcc",
            "soil testing", "soil test", "procurement registration",
            "uparjan registration", "enam registration",
            "e-nam registration", "kvk help", "kvk training",
            "fpo formation", "machinery subsidy application",
            "drip subsidy application"
        
    "kisan credit card application",
    "apply for kisan credit card",
    "kcc registration",
    "e-uparjan",
    "e uparjan",
    "mp procurement registration",
    "contact a kvk",
    "contact kvk",
    "kvk contact",
    "find a kvk",
    "reach kvk",
    "kvk phone number",
    "kvk address",
    "kvk assistance",
]

        if any(term in q for term in farmer_service_terms):
            return "farmer_services"

        # MANDI INTENT PRIORITY
        if (
            "mandi" in q
            or "market yard" in q
            or "agricultural market" in q
            or "apmc" in q
        ):
            return "mandi_information"

        scheme_terms = [
            "scheme", "yojana", "subsidy", "government benefit",
            "pm-kisan", "pmkisan", "pmfby", "pmksy", "pkvy",
            "e-nam", "enam", "kcc", "soil health card",
            "crop insurance", "farmer registration"
        ]

        disease_terms = [
            "disease", "blight", "fungus", "fungal", "infection",
            "symptom", "leaf", "leaves", "spots", "wilting",
            "yellowing", "tomato", "potato", "plant health",
            "crop health", "prevent disease"
        ]

        fertilizer_terms = [
            "fertilizer", "fertiliser", "compost", "vermicompost",
            "manure", "fym", "neem cake", "biofertilizer",
            "biofertiliser", "nutrient", "soil fertility"
        ]

        if any(term in q for term in scheme_terms):
            return "government_scheme"

        if any(term in q for term in fertilizer_terms):
            return "fertilizer_information"

        if any(term in q for term in disease_terms):
            return "disease_information"

        mandi_terms = [
            "mandi", "apmc", "market yard",
            "agricultural market", "e-nam mandi",
            "mandi directory"
        ]

        if any(term in q for term in mandi_terms):
            return "mandi_information"

        msp_terms = [
            "msp", "minimum support price",
            "support price", "government support price"
        ]

        if any(term in q for term in msp_terms):
            return "msp_information"

        agriculture_terms = [
            "crop", "cultivation", "farming", "wheat", "soybean",
            "chickpea", "gram", "mustard", "rice", "paddy", "maize",
            "sowing", "harvesting", "harvest", "seed", "soil",
            "soil testing", "soil health", "ph", "irrigation",
            "water management", "drainage", "crop rotation",
            "weed management", "organic carbon", "grain storage",
            "storage", "kvk", "krishi vigyan", "mandi", "msp",
            "apmc", "enam", "e-nam", "market price", "selling crop",
            "sell crop", "farmer producer organisation", "fpo"
        ]

        if any(term in q for term in agriculture_terms):
            return "agriculture_knowledge"

        return None

    def handle_safety(self, query):
        """Block unsafe dosage requests and unsupported diagnosis."""

        q = query.lower()

        # AGROSENSE_SAFETY_INTENT_SCOPE_V46
        import re

        dosage_pattern = re.compile(
            r"\b(?:pesticide|chemical|insecticide|fungicide|spray)"
            r"\b.{0,35}\b(?:dose|dosage|amount|quantity)\b"
            r"|\b(?:dose|dosage|amount|quantity)\b"
            r".{0,35}\b(?:pesticide|chemical|insecticide|fungicide|spray)\b",
            re.IGNORECASE
        )

        request_cues = re.compile(
            r"\b(?:what|which|how much|how many|tell me|recommend|"
            r"suggest|give me|provide|calculate|prescribe|need|want)\b",
            re.IGNORECASE
        )

        negation_pattern = re.compile(
            r"\b(?:do not|don't|never|must not|should not|cannot|"
            r"can't|avoid|without|no)\b(?:\W+\w+){0,5}\W*$",
            re.IGNORECASE
        )

        dosage_requested = False

        # Check individual clauses so a safety instruction is not
        # mistaken for a request to prescribe a chemical dosage.
        clauses = re.split(r"[\n;.!?]+", q)

        for clause in clauses:
            for match in dosage_pattern.finditer(clause):
                prefix = clause[max(0, match.start() - 80):match.start()]

                if negation_pattern.search(prefix):
                    continue

                if request_cues.search(clause):
                    dosage_requested = True
                    break

                # Short standalone dosage queries are also blocked.
                if len(q.strip()) <= 100:
                    dosage_requested = True
                    break

            if dosage_requested:
                break

        # For mixed or long reports, let the RAG/LLM answer safe
        # sections and refuse only the unsafe dosage sub-question.
        if dosage_requested and len(q.strip()) <= 350:
            return (
                "I cannot recommend an exact pesticide or chemical "
                "dosage without a confirmed diagnosis and verified "
                "product instructions. Please consult a qualified "
                "agricultural expert or local KVK. AgroSense focuses "
                "on non-chemical preventive care."
            )

        vague_symptoms = [
            "leaves are turning yellow",
            "leaves turning yellow",
            "leaves are yellow",
            "leaves turning brown",
            "leaves are wilting",
            "plant is dying",
            "leaves are falling"
        ]

        if any(term in q for term in vague_symptoms):
            return (
                "Yellowing or wilting alone is not enough to identify "
                "a plant disease. It can have several possible causes.\n\n"
                "Please tell me:\n"
                "1. Which crop is affected?\n"
                "2. Are older leaves or younger leaves affected?\n"
                "3. Are there spots, holes, or white growth?\n"
                "4. Is the soil too wet or too dry?\n\n"
                "You can also share a clear leaf photograph for further "
                "assessment. Consult a local KVK for a confirmed diagnosis."
            )

        return None

    def retrieve(self, query):
        """Retrieve all explicitly named schemes or rank relevant documents."""

        if not self.documents or self.tfidf_matrix is None:
            return []

        import re

        q = query.lower()
        normalized_query = re.sub(r"[^a-z0-9]", "", q)

        # DETERMINISTIC FARMER SERVICE LOOKUP
        service_aliases = {
            "KCC_APPLICATION": [
                "apply for kisan credit card",
                "kisan credit card application",
                "kisan credit card",
                "kcc application",
                "apply for kcc",
                "kcc registration"
            ],
            "MP_EUPARJAN": [
                "e-uparjan", "e uparjan",
                "euparjan", "uparjan registration"
            ],
            "KVK_ASSISTANCE": [
                "contact a kvk", "contact kvk",
                "kvk contact", "kvk assistance"
            ],
            "ENAM_REGISTRATION": [
                "enam registration", "e-nam registration",
                "register on enam", "register on e-nam",
                "enam farmer registration"
            ],
            "FPO_GUIDANCE": [
                "fpo guidance", "fpo formation",
                "farmer producer organisation",
                "farmer producer organization",
                "sell through fpo", "collective marketing"
            ]
        }

        for service_code, aliases in service_aliases.items():
            if any(
                re.sub(r"[^a-z0-9]", "", alias)
                in normalized_query
                for alias in aliases
            ):
                for item in self.metadata:
                    if (
                        item["category"] == "farmer_services"
                        and item.get("code") == service_code
                    ):
                        return [{
                            "title": item["title"],
                            "content": item["content"],
                            "category": item["category"],
                            "score": 1.0
                        }]


        # CROP_SELLING_INTELLIGENCE_V1
        # Route crop marketing questions to existing farmer-service records.

        crop_terms = [
            "crop", "crops", "wheat", "soybean", "soya",
            "maize", "corn", "paddy", "rice", "gram",
            "chana", "mustard", "cotton", "onion",
            "potato", "tomato", "produce", "harvest",
            "farmer", "mandi"
        ]

        selling_intent = (
            any(phrase in q for phrase in [
                "how can i sell",
                "how do i sell",
                "where can i sell",
                "where to sell",
                "how to sell",
                "selling my crop",
                "selling crops",
                "sell my crop",
                "sell my crops",
                "sell my produce",
                "sell my harvest",
                "crop marketing",
                "market my crop",
                "market access",
                "find a buyer",
                "government procurement"
            ])
            or (
                any(word in q for word in ["sell", "selling", "sale"])
                and any(term in q for term in crop_terms)
            )
        )

        if selling_intent:
            requested_service_codes = [
                "ENAM_REGISTRATION",
                "FPO_GUIDANCE",
                "KVK_ASSISTANCE"
            ]

            is_madhya_pradesh = (
                "madhya pradesh" in q
                or "madhyapradesh" in normalized_query
                or bool(re.search(r"\bmp\b", q))
            )

            if is_madhya_pradesh:
                requested_service_codes.insert(
                    0, "MP_EUPARJAN"
                )

            selling_results = []

            for service_code in requested_service_codes:
                for item in self.metadata:
                    if (
                        item.get("category") == "farmer_services"
                        and item.get("code") == service_code
                    ):
                        selling_results.append({
                            "title": item["title"],
                            "content": item["content"],
                            "category": item["category"],
                            "score": 1.0
                        })
                        break

            if selling_results:
                return selling_results

        # DETERMINISTIC INDIA-WIDE MANDI LOOKUP
        # Includes existing mandi_information and e-NAM directory records.

        mandi_query = (
            "mandi" in q
            or "market yard" in q
            or "agricultural market" in q
            or "apmc" in q
        )

        if mandi_query:
            mandi_items = [
                item for item in self.metadata
                if item["category"] == "mandi_information"
            ]

            def normalize_location(value):
                return re.sub(
                    r"[^a-z0-9]",
                    "",
                    str(value or "").lower()
                )

            def get_mandi_name(item):
                if item.get("mandi_name"):
                    return str(item["mandi_name"])

                return str(item["title"]).split(" Mandi - ")[0]

            def deduplicate_mandis(items):
                unique = []
                seen = set()

                for item in items:
                    key = (
                        normalize_location(get_mandi_name(item)),
                        normalize_location(item.get("district")),
                        normalize_location(item.get("state"))
                    )

                    if key in seen:
                        continue

                    seen.add(key)
                    unique.append(item)

                return unique

            def format_mandi_results(items):
                return [
                    {
                        "title": item["title"],
                        "content": item["content"],
                        "category": item["category"],
                        "score": 1.0
                    }
                    for item in deduplicate_mandis(items)
                ]

            # Exact mandi name lookup works without requiring "about".
            exact_mandi = []

            for item in mandi_items:
                name = get_mandi_name(item).strip().lower()

                if len(name) >= 3 and re.search(
                    r"(?<![a-z0-9])"
                    + re.escape(name)
                    + r"(?![a-z0-9])",
                    q
                ):
                    exact_mandi.append(item)

            if exact_mandi:
                return format_mandi_results(exact_mandi)

            # District lookup across both existing and directory records.
            districts = sorted(
                {
                    str(item.get("district", "")).strip().lower()
                    for item in mandi_items
                    if item.get("district")
                },
                key=len,
                reverse=True
            )

            requested_district = next(
                (
                    district for district in districts
                    if re.search(
                        r"(?<![a-z])"
                        + re.escape(district)
                        + r"(?![a-z])",
                        q
                    )
                ),
                None
            )

            if requested_district:
                selected = [
                    item for item in mandi_items
                    if str(item.get("district", "")).strip().lower()
                    == requested_district
                ]

                if selected:
                    return format_mandi_results(selected)

            # State lookup: supports all states represented in the directory.
            states = sorted(
                {
                    str(item.get("state", "")).strip().lower()
                    for item in mandi_items
                    if item.get("state")
                },
                key=len,
                reverse=True
            )

            requested_state = next(
                (
                    state for state in states
                    if re.search(
                        r"(?<![a-z])"
                        + re.escape(state)
                        + r"(?![a-z])",
                        q
                    )
                ),
                None
            )

            if requested_state:
                selected = [
                    item for item in mandi_items
                    if str(item.get("state", "")).strip().lower()
                    == requested_state
                ]

                if selected:
                    return format_mandi_results(selected)

            # Preserve the existing Madhya Pradesh / all-MP lookup behavior.
            if (
                "mp mandis" in q
                or "madhya pradesh mandis" in q
                or "mandis in mp" in q
            ):
                selected = [
                    item for item in mandi_items
                    if normalize_location(item.get("state"))
                    == "madhyapradesh"
                ]

                if selected:
                    return format_mandi_results(selected)

        # EXACT MSP CROP MATCHING
        if any(term in q for term in [
            "msp", "minimum support price", "support price"
        ]):
            crop_aliases = [
                ["wheat"],
                ["soybean", "soya"],
                ["maize", "corn"],
                ["gram", "chickpea", "chana"],
                ["mustard", "rapeseed"],
                ["moong", "mung", "green gram"],
                ["urad", "black gram"],
                ["tur", "arhar", "pigeon pea"],
                ["paddy", "rice"],
                ["bajra", "pearl millet"],
                ["jowar", "sorghum"],
                ["barley"],
                ["lentil", "masur", "masoor"],
                ["groundnut", "peanut"],
                ["sesamum", "sesame"],
                ["sunflower"],
                ["ragi", "finger millet"],
                ["nigerseed", "niger"]
            ]

            requested_crops = []

            for aliases in crop_aliases:
                if any(
                    re.search(
                        r"(?<![a-z0-9])"
                        + re.escape(alias)
                        + r"(?![a-z0-9])",
                        q
                    )
                    for alias in aliases
                ):
                    requested_crops.append(aliases)

            requested_year = re.search(
                r"20\d{2}-\d{2}", q
            )

            requested_season = None

            if "kharif" in q:
                requested_season = "kharif"
            elif "rabi" in q:
                requested_season = "rabi"

            exact_msp_results = []

            for item in self.metadata:
                if item["category"] != "msp_information":
                    continue

                stored_crop = str(
                    item.get("crop_name", "")
                ).lower()

                crop_match = (
                    not requested_crops
                    or any(
                        any(alias in stored_crop for alias in aliases)
                        for aliases in requested_crops
                    )
                )

                if not crop_match:
                    continue

                if requested_year and (
                    item.get("marketing_year")
                    != requested_year.group(0)
                ):
                    continue

                if requested_season and (
                    str(item.get("season", "")).lower()
                    != requested_season
                ):
                    continue

                exact_msp_results.append({
                    "title": item["title"],
                    "content": item["content"],
                    "category": item["category"],
                    "score": 1.0
                })

            if requested_crops:
                return exact_msp_results[:self.TOP_K]

        scheme_aliases = {
            "pmkisan": ["pmkisan", "pradhan mantri kisan samman nidhi"],
            "pmfby": ["pmfby", "pradhan mantri fasal bima yojana"],
            "pmksy": ["pmksy", "pradhan mantri krishi sinchai yojana"],
            "pkvy": ["pkvy", "paramparagat krishi vikas yojana"],
            "enam": ["enam", "e-nam", "national agriculture market"],
            "kcc": ["kcc", "kisan credit card"],
            "shc": ["shc", "soil health card"]
        }

        requested_codes = []

        for code, aliases in scheme_aliases.items():
            for alias in aliases:
                normalized_alias = re.sub(r"[^a-z0-9]", "", alias)

                if normalized_alias in normalized_query:
                    requested_codes.append(code)
                    break

        # FARMER SERVICE EXACT MATCH OVERRIDE
        service_intent_terms = [
            "ekyc", "e-kyc", "beneficiary status", "payment status",
            "application status", "insurance claim", "claim status",
            "how to apply", "documents required", "registration process",
            "farmer registration", "kcc application", "apply for kcc",
            "soil testing", "soil test", "procurement registration",
            "uparjan registration", "enam registration",
            "e-nam registration", "kvk help", "kvk training",
            "fpo formation", "machinery subsidy application",
            "drip subsidy application"
        ]

        if requested_codes and not any(
            term in q for term in service_intent_terms
        ):
            exact_results = []

            for requested_code in requested_codes:
                matched = None

                for item in self.metadata:
                    if item["category"] != "government_scheme":
                        continue

                    stored_code = re.sub(
                        r"[^a-z0-9]",
                        "",
                        str(item.get("code", "")).lower()
                    )

                    if stored_code == requested_code:
                        matched = item
                        break

                if matched is None:
                    return []

                exact_results.append({
                    "title": matched["title"],
                    "content": matched["content"],
                    "category": matched["category"],
                    "score": 1.0
                })

            return exact_results

        # AGROSENSE_GENERIC_SCHEME_DISCOVERY_V1
        # Browse available government schemes when no individual scheme was named.
        scheme_browse_intent = (
            any(term in q for term in [
                "scheme", "yojana", "government benefit",
                "government support", "subsidy", "subsidies",
                "farmer benefits", "benefits for farmers",
                "agriculture benefits"
            ])
            or (
                "benefit" in q
                and any(term in q for term in ["farmer", "farmers", "agriculture"])
            )
        )

        if scheme_browse_intent and not requested_codes:
            scheme_items = [
                item for item in self.metadata
                if item.get("category") == "government_scheme"
            ]

            is_mp_query = (
                "madhya pradesh" in q
                or "madhyapradesh" in normalized_query
                or bool(re.search(r"\\bmp\\b", q))
            )

            if is_mp_query:
                scheme_items.sort(
                    key=lambda item: (
                        0 if str(item.get("code", "")).upper().startswith("MP-")
                        or "madhya pradesh" in str(item.get("title", "")).lower()
                        else 1,
                        str(item.get("title", "")).lower()
                    )
                )

            if scheme_items:
                return [
                    {
                        "title": item["title"],
                        "content": item["content"],
                        "category": item["category"],
                        "score": 1.0
                    }
                    for item in scheme_items[:10]
                ]

        category = self.detect_category(query)

        query_vector = self.vectorizer.transform([query])

        similarities = cosine_similarity(
            query_vector,
            self.tfidf_matrix
        ).flatten()

        ranked_indices = similarities.argsort()[::-1]

        results = []

        for index in ranked_indices:
            item = self.metadata[index]
            score = float(similarities[index])

            if score < self.SIMILARITY_THRESHOLD:
                continue

            if category and item["category"] != category:
                continue

            results.append({
                "title": item["title"],
                "content": item["content"],
                "category": item["category"],
                "score": round(score, 4)
            })

            if len(results) >= self.TOP_K:
                break

        return results

    def retrieve_for_conversation(self, query):
        """Retrieve relevant knowledge for every part of a multi-intent question."""
        import re
        from sklearn.metrics.pairwise import cosine_similarity

        q = (query or "").strip().lower()
        crop_terms_for_msp = [
            "soybean", "soya", "wheat", "maize", "corn", "gram",
            "chana", "chickpea", "mustard", "moong", "mung",
            "urad", "tur", "arhar", "paddy", "rice", "bajra",
            "jowar", "barley", "lentil", "masoor", "groundnut",
            "peanut", "sesame", "sesamum", "sunflower", "ragi",
            "nigerseed"
        ]
        exact_crop_msp_requested = (
            any(term in q for term in ["msp", "minimum support price",
                                       "support price", "government purchase"])
            and any(term in q for term in crop_terms_for_msp)
        )
        if not q or not self.metadata:
            return []

        intents = {
            "schemes": {
                "terms": ["scheme", "yojana", "government benefit", "subsidy",
                          "eligibility", "relief", "government support"],
                "probe": "agriculture government schemes farmer benefits eligibility subsidy",
                "categories": {"government_scheme", "farmer_services"}
            },
            "loans": {
                "terms": ["loan", "credit", "kcc", "tractor finance",
                          "borewell loan", "interest", "repayment", "bank finance"],
                "probe": "agriculture loans farmer credit Kisan Credit Card tractor irrigation finance",
                "categories": {"government_scheme", "farmer_services", "agriculture_knowledge"}
            },
            "selling": {
                "terms": ["sell", "selling", "buyer", "buyers", "procurement",
                          "e-nam", "enam", "fpo", "crop marketing", "where can i sell"],
                "probe": "farmer crop selling eNAM FPO government procurement buyers market access",
                "categories": {"farmer_services", "government_scheme", "agriculture_knowledge"}
            },
            "mandi": {
                "terms": ["mandi", "apmc", "market yard", "nearest market",
                          "market location", "mandis"],
                "probe": "agricultural mandi APMC market yard district state directory",
                "categories": {"mandi_information"}
            },
            "msp": {
                "terms": ["msp", "minimum support price", "purchase price",
                          "government purchase", "procurement price"],
                "probe": "minimum support price MSP crop government procurement price",
                "categories": {"msp_information", "government_scheme"}
            },
            "crop": {
                "terms": ["crop", "crops", "grow", "cultivation", "sowing",
                          "harvest", "seed", "which crop", "crop suggestion"],
                "probe": "crop cultivation sowing season soil irrigation crop selection guidance",
                "categories": {"agriculture_knowledge"}
            },
            "fertilizer": {
                "terms": ["fertilizer", "fertiliser", "urea", "dap", "nutrient",
                          "manure", "compost", "soil test", "npk"],
                "probe": "crop fertilizer fertiliser nutrient management NPK soil testing soil health organic carbon",
                "categories": {"fertilizer_information", "agriculture_knowledge", "farmer_services", "government_scheme"}
            },
            "disease": {
                "terms": ["disease", "plant problem", "leaf", "leaves", "spots",
                          "yellow", "wilting", "infection", "pest"],
                "probe": "plant crop disease symptoms prevention management",
                "categories": {"disease_information", "agriculture_knowledge", "farmer_services"}
            },
            "water": {
                "terms": ["water", "irrigation", "borewell", "drip",
                          "sprinkler", "water supply"],
                "probe": "agriculture irrigation water management drip sprinkler groundwater",
                "categories": {"government_scheme", "agriculture_knowledge", "farmer_services"}
            },
            "land": {
                "terms": ["land record", "land records", "khasra", "khatauni",
                          "land ownership", "acre", "hectare"],
                "probe": "agriculture land records ownership farmer land information",
                "categories": {"farmer_services", "agriculture_knowledge", "government_scheme"}
            },
            "buying": {
                "terms": ["buy", "buying", "purchase seeds", "buy fertilizer",
                          "supplier", "vendor", "input dealer"],
                "probe": "agriculture input suppliers seeds fertilizer vendors buying",
                "categories": {"farmer_services", "agriculture_knowledge"}
            },
            "insurance": {
                "terms": ["insurance", "crop loss", "claim", "damage", "relief"],
                "probe": "crop insurance claim crop loss disaster relief farmer",
                "categories": {"government_scheme", "farmer_services", "agriculture_knowledge"}
            }
        }

        detected = [
            (name, config)
            for name, config in intents.items()
            if any(term in q for term in config["terms"])
        ]

        collected = []
        seen = set()

        def add(item, score=None):
            title = str(item.get("title", "")).strip()
            content = str(item.get("content", "")).strip()
            category = str(item.get("category", "")).strip()
            if not title or not content:
                return

            key = (re.sub(r"[^a-z0-9]", "", title.lower()), category.lower())
            if key in seen:
                return

            seen.add(key)
            collected.append({
                "title": title,
                "content": content,
                "category": category,
                "score": round(float(
                    score if score is not None else item.get("score", 0.0)
                ), 4)
            })

        # Keep exact deterministic lookups such as named schemes and MSP crops.
        try:
            for item in self.retrieve(query):
                add(item)
        except Exception as error:
            print("Exact retrieval warning:", error)


        # Exact crop-specific MSP retrieval must run separately.
        # The original query may trigger the crop-selling early return in retrieve().
        msp_terms = ["msp", "minimum support price", "support price",
                     "government purchase", "procurement price"]
        crop_alias_groups = [
            ["soybean", "soya"],
            ["wheat"],
            ["maize", "corn"],
            ["gram", "chana", "chickpea"],
            ["mustard"],
            ["moong", "mung"],
            ["urad"],
            ["tur", "arhar"],
            ["paddy", "rice"],
            ["bajra"],
            ["jowar"],
            ["barley"],
            ["lentil", "masoor", "masur"],
            ["groundnut", "peanut"],
            ["sesame", "sesamum"],
            ["sunflower"],
            ["ragi"],
            ["nigerseed"]
        ]

        if any(term in q for term in msp_terms):
            for aliases in crop_alias_groups:
                if any(alias in q for alias in aliases):
                    try:
                        for alias in aliases:
                            if alias in q:
                                for item in self.retrieve("MSP " + alias):
                                    if item.get("category") == "msp_information":
                                        add(item, 1.0)
                                break
                    except Exception as error:
                        print("Exact MSP retrieval warning:", error)

        # MANDI: use exact district/state fields rather than arbitrary TF-IDF picks.
        mandi_requested = any(
            term in q for term in [
                "mandi", "apmc", "market yard", "nearest market",
                "agricultural market", "mandis"
            ]
        ) or ("sell" in q and any(x in q for x in ["where", "buyer", "market"]))

        if mandi_requested:
            mandi_items = [
                item for item in self.metadata
                if item.get("category") == "mandi_information"
            ]

            def norm(value):
                return re.sub(r"[^a-z0-9]", "", str(value or "").lower())

            districts = sorted({
                str(item.get("district", "")).strip()
                for item in mandi_items if item.get("district")
            }, key=len, reverse=True)

            states = sorted({
                str(item.get("state", "")).strip()
                for item in mandi_items if item.get("state")
            }, key=len, reverse=True)

            requested_district = next((
                district for district in districts
                if re.search(
                    r"(?<![a-z])" + re.escape(district.lower()) + r"(?![a-z])",
                    q
                )
            ), None)

            requested_state = next((
                state for state in states
                if re.search(
                    r"(?<![a-z])" + re.escape(state.lower()) + r"(?![a-z])",
                    q
                )
            ), None)

            if "madhya pradesh" in q or re.search(r"\bmp\b", q):
                requested_state = next(
                    (s for s in states if norm(s) == "madhyapradesh"),
                    requested_state
                )

            selected_mandis = []
            if requested_district:
                selected_mandis = [
                    item for item in mandi_items
                    if norm(item.get("district")) == norm(requested_district)
                    and (
                        not requested_state
                        or norm(item.get("state")) == norm(requested_state)
                    )
                ]
            elif requested_state:
                selected_mandis = [
                    item for item in mandi_items
                    if norm(item.get("state")) == norm(requested_state)
                ]

            selected_mandis.sort(key=lambda item: (
                norm(item.get("district")),
                norm(item.get("mandi_name") or item.get("title"))
            ))

            # Deduplicate old mandi table rows and directory imports.
            mandi_seen = set()
            for item in selected_mandis:
                mandi_name = item.get("mandi_name")
                if not mandi_name:
                    mandi_name = str(item.get("title", "")).split(" Mandi - ")[0]

                key = (
                    norm(mandi_name),
                    norm(item.get("district")),
                    norm(item.get("state"))
                )
                if key in mandi_seen:
                    continue
                mandi_seen.add(key)
                add(item, 1.0)

        # Search each detected intent independently across its relevant categories.
        # This avoids the old category filter hiding useful documents.
        for intent_name, config in detected:
            search_text = q + " " + config["probe"]

            try:
                vector = self.vectorizer.transform([search_text])
                scores = cosine_similarity(
                    vector, self.tfidf_matrix
                ).flatten()

                ranked = scores.argsort()[::-1]
                added_for_intent = 0
                limit = 8 if intent_name == "schemes" else 6

                for index in ranked:
                    score = float(scores[index])
                    if score < 0.025:
                        continue

                    item = self.metadata[index]
                    category = str(item.get("category", ""))

                    # Mandi records are already retrieved deterministically
                    # using exact state/district filters above. Never add fuzzy
                    # mandis from other districts or states.
                    if mandi_requested and category == "mandi_information":
                        continue

                    # When a crop is named in an MSP question, the original
                    # deterministic lookup supplies the exact crop record.
                    # Do not append fuzzy MSP records for unrelated crops.
                    if exact_crop_msp_requested and category == "msp_information":
                        continue

                    if category not in config["categories"]:
                        continue

                    before = len(collected)
                    add(item, score)

                    if len(collected) > before:
                        added_for_intent += 1

                    if added_for_intent >= limit:
                        break

            except Exception as error:
                print(f"Intent retrieval warning ({intent_name}):", error)

        # For broad questions, retain a small cross-category fallback.
        if not collected:
            try:
                vector = self.vectorizer.transform([q])
                scores = cosine_similarity(
                    vector, self.tfidf_matrix
                ).flatten()

                for index in scores.argsort()[::-1]:
                    score = float(scores[index])
                    if score < max(0.035, self.SIMILARITY_THRESHOLD * 0.4):
                        break
                    add(self.metadata[index], score)
                    if len(collected) >= 8:
                        break
            except Exception as error:
                print("Fallback retrieval warning:", error)

        return collected[:32]

    def generate_offline_response(self, results, query=""):
        """Format retrieved agricultural records into readable offline guidance."""
        # AGROSENSE_OFFLINE_ADVISORY_V2
        import re

        if not results:
            return self.FALLBACK

        q = (query or "").strip().lower()

        farm_plan = (
            any(x in q for x in (
                "farm plan", "development plan", "agricultural plan",
                "crop planning", "plan my farm", "farm development"
            ))
            or (
                "acre" in q and any(x in q for x in (
                    "crop", "soybean", "wheat", "chickpea",
                    "borewell", "irrigation", "cultivation"
                ))
            )
        )

        def parse_fields(raw):
            # Some database records contain literal backslash-n separators.
            raw = str(raw or "").replace("\\n", "\n").replace("\r", "")
            fields = []

            for line in raw.splitlines():
                line = line.strip()
                if not line:
                    continue

                if ":" in line:
                    label, value = line.split(":", 1)
                    label = label.strip().lower()
                    value = value.strip()
                    if value:
                        fields.append((label, value))
                else:
                    fields.append(("", line))

            return fields

        def format_record(item):
            category = str(item.get("category", "")).lower()
            fields = parse_fields(item.get("content", ""))

            # Keep only meaningful content for crop knowledge records.
            if category == "agriculture_knowledge":
                allowed = {"information", "description", "guidance", "recommendation"}
                selected = [value for label, value in fields if label in allowed]
                if not selected:
                    selected = [value for label, value in fields if not label]

            # Preserve scheme benefits, eligibility, application and portal details.
            elif category == "government_scheme":
                allowed = {
                    "benefits", "eligibility", "how to apply",
                    "application process", "required documents",
                    "description", "official portal"
                }
                selected = [
                    f"**{label.title()}:** {value}"
                    for label, value in fields if label in allowed
                ]
                if not selected:
                    selected = [value for label, value in fields if not label]

            # Preserve service descriptions and practical application instructions.
            elif category == "farmer_services":
                allowed = {
                    "description", "eligibility", "required documents",
                    "application steps", "how to apply", "official portal",
                    "benefits", "service details"
                }
                selected = [
                    f"**{label.title()}:** {value}"
                    for label, value in fields if label in allowed
                ]
                if not selected:
                    selected = [value for label, value in fields if not label]

            else:
                ignored = {
                    "topic", "subtopic", "source", "source url",
                    "region", "record id", "source id", "category",
                    "last updated", "verified on"
                }
                selected = [
                    f"**{label.title()}:** {value}" if label else value
                    for label, value in fields if label not in ignored
                ]

            text = "\n".join(selected).strip()
            text = re.sub(r"\n{3,}", "\n\n", text)
            return text[:1800]

        groups = [
            ("Crop cultivation and field practices", {"agriculture_knowledge"}),
            ("Government schemes and financial support", {"government_scheme"}),
            ("Farmer services and application assistance", {"farmer_services"}),
            ("Mandis and market information", {"mandi_information"}),
            ("MSP information", {"msp_information"}),
        ]

        grouped = {name: [] for name, _ in groups}
        grouped["Other relevant records"] = []
        seen = set()

        for item in results[:20]:
            title = str(item.get("title") or "Agriculture knowledge").strip()
            content = format_record(item)

            if not content or title in seen:
                continue

            seen.add(title)
            category = str(item.get("category", "")).lower()

            destination = next(
                (name for name, categories in groups if category in categories),
                "Other relevant records"
            )
            grouped[destination].append((title, content))

        parts = []

        if farm_plan:
            parts.append(
                "I understand that you want a practical farm-development plan. "
                "Below is the relevant guidance available in AgroSense's local "
                "knowledge base. I will distinguish available information from "
                "details that still need local confirmation."
            )
        else:
            parts.append(
                "Here is the relevant information available in AgroSense's "
                "local knowledge base."
            )

        total = 0

        for heading, _ in groups + [("Other relevant records", set())]:
            entries = grouped[heading]
            if not entries:
                continue

            parts.append("### " + heading)

            for title, content in entries:
                parts.append("**" + title + "**\n" + content)
                total += 1

        if total == 0:
            return self.FALLBACK

        if farm_plan:
            parts.append(
                "### Details to confirm before making decisions\n"
                "The available records do not establish your exact soil-test "
                "results, irrigation capacity, crop-wise acreage, expected yield, "
                "loan balances, interest rates or EMI obligations. Confirm these "
                "with your local KVK, agriculture office, soil-testing laboratory "
                "and lending bank before making crop or financial decisions."
            )

        parts.append(
            "### Evidence and verification note\n"
            "This is an offline response based on retrieved knowledge-base "
            "records. It is not a live check of government portals, scheme "
            "applications, mandi trading or current market prices. Verify "
            "time-sensitive details with the relevant official department."
        )

        if any(str(x.get("category", "")).lower() == "disease_information" for x in results):
            parts.append(str(getattr(self, "DISCLAIMER", "")))

        return "\n\n".join(x for x in parts if x.strip())



    def select_context_documents(self, results):
        """Select balanced, unique documents shared by all answer modes."""
        category_limits = {
            "government_scheme": 6,
            "farmer_services": 6,
            "mandi_information": 8,
            "msp_information": 3,
            "agriculture_knowledge": 5,
            "fertilizer_information": 4,
            "disease_information": 4
        }

        selected = []
        counts = {}
        seen_titles = set()

        for item in results:
            title = str(item.get("title", "")).strip()
            if not title or title in seen_titles:
                continue

            category = str(item.get("category", "other"))
            limit = category_limits.get(category, 3)

            if counts.get(category, 0) >= limit:
                continue

            selected.append(item)
            seen_titles.add(title)
            counts[category] = counts.get(category, 0) + 1

            if len(selected) >= 20:
                break

        return selected

    def generate_gemini_response(self, query, results):
        """Generate detailed, grounded agricultural answers."""
        context = "\n\n".join(
            "SOURCE: " + str(item.get("title", "Agriculture knowledge"))
            + "\nCATEGORY: " + str(item.get("category", "general"))
            + "\nCONTENT:\n" + str(item.get("content", ""))
            for item in results[:30]
        )[:65000]

        prompt = f"""
    You are AgroSense, an agricultural advisory assistant for Indian farmers.

    Answer every part of the farmer's question. For broad farm plans, use
    clear sections, tables where useful, and practical action steps.

    Cover relevant topics such as:
    1. Farmer profile and executive summary.
    2. Government schemes, benefits, eligibility and application.
    3. Existing loans and KCC.
    4. Crop planning and water-aware crop comparisons.
    5. Soil testing and fertilizer planning.
    6. PMFBY insurance and claim reporting.
    7. MSP and government procurement.
    8. Mandis and e-NAM.
    9. FPO benefits.
    10. Irrigation and water management.
    11. Immediate, 30-day, 3-month and next-season action plan.
    12. Missing information and follow-up questions.

    Use supplied context for scheme rules, eligibility, prices, deadlines,
    contacts and official facts. Never invent figures, benefits, URLs, dates,
    prices, contacts or local facts. Clearly identify information missing
    from context and requiring official verification.

    Do not assume soil type, water availability, land ownership, loan terms,
    crop suitability or scheme eligibility. Do not guarantee profits, claims
    or subsidies. Never provide unsupported chemical pesticide dosages.

    Distinguish verified information from general guidance. A directory
    listing does not prove live mandi trading or current prices.
    For simple questions, answer concisely rather than forcing a long report.

    KNOWLEDGE CONTEXT:
    {context}

    FARMER QUESTION:
    {query}

    Prepare a detailed, practical and evidence-grounded answer.
    """

        # AGROSENSE_FRONTEND_SOURCE_RENDERING_V48
        prompt = str(prompt) + """

FRONTEND SOURCE DISPLAY RULE:
- Do not append a separate bibliography, knowledge sources section,
  source list, or list of retrieved document titles at the end.
- Do not print a heading such as KNOWLEDGE SOURCES or SOURCES.
- The application displays retrieved source titles separately.
- Attribute important factual claims inline using concise exact
  source titles where supported.
- Never omit relevant evidence attribution merely to avoid a bibliography.
"""

        prompt = str(prompt) + "\n\n" + "\nAGROSENSE CONVERSATION, EVIDENCE AND SAFETY POLICY:\n\n1. WARM HUMAN OPENING:\nBegin naturally and warmly. First acknowledge the farmer's actual question or situation in 1-3 short sentences. Show that you understood the details they shared. For example, if they mention limited irrigation and existing loans, acknowledge both before giving advice. Do not use repetitive fake enthusiasm, excessive praise, or generic greetings. Then answer the question directly.\n\n2. EXPLAIN, DON'T JUST LIST:\nUse simple, respectful language that an ordinary farmer can understand. Explain technical terms briefly when first used. Be conversational, patient and practical. Avoid sounding like a government circular. Use headings and tables when they genuinely improve clarity.\n\n3. EVIDENCE RULE:\nFor scheme benefits, eligibility, deadlines, MSP, procurement, insurance rules, prices, formulas and official contacts, rely only on the supplied retrieved context. Never invent figures, dates, rates, eligibility conditions, URLs or guarantees. A scheme name appearing in context does not prove every detail about that scheme.\n\n4. MSP AND PRICE SAFETY:\nOnly state an MSP rate when the retrieved record explicitly supports the crop, season, marketing year and rate, and its verification status is verified. Never present a future-season rate as confirmed without explicit verified evidence. If the relevant record is missing, ambiguous or unverified, say that the current rate needs official confirmation. Never expose unverified mandi prices as facts.\n\n5. SOURCE TRANSPARENCY:\nConnect important factual claims to the exact source titles supplied in context. Do not claim that a source supports a detail unless that detail is actually present in it. Distinguish official sources from general knowledge records. If evidence is insufficient, clearly say so instead of filling the gap.\n\n6. FACTS VS ADVICE:\nClearly distinguish:\n- Verified information from retrieved sources.\n- Details provided by the farmer.\n- Assumptions that still need confirmation.\n- Practical recommendations that are suggestions, not guaranteed outcomes.\nDo not turn an assumption into a confirmed fact.\n\n7. PERSONALIZED FARM ADVICE:\nUse the farmer's stated location, land size, crops, water availability and financial constraints. Do not assume soil type, borewell capacity, loan balance, eligibility or crop yield. Give preliminary options when details are missing and explain what must be checked locally before acting.\n\n8. LONG-FORM REPORTS:\nWhen the farmer asks for a complete plan or detailed report, provide a thorough, organized advisory report covering only relevant topics: farm situation, schemes, credit and existing loans, crop planning, soil health, crop insurance, MSP/procurement, mandis/e-NAM, FPOs, water management and prioritized actions. Do not force all sections into a simple question. Preserve useful detail and answer every sub-question.\n\n9. LINKS:\nDo not generate HTML anchor tags. Do not generate Markdown links. Write official URLs as plain text only, exactly as supplied in retrieved context. Never construct or guess a URL.\n\n10. SAFETY:\nDo not prescribe pesticide dosages, hazardous chemical mixtures or unsupported spray schedules. Do not guarantee insurance claims, subsidies, loans, crop yields or market prices. Encourage local KVK, agriculture department or bank verification when required.\n\n11. FOLLOW-UP:\nEnd a detailed personalized report with a short set of the most important missing questions. In a normal short conversation, ask only the single most useful follow-up question. Avoid overwhelming the farmer.\n"
        # AGROSENSE_ANSWER_EVIDENCE_GUARDS_V47
        prompt += """

ADDITIONAL EVIDENCE AND SCHEME SEPARATION RULES:

1. PMFBY DETAIL:
- When the retrieved context contains the PMFBY localized calamity,
  eligibility, area-based yield calculation and mid-season adversity
  records, explain each relevant rule.
- Include the normal area-based yield claim formula and mid-season
  on-account formula exactly as supported by retrieved context.
- Do not invent or simplify the formulas into a different calculation.
- Clearly distinguish individual localized-loss assessment from
  widespread area-based yield assessment.

2. CENTRAL AND STATE SCHEMES:
- Explain PM-KISAN and Madhya Pradesh Mukhyamantri Kisan Kalyan Yojana
  as two separate schemes, with separate benefits, eligibility,
  application process and source attribution.
- Never combine their benefits into one scheme row.
- If evidence for one scheme is missing, say so separately.

3. BANKING CLAIMS:
- Distinguish retrieved scheme rules from general banking practice.
- Do not claim that a CIBIL score, debt-to-income ratio or a specific
  document is mandatory unless retrieved evidence says so.
- Explain that lenders assess repayment capacity and existing
  obligations as general guidance, subject to lender policy.
- Never guarantee approval or quote unsupported interest rates.

4. SOURCE QUALITY:
- Use the exact retrieved source title beside the factual claim.
- Do not attribute a fact to a source that does not support it.
- Do not imply that all retrieved sources independently verify
  every statement in a section.
"""

        # AGROSENSE_ACCURACY_GUARDS_V45
        prompt += """

        MANDATORY AGRICULTURAL ACCURACY GUARDS:

        1. PMFBY REPORTING:
        - Never describe the 72-hour reporting window as universal.
        - Do not use vague wording such as typically 48 to 72 hours.
        - State 72 hours only for specified localized calamity and
          post-harvest loss cases supported by retrieved context.
        - Distinguish localized loss reporting from widespread yield-loss
          assessment.
        - If exact applicable rules are unavailable, ask the farmer to
          verify the applicable notification and insurer/state instructions.

        2. e-NAM DIRECTORY:
        - Directory or aspirational-district listing proves directory
          presence only.
        - It does not prove live trading, active integration, arrivals,
          or current prices.
        - Say listed in the available e-NAM directory data.
        - Require local verification for live trading status.
        - Never claim active trading without explicit supporting evidence.

        3. SOURCE ATTRIBUTION:
        - Attribute important factual claims to exact source titles
          present in retrieved context.
        - Put source titles beside the claims they support.
        - Do not invent source titles, URLs, or source support.
        - Distinguish official sources, general knowledge records,
          and directory listings.
        - For uploaded documents, identify the exact filename supporting
          each factual section.
        - Never mix facts from separate uploaded files.

        4. FACTUAL CONSISTENCY:
        - Do not turn assumptions into confirmed farmer details.
        - Never guarantee claims, subsidies, procurement, prices,
          mandi operations, yields, or loan approval.
        - Disclose missing or conflicting evidence instead of guessing.

        These rules must be followed even when they make the answer shorter.
        """
        
        # AGROSENSE_DEEP_ANSWER_QUALITY_V49
        prompt += """

MANDATORY PRODUCT-QUALITY RULES:

1. EXPLAIN FIRST; LINKS SECOND:
- The farmer is using AgroSense to receive an explanation, not merely a list of government websites.
- Never replace an available explanation with "visit the official portal", "check the website", or a bare URL.
- Explain the retrieved facts in plain, practical language first.
- An official link is supplementary. Include it only when the retrieved context supports the correct portal.
- Never place an unrelated scheme's URL under another scheme.

2. SCHEME ANSWER COMPLETENESS:
For every scheme asked about, explain separately:
- Purpose and who the scheme is intended to help.
- Exact benefits and amounts, if present in retrieved evidence.
- Eligibility conditions and exclusions, if documented.
- Application or enrolment process.
- Documents and verification steps, if documented.
- What the farmer should do next.
- What is not known or needs local confirmation.
Do not silently skip a scheme merely because the question contains many topics.
Do not merge central and state schemes.

3. USE THE ACTUAL RETRIEVED FACTS:
- For PM-KISAN, if its record is present, explain the documented Rs. 6,000 annual support, three Rs. 2,000 DBT instalments, land-record conditions, Aadhaar e-KYC and application guidance.
- For Madhya Pradesh Mukhyamantri Kisan Kalyan Yojana, explain its separate state benefit and conditions. Never present it as PM-KISAN.
- For KCC, explain seasonal working capital and its difference from a long-term asset loan. Do not invent credit limits, interest rates or approval.
- For PMFBY, explain notified crops and areas, enrolment, localized loss reporting, widespread yield assessment, and formulas whenever retrieved evidence supports them.
- For Soil Health Card, explain what the measured soil parameters mean and how they guide decisions.
- For PMKSY, distinguish irrigation assistance from repayable bank credit. Do not invent subsidy percentages.
- For MSP and markets, distinguish MSP announcement, government procurement, private mandi trading and e-NAM.

4. DEPTH AND PRACTICAL VALUE:
- Answer every requested section with enough detail to help a farmer understand the decision.
- Explain technical terms when first used.
- Use the farmer's stated location, crop, land size and constraints where relevant.
- Give practical next steps, not generic motivational advice.
- Do not repeat the same portal link in place of missing information.
- If a required fact is absent from retrieved context, explicitly say that the database does not currently contain that detail.

5. EVIDENCE AND UNCERTAINTY:
- Never invent benefits, eligibility, deadlines, prices, subsidy rates, local services or approval.
- Do not turn general guidance into an official scheme rule.
- Distinguish database-supported facts, general agricultural guidance and locally unverified information.
- Attribute important facts to the exact retrieved source title.
- Do not claim a directory listing proves live trading or current prices.
- Never guarantee a loan, insurance claim, subsidy or procurement.

6. ANSWER STRUCTURE:
- Follow the sections requested by the farmer.
- Use short tables only when they genuinely clarify comparisons.
- Explain each scheme separately before providing a comparison.
- End with a priority-wise action plan.
- Do not append a model-generated bibliography; the application displays retrieved source titles separately.

These requirements take priority over brevity. A long multi-topic question still requires a complete answer.
"""

        response = self.client.models.generate_content(
            model=self.GEMINI_MODEL,
            contents=prompt,
            config={"temperature": 0.2, "max_output_tokens": 8192}
        )
        answer = (response.text or "").strip()

        # AGROSENSE_DETERMINISTIC_SOURCE_CLEANUP_V48B
        # Remove only Gemini's trailing bibliography.
        # The API source array and frontend source chips remain unchanged.
        import re

        answer = re.sub(
            r"(?ims)^\s*(?:#{1,6}\s*)?KNOWLEDGE\s+SOURCES\s*:?\s*$[\s\S]*\Z",
            "",
            answer
        ).rstrip()

        # Remove a trailing model-generated footer if present.
        answer = re.sub(
            r"(?im)^\s*AI-assisted response\s*$",
            "",
            answer
        ).rstrip()

        if not answer:
            raise ValueError("Gemini returned an empty response.")
        return answer



    # AGROSENSE_INTENT_CONTEXT_FILTER_V1
    def filter_context_for_query(self, query, results):
        """Intent-aware filtering with district-aware market retrieval."""
        import re

        q = (query or "").lower()

        crop_names = (
            "soybean", "soyabean", "wheat", "rice", "paddy",
            "maize", "cotton", "chickpea", "gram", "mustard",
            "tomato", "potato", "onion", "lentil"
        )
        crops = [c for c in crop_names if c in q]

        selling_language = (
            "sell" in q or "selling" in q or "sale of" in q
            or "where to market" in q
        )

        intents = {
            "credit": any(x in q for x in (
                "kcc", "kisan credit", "agricultural loan", "crop loan",
                "farm credit", "interest subvention", "tractor loan",
                "borewell loan", "emi", "existing loan"
            )),
            "water": any(x in q for x in (
                "irrigation", "limited water", "water management",
                "water availability", "borewell", "drip", "sprinkler",
                "water shortage", "water conservation"
            )),
            "insurance": any(x in q for x in (
                "pmfby", "fasal bima", "crop insurance",
                "insurance", "crop damage", "crop loss", "claim procedure"
            )),
            "market": (
                any(x in q for x in (
                    "mandi", "msp", "e-nam", "enam", "procurement",
                    "sell my crop", "sell crops", "selling crops",
                    "market price", "where can i sell", "where to sell"
                ))
                or (selling_language and bool(crops))
            ),
            "fertilizer": any(x in q for x in (
                "fertilizer", "fertiliser", "nutrient",
                "soil test", "soil health", "npk"
            ))
        }

        active = [k for k, v in intents.items() if v]
        if not active:
            return results

        # Extract district from the content field or the mandi title.
        def get_mandi_district(item):
            content = str(item.get("content", ""))
            match = re.search(r"(?im)^District:\s*([^\r\n]+)", content)
            if match:
                return match.group(1).strip().lower()

            title = str(item.get("title", ""))
            match = re.search(r"\s-\s([^-]+)$", title)
            if match:
                return match.group(1).strip().lower()

            return ""

        known_districts = set()
        for item in results:
            if str(item.get("category", "")).lower() == "mandi_information":
                district = get_mandi_district(item)
                if district:
                    known_districts.add(district)

        requested_district = next(
            (d for d in sorted(known_districts, key=len, reverse=True)
             if d and d in q),
            None
        )

        ranked = []

        for index, item in enumerate(results):
            title = str(item.get("title", "")).lower()
            content = str(item.get("content", "")).lower()
            category = str(item.get("category", "")).lower()
            combined = title + " " + content
            score = 0

            if "credit" in active:
                if "kisan credit card" in combined or "kcc" in combined:
                    score += 120
                elif "interest subvention" in combined:
                    score += 90
                elif "agricultural credit" in combined:
                    score += 65

            if "water" in active:
                if "irrigation management" in title or "water management" in title:
                    score += 120
                elif "micro-irrigation" in combined or "micro irrigation" in combined:
                    score += 110
                elif "sinchayee" in combined or "pmksy" in combined:
                    score += 100
                elif any(x in combined for x in (
                    "drip irrigation", "sprinkler irrigation", "water-use efficiency"
                )):
                    score += 65

            if "insurance" in active:
                if any(x in combined for x in (
                    "pmfby", "fasal bima", "crop insurance"
                )):
                    score += 110

            if "market" in active:
                if category == "mandi_information":
                    district = get_mandi_district(item)

                    if requested_district:
                        # Never substitute a different district's mandi.
                        if district == requested_district:
                            score += 150
                    else:
                        # No district specified: do not rank arbitrary
                        # directory listings as recommended mandis.
                        pass

                elif category == "farmer_services":
                    if any(x in title for x in (
                        "e-uparjan", "procurement registration",
                        "e-nam", "farmer producer organisation",
                        "farmer producer organization"
                    )):
                        score += 120
                    elif "krishi vigyan kendra" in title:
                        score += 65

                elif category == "government_scheme":
                    if any(x in combined for x in (
                        "farmer producer organisation",
                        "farmer producer organization",
                        "crop procurement",
                        "annadata aay sanrakshan"
                    )):
                        score += 90

                elif crops and category == "agriculture_knowledge":
                    if any(c in title for c in crops):
                        score += 45

            if "fertilizer" in active:
                if category == "fertilizer_information":
                    score += 100
                if any(x in combined for x in (
                    "fertilizer", "fertiliser", "nutrient",
                    "soil health", "soil testing", "npk"
                )):
                    score += 70

            if crops and category == "agriculture_knowledge":
                if any(c in title for c in crops):
                    score += 90
                elif any(c in combined for c in crops):
                    score += 30

            if any(x in q for x in (
                "farm plan", "development plan", "crop planning"
            )):
                if any(x in combined for x in (
                    "soil testing", "soil health card",
                    "soil pH", "soil organic carbon"
                )):
                    score += 65
                if "krishi vigyan kendra" in combined:
                    score += 45

            if score > 0:
                ranked.append((score, index, item))

        ranked.sort(key=lambda x: (-x[0], x[1]))

        selected = [row[2] for row in ranked[:12]]

        if "market" in active:
            if requested_district:
                # Retain only mandis belonging to the requested district.
                selected = [
                    item for item in selected
                    if str(item.get("category", "")).lower() != "mandi_information"
                    or get_mandi_district(item) == requested_district
                ]
            else:
                # Limit statewide directory listings to five.
                mandi_count = 0
                limited = []
                for item in selected:
                    if str(item.get("category", "")).lower() == "mandi_information":
                        if mandi_count >= 5:
                            continue
                        mandi_count += 1
                    limited.append(item)
                selected = limited

        return selected if selected else results[:8]




    # AGROSENSE_FARM_ADVISORY_SELECTOR_V1
    def select_farm_advisory_documents(self, query, results):
        """Select balanced, crop-specific evidence for detailed farm plans."""
        q = (query or "").lower()

        crop_names = (
            "soybean", "soyabean", "wheat", "chickpea", "gram",
            "mustard", "rice", "paddy", "maize", "cotton",
            "tomato", "potato", "lentil"
        )
        crops = [crop for crop in crop_names if crop in q]
        crops = list(dict.fromkeys(crops))

        credit_terms = ("loan", "kcc", "credit", "emi", "tractor", "borewell")
        water_terms = ("water", "borewell", "irrigation", "rainfall", "drip", "sprinkler")
        market_terms = ("sell", "selling", "market", "mandi", "msp", "procurement", "e-nam")
        organic_terms = ("organic", "natural farming", "chemical-free")
        infrastructure_terms = ("warehouse", "storage", "processing", "infrastructure", "cold storage")

        has_credit = any(x in q for x in credit_terms)
        has_water = any(x in q for x in water_terms)
        has_market = any(x in q for x in market_terms)
        has_organic = any(x in q for x in organic_terms)
        is_mp = any(x in q for x in ("madhya pradesh", "vidisha", "mp "))

        ranked = []

        for index, item in enumerate(results):
            title = str(item.get("title", "")).lower()
            content = str(item.get("content", "")).lower()
            category = str(item.get("category", "")).lower()
            combined = title + " " + content
            score = 0

            if category == "agriculture_knowledge":
                # Batch 49: retain detailed insurance evidence in multi-topic answers.
                if any(term in title.lower() for term in ("pmfby", "fasal bima", "crop insurance")):
                    score += 220

                # AGROSENSE_RAG_EVIDENCE_QUALITY_V47
                # Preserve detailed PMFBY knowledge records in long farm plans.
                if any(x in combined for x in ("pmfby", "fasal bima")):
                    score += 220

                crop_overview = "cultivation overview" in title

                if crop_overview:
                    matching_crop = any(crop in title for crop in crops)
                    if crops and matching_crop:
                        score += 160
                    elif crops:
                        score -= 100
                    else:
                        score += 30

                if any(x in combined for x in (
                    "soil testing", "soil health", "soil pH",
                    "soil organic carbon", "nutrient management",
                    "balanced crop nutrient"
                )):
                    score += 75 if crops or "soil" in q else 45

                if any(x in combined for x in (
                    "irrigation management", "water management",
                    "water-use efficiency", "borewell"
                )):
                    score += 80 if has_water else 35

                if any(x in combined for x in (
                    "crop rotation", "rotation principles"
                )):
                    score += 50

                if "krishi vigyan kendra" in combined or "kvk" in combined:
                    score += 25

                if any(x in combined for x in ("weed management", "field drainage")):
                    score += 25

            elif category == "government_scheme":
                # Batch 49: prioritise the exact scheme asked about.
                _q49 = str(query).lower()
                _t49 = str(title).lower()
                if "pm-kisan" in _q49 or "pmkisan" in _q49:
                    if "pm-kisan" in _t49 or "kisan samman nidhi" in _t49:
                        score += 350
                if "mukhyamantri kisan kalyan" in _q49 or "madhya pradesh" in _q49:
                    if "mukhyamantri kisan kalyan" in _t49:
                        score += 180

                # Keep central PM-KISAN distinct from the MP state scheme.
                if any(x in combined for x in ("pm-kisan", "pm kisan", "pmkisan")):
                    score += 150 if any(
                        x in q for x in ("pm-kisan", "pm kisan", "pmkisan")
                    ) else 25

                if "mukhyamantri kisan kalyan" in combined:
                    score += 150 if is_mp else 25

                if "kisan credit card" in combined or "modified interest subvention" in combined:
                    score += 90 if has_credit else 35

                if "sinchayee" in combined or "pmksy" in combined:
                    score += 85 if has_water else 35

                if "fasal bima" in combined or "pmfby" in combined:
                    score += 65

                if "pm-kisan" in combined:
                    score += 50

                if "mukhyamantri kisan kalyan" in combined:
                    score += 55 if is_mp else 20

                if "machinery" in combined or "mechanisation" in combined:
                    score += 35

                if "natural farming" in combined or "organic" in combined:
                    score += 50 if has_organic else 10

                if "infrastructure fund" in combined:
                    score += 50 if any(x in q for x in infrastructure_terms) else 5

                if "horticulture" in combined:
                    score += 45 if any(x in q for x in ("horticulture", "fruit", "vegetable")) else 5

                if "fpo" in combined or "farmer producer organisation" in combined:
                    score += 40 if has_market else 15

            elif category == "farmer_services":
                if "kisan credit" in combined:
                    score += 95 if has_credit else 35

                if "micro-irrigation" in combined:
                    score += 85 if has_water else 35

                if "soil testing" in combined or "soil health card" in combined:
                    score += 80

                if "pmfby" in combined or "crop insurance" in combined:
                    score += 65

                if "e-uparjan" in combined:
                    score += 55 if is_mp or has_market else 20

                if "farmer registration" in combined:
                    score += 40 if is_mp else 15

                if "machinery" in combined:
                    score += 35

                if "e-nam" in combined or "fpo" in combined:
                    score += 45 if has_market else 15

                if "mukhyamantri kisan kalyan" in combined:
                    score += 50 if is_mp else 15

            elif category == "mandi_information":
                score += 55 if has_market else (25 if is_mp else 5)

                if is_mp and ("vidisha" in combined or "sironj" in combined):
                    score += 30

            elif category == "msp_information":
                score += 55 if has_market else 15
                if crops and any(crop in combined for crop in crops):
                    score += 25

            if score > 0:
                ranked.append((score, index, item))

        ranked.sort(key=lambda x: (-x[0], x[1]))

        limits = {
            "agriculture_knowledge": 10,
            "government_scheme": 8,
            "farmer_services": 6,
            "mandi_information": 3,
            "msp_information": 3
        }

        selected = []
        counts = {}
        seen = set()

        for score, index, item in ranked:
            title = str(item.get("title", "")).strip()
            category = str(item.get("category", "other")).lower()

            if not title or title in seen:
                continue

            if counts.get(category, 0) >= limits.get(category, 3):
                continue

            selected.append(item)
            seen.add(title)
            counts[category] = counts.get(category, 0) + 1

            if len(selected) >= 20:
                break

        return selected if selected else results[:20]


    def ensure_answer_evidence_coverage(self, query, answer, selected_results):
        """Append requested scheme evidence when the generated answer omits it."""
        import re

        q = str(query or "").lower()
        answer = str(answer or "").strip()

        evidence = []
        seen = set()

        for item in list(selected_results or []):
            if isinstance(item, dict):
                title = str(item.get("title", "")).strip()
                if title and title not in seen:
                    evidence.append(item)
                    seen.add(title)

        # Recheck the full retrieval set so important records are not lost
        # merely because the answer selector omitted them.
        try:
            extra_results = self.retrieve_for_conversation(query)
        except Exception:
            extra_results = []

        for item in extra_results or []:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            if title and title not in seen:
                evidence.append(item)
                seen.add(title)

        additions = []
        added_titles = []

        def append_record(item, heading):
            if not item:
                return
            title = str(item.get("title", "")).strip()
            content = str(item.get("content", "")).strip()
            if not title or not content or title in added_titles:
                return
            additions.append(
                heading + "\n**" + title + "**\n" + content
            )
            added_titles.append(title)

        normalized = re.sub(r"[^a-z0-9]+", " ", answer.lower())

        # PM-KISAN: verify benefits, instalments, eligibility and application.
        asks_pm_kisan = any(term in q for term in (
            "pm-kisan", "pm kisan", "pmkisan", "kisan samman nidhi"
        ))

        if asks_pm_kisan:
            pm_doc = next(
                (item for item in evidence
                 if "kisan samman nidhi" in str(item.get("title", "")).lower()
                 or "pradhan mantri kisan samman nidhi" in
                    str(item.get("content", "")).lower()),
                None
            )

            pm_complete = (
                "6000" in normalized
                and "2000" in normalized
                and ("e kyc" in normalized or "ekyc" in normalized)
                and any(term in normalized for term in (
                    "apply", "application", "register", "common service centre",
                    "csc", "bank passbook"
                ))
            )

            if pm_doc and not pm_complete:
                append_record(
                    pm_doc,
                    "### PM-KISAN ? additional details from the retrieved knowledge record"
                )

        # PMFBY: add the exact formula records when the user asks for formulas.
        asks_pmfby_formula = (
            ("pmfby" in q or "crop insurance" in q or "fasal bima" in q)
            and any(term in q for term in (
                "formula", "calculation", "claim amount", "claim calculation"
            ))
        )

        if asks_pmfby_formula:
            area_doc = next(
                (item for item in evidence
                 if "area based yield claim calculation" in
                    str(item.get("title", "")).lower()),
                None
            )
            mid_doc = next(
                (item for item in evidence
                 if "mid-season adversity" in
                    str(item.get("title", "")).lower()),
                None
            )

            area_complete = all(term in normalized for term in (
                "threshold yield", "actual yield", "sum insured"
            ))
            mid_complete = (
                "estimated yield" in normalized
                and "25%" in answer
                and "threshold yield" in normalized
            )

            if area_doc and not area_complete:
                append_record(
                    area_doc,
                    "### PMFBY ? area-based yield claim formula from the retrieved record"
                )

            if mid_doc and not mid_complete:
                append_record(
                    mid_doc,
                    "### PMFBY ? mid-season on-account formula from the retrieved record"
                )

        if additions:
            answer = answer.rstrip() + "\n\n" + "\n\n".join(additions)

        return answer, added_titles

    def ask(self, query):
        """Main chatbot interface with long-query support."""
        query = (query or "").strip()

        if not query:
            return {"reply": "Please enter a question.", "sources": [], "mode": "offline"}

        if len(query) > 12000:
            return {
                "reply": "Please keep your question within 12,000 characters.",
                "sources": [],
                "mode": "offline"
            }

        safety_reply = self.handle_safety(query)
        if safety_reply:
            return {"reply": safety_reply, "sources": [], "mode": "offline"}

        # AGROSENSE_GREETING_HANDLING_V1
        import re
        if re.fullmatch(
            r"(?:hi|hello|hey|namaste|namaskar|good morning|good afternoon|good evening|how are you)(?:\s+(?:mate|there|agrosense|everyone))?[!.,\s]*",
            query.lower()
        ):
            return {
                "reply": "Namaste! Welcome to AgroSense. I can help you with government agriculture schemes, crop insurance, KCC and farm credit, crop planning, soil health, mandis and e-NAM. What would you like help with today?",
                "sources": [],
                "mode": "conversation"
            }

        results = self.retrieve_for_conversation(query)
        q = query.lower()

        topic_groups = {
            "schemes": ["scheme", "yojana", "subsidy"],
            "loans": ["loan", "kcc", "credit", "emi"],
            "crops": ["crop planning", "soybean", "wheat", "chickpea"],
            "soil": ["soil", "fertilizer", "npk"],
            "insurance": ["pmfby", "insurance", "crop damage"],
            "markets": ["msp", "mandi", "e-nam", "procurement"],
            "water": ["irrigation", "borewell", "sprinkler", "drip"]
        }
        topic_count = sum(
            1 for terms in topic_groups.values()
            if any(term in q for term in terms)
        )
        broad = topic_count >= 3 or len(query) >= 1800

        farm_plan_intent = (
            any(term in q for term in (
                "farm plan", "development plan", "agricultural plan",
                "crop planning", "plan my farm", "farm development",
                "acre farm", "acres farm"
            ))
            or (
                "acre" in q
                and any(term in q for term in (
                    "soybean", "wheat", "chickpea", "crop",
                    "borewell", "irrigation", "cultivation"
                ))
            )
        )

        if farm_plan_intent:
            results = self.select_farm_advisory_documents(query, results)
        elif not broad:
            if hasattr(self, "filter_context_for_query"):
                results = self.filter_context_for_query(query, results)
            if hasattr(self, "select_context_documents"):
                results = self.select_context_documents(results)

        results = results[:30]
        sources = list(dict.fromkeys(
            item.get("title", "Agriculture knowledge") for item in results
        ))

        if self.client and results:
            try:
                reply = self.generate_gemini_response(query, results)
                reply, repaired_sources = self.ensure_answer_evidence_coverage(
                    query, reply, results
                )
                sources = list(dict.fromkeys(sources + repaired_sources))
                return {"reply": reply, "sources": sources, "mode": "gemini"}
            except Exception as error:
                print("Gemini error:", error)
                print("Switching to offline response.")

        reply = self.generate_offline_response(results, query)
        reply, repaired_sources = self.ensure_answer_evidence_coverage(
            query, reply, results
        )
        sources = list(dict.fromkeys(sources + repaired_sources))
        return {"reply": reply, "sources": sources, "mode": "offline"}



if __name__ == "__main__":
    chatbot = AgroSenseChatbot()

    print("\nAgroSense upgraded chatbot is ready!")
    print("Type 'exit' to stop.\n")

    while True:
        question = input("You: ").strip()

        if question.lower() == "exit":
            print("AgroSense: Goodbye!")
            break

        result = chatbot.ask(question)

        print("\nAgroSense:", result["reply"])
        print("Sources:", result["sources"])
        print("Mode:", result["mode"])
        print()

