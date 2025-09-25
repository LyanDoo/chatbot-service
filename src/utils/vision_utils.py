import torch
import clip
from PIL import Image
import easyocr
import io
import re
import base64
import logging
import pandas as pd
logger = logging.getLogger("ai_assistant")
from rapidfuzz import fuzz, process

# Setup device
device = "cuda" if torch.cuda.is_available() else "cpu"

# Load pretrained CLIP
clip_model, preprocess = clip.load("ViT-B/32", device=device)

# Load EasyOCR
ocr_reader = easyocr.Reader(['en'])
produk_df = pd.read_csv("data/data_produk.csv")

def build_clip_labels(df):
    """
    Build precise CLIP labels from product list.
    Each product gets a descriptive prompt.
    """
    labels = {}
    for _, row in df.iterrows():
        kode = str(row["Kode"])
        nama = str(row["Nama Barang"])
        kategori = str(row["Kategori"]).lower()

        if "oli" in kategori:
            desc = f"an oil bottle of {nama}"
        elif "ban" in kategori:
            desc = f"a motorcycle tire of {nama}"
        elif "aki" in kategori:
            desc = f"a motorcycle battery of {nama}"
        elif "lampu" in kategori:
            desc = f"a motorcycle lamp of {nama}"
        elif "filter" in kategori:
            desc = f"a motorcycle air filter of {nama}"
        elif "spion" in kategori:
            desc = f"a motorcycle mirror of {nama}"
        elif "shock" in kategori:
            desc = f"a motorcycle shock absorber of {nama}"
        elif "rantai" in kategori:
            desc = f"a motorcycle chain of {nama}"
        elif "busi" in kategori:
            desc = f"a spark plug of {nama}"
        elif "kampas" in kategori:
            desc = f"a brake pad of {nama}"
        else:
            desc = f"a motorcycle part: {nama}"

        labels[kode] = desc
    return labels

# Build CLIP prompts
CLIP_LABELS = build_clip_labels(produk_df)

# Encode CLIP text embeddings
label_texts = list(CLIP_LABELS.values())
text_tokens = clip.tokenize(label_texts).to(device)
with torch.no_grad():
    label_embeddings = clip_model.encode_text(text_tokens)
    label_embeddings /= label_embeddings.norm(dim=-1, keepdim=True)

def fuzzy_match_products(query: str, products: list[dict], brand: str = "", score_cutoff: int = 80):
    """
    Fuzzy match against product database by nama_barang.
    """
    if not query or not products:
        logger.warning("⚠️ Fuzzy search skipped: empty query or no products loaded.")
        return None

    filtered_products = products
    if brand:
        filtered_products = [p for p in products if brand.lower() in p["nama_barang"].lower()]
        logger.info(f"🔎 Filtering products by brand '{brand}': {len(filtered_products)} candidates found")
        if not filtered_products:
            filtered_products = products

    product_names = [p["nama_barang"] for p in filtered_products]

    result = process.extractOne(
        query,
        product_names,
        scorer=fuzz.WRatio,
        score_cutoff=score_cutoff
    )

    if not result:
        logger.warning(f"⚠️ No fuzzy match found for query '{query}' (cutoff={score_cutoff})")
        return None

    best_match, score, idx = result
    best_product = filtered_products[idx].copy()
    best_product["match_score"] = score
    logger.info(f"✅ Fuzzy match: '{best_match}' (score={score})")
    return best_product

def clean_ocr_text(tokens: list[str], brand: str = "") -> str:
    """
    Clean OCR tokens into a usable product query string.
    """
    cleaned = []
    seen = set()

    for t in tokens:
        if not t or len(t) < 2:
            continue
        t = t.strip()

        t = re.sub(r"1O|IO|lO|iO", "10", t, flags=re.IGNORECASE)
        t = re.sub(r"(\d+)[\s\-]?(W)[\s\-]?(\d+)", r"\1W-\3", t, flags=re.IGNORECASE)

        key = t.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(t)

    if brand and brand.lower() not in [c.lower() for c in cleaned]:
        cleaned.insert(0, brand)

    return " ".join(cleaned)

def analyze_image(image_bytes: bytes):
    """
    Run CLIP (brand/type) + OCR (specs).
    Returns dict with fused info.
    """
    logger.info("Starting image analysis...")
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_pre = preprocess(img).unsqueeze(0).to(device)

    # ---- Step 1: CLIP full product match ----
    with torch.no_grad():
        image_embedding = clip_model.encode_image(img_pre)
        image_embedding /= image_embedding.norm(dim=-1, keepdim=True)
        similarity = (100.0 * image_embedding @ label_embeddings.T).softmax(dim=-1)

    best_idx = similarity.argmax().item()
    clip_conf = similarity[0, best_idx].item()
    kode = list(CLIP_LABELS.keys())[best_idx]
    clip_desc = CLIP_LABELS[kode]
    logger.info(f"CLIP best match: {clip_desc} (conf={clip_conf:.2f})")

    # ---- Step 2: OCR specs ----
    ocr_results = ocr_reader.readtext(image_bytes)
    detected_texts = [res[1] for res in ocr_results]
    logger.info(f"OCR tokens: {detected_texts}")

    specs = clean_ocr_text(detected_texts, clip_desc)

    # ---- Step 3: Fusion ----
    fused_query = f"{clip_desc} {specs}".strip()
    logger.info(f"Fused query: {fused_query}")

    # ---- Step 4: Fallback ----
    if clip_conf < 0.3 and len(specs.split()) < 2:
        logger.warning("⚠️ Low confidence, fallback to LLM only")
        return {
            "brand": None,
            "ocr_text": detected_texts,
            "clean_text": "",
            "image_base64": base64.b64encode(image_bytes).decode("utf-8"),
            "fallback": True
        }

    return {
        "brand": clip_desc,
        "ocr_text": detected_texts,
        "clean_text": fused_query,
        "image_base64": base64.b64encode(image_bytes).decode("utf-8"),
        "confidence": float(clip_conf),
        "fallback": False
    }
