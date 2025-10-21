import torch
import clip
import easyocr
import io
import re
import base64
import logging
import pandas as pd
import base64
import os
from PIL import Image
from rapidfuzz import fuzz, process
from transformers import AutoProcessor, AutoModelForVision2Seq
from dotenv import load_dotenv

load_dotenv()
IMAGE_PROCESSING_DEVICE = os.getenv("IMAGE_PROCESSING_DEVICE","cpu")
logger = logging.getLogger("vision_utils")

# Setup device
device = IMAGE_PROCESSING_DEVICE

# Load pretrained CLIP
clip_model, preprocess = clip.load("ViT-B/32", device=device)

# Load EasyOCR
ocr_reader = easyocr.Reader(['en'])
produk_df = pd.read_csv("data/data_produk.csv")

# Load Nanonets OCR Model
nanonet_processor = AutoProcessor.from_pretrained("nanonets/Nanonets-OCR-s")
nanonet_model = AutoModelForVision2Seq.from_pretrained("nanonets/Nanonets-OCR-s").to(device)

# ---------------------------
# Whitelisted oil brands
# ---------------------------
OIL_BRANDS = {
    "shell", "motul", "federal oil", "yamalube", "ahm", "sgo", "pertamina",
    "castrol", "top 1", "repsol", "helix", "liqui moly", "eni", "agip",
    "petronas", "maxima", "ipone", "bel-ray", "gulf western oil", "wr",
    "mpx", "hpx", "prestone", "fuchs silkolene", "zic", "pakelo", "evalube",
    "idemitsu", "eneos", "total", "mobil", "tdr", "putoline", "enduro",
    "stp", "suzuki ecstar", "kawasaki genuine oil"
}
OIL_BRANDS = {b.lower() for b in OIL_BRANDS}  # normalize

IMAGE_TYPE = {
    "document",
    "object"
}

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

# ---------------------------
# Classifying Image Type
# ---------------------------
def classify_image_type(image_byte) -> str:
    logger.info("Running Clip Image Classifier")

    image_byte = Image.open(io.BytesIO(image_byte)).convert("RGB")
    image = preprocess(image_byte).unsqueeze(0).to(device)

    # --- Label klasifikasi ---
    text_labels = ["a photo of a document", "a photo of an object"]
    text = clip.tokenize(text_labels).to(device)

    # --- Hitung kesamaan gambar dengan teks ---
    with torch.no_grad():
        image_features = clip_model.encode_image(image)
        text_features = clip_model.encode_text(text)

        # Normalisasi agar bisa dihitung cosine similarity
        image_features /= image_features.norm(dim=-1, keepdim=True)
        text_features /= text_features.norm(dim=-1, keepdim=True)

        # Cosine similarity → probabilitas
        similarity = (100.0 * image_features @ text_features.T)
        probs = similarity.softmax(dim=-1)

    # --- Hasil ---
    for label, p in zip(text_labels, probs[0]):
        print(f"{label}: {p.item():.4f}")

    pred_idx = probs[0].argmax().item()
    return text_labels[pred_idx]

# Build CLIP prompts
CLIP_LABELS = build_clip_labels(produk_df)

# Encode CLIP text embeddings
label_texts = list(CLIP_LABELS.values())
text_tokens = clip.tokenize(label_texts).to(device)
with torch.no_grad():
    label_embeddings = clip_model.encode_text(text_tokens)
    label_embeddings /= label_embeddings.norm(dim=-1, keepdim=True)

# ---------------------------
# Brand detection with OCR + CLIP hint
# ---------------------------
def detect_brand_from_ocr(ocr_tokens, clip_hint=None):
    """
    Detect brand from OCR tokens by fuzzy matching against whitelist.
    - Ignores pure numbers / junk tokens
    - If CLIP hint conflicts with OCR, use CLIP if OCR is weak
    """
    best_brand, best_score = None, 0
    for token in ocr_tokens:
        t = token.strip().lower()
        if not t or len(t) < 2:
            continue
        # ignore pure numbers, short junk codes
        if re.fullmatch(r"\d+", t) or t in {"4t", "mb", "at", "hc-ec"}:
            continue
        res = process.extractOne(t, list(OIL_BRANDS), scorer=fuzz.WRatio)
        if res and res[1] > best_score:
            best_brand, best_score = res[0], res[1]

    # CLIP brand hint check
    if clip_hint:
        for brand in OIL_BRANDS:
            if brand in clip_hint.lower():
                if not best_brand or best_score < 80:
                    return brand, 95.0
                if brand == best_brand:
                    return best_brand, best_score + 10

    return best_brand, best_score

# ---------------------------
# OCR cleaning
# ---------------------------
def clean_ocr_text(tokens: list[str], brand: str = "") -> str:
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

# ---------------------------
# Main analysis
# ---------------------------
def analyze_image(img_b64):
    """
    Run OCR to detect brand, confirm with CLIP.
    """
    logger.info("Starting image analysis...")
    image_bytes = base64.b64decode(img_b64)

    # Classify Image Type
    image_type = classify_image_type(image_bytes)

    # OCR
    ocr_results = ocr_reader.readtext(image_bytes)
    detected_texts = [res[1] for res in ocr_results]
    logger.info(f"OCR tokens: {detected_texts}")

    # CLIP quick brand hint
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_pre = preprocess(img).unsqueeze(0).to(device)
    with torch.no_grad():
        image_embedding = clip_model.encode_image(img_pre)
        image_embedding /= image_embedding.norm(dim=-1, keepdim=True)
        similarity = (100.0 * image_embedding @ label_embeddings.T).softmax(dim=-1)
    best_idx = similarity.argmax().item()
    clip_desc = list(CLIP_LABELS.values())[best_idx]
    clip_conf = similarity[0, best_idx].item()

    # OCR brand detection (with CLIP hint)
    brand_name, brand_score = detect_brand_from_ocr(detected_texts, clip_hint=clip_desc)
    logger.info(f"OCR detected brand: {brand_name} (score={brand_score})")
    logger.info(f"CLIP confirmation: {clip_desc} (conf={clip_conf:.2f})")

    # Fusion
    specs = clean_ocr_text(detected_texts, brand_name or "")
    fused_query = f"{(brand_name or '')} {specs}".strip()

    return {
        "image_type": image_type,
        "brand": brand_name,
        "brand_score": int(brand_score),
        "ocr_text": detected_texts,
        "clean_text": fused_query,
        "clip_desc": clip_desc,
        "confidence": float(clip_conf),
        "image_base64": base64.b64encode(image_bytes).decode("utf-8"),
        "fallback": False if brand_name or clip_conf > 0.3 else True
    }

def fuzzy_match_products(query: str, products: list[dict], brand: str = "", score_cutoff: int = 30):
    """
    Fuzzy match against product database by nama_barang.
    Logs all candidates with scores.
    """
    if not query or not products:
        logger.warning("⚠️ Fuzzy search skipped: empty query or no products loaded.")
        return None

    # Filter by brand if available
    filtered_products = products
    if brand:
        filtered_products = [p for p in products if brand.lower() in p["nama_barang"].lower()]
        logger.info(f"[FUZZY] Filtering products by brand '{brand}': {len(filtered_products)} candidates found")
        if not filtered_products:
            filtered_products = products

    product_names = [p["nama_barang"] for p in filtered_products]

    # Get top 5 matches (not just the best)
    results = process.extract(
        query,
        product_names,
        scorer=fuzz.WRatio,
        limit=5
    )

    if not results:
        logger.warning(f"[FUZZY] No match found for query '{query}' (cutoff={score_cutoff})")
        return None

    # Log all candidates
    logger.info(f"[FUZZY] Query='{query}' → Top matches:")
    for match, score, idx in results:
        logger.info(f"   - {match} (score={score})")

    # Pick best match
    best_match, score, idx = results[0]
    if score < score_cutoff:
        logger.warning(f"[FUZZY] Best score {score} < cutoff {score_cutoff}, returning None")
        return None

    best_product = filtered_products[idx].copy()
    best_product["match_score"] = score
    logger.info(f"[FUZZY] ✅ Best match: '{best_match}' (score={score}) → ProductID={best_product.get('id')}")

    return best_product


# BELUM JADI
def nanonets_ocr_analysis():
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "url": "https://i.ibb.co.com/v4dvxbJB/2025-10-10-10-42.png"},
                {"type": "text", "text": "<|im_start|>"}
                # {"type": "text", "text": "Extract all the text from the above document!"}
            ]
        },
    ]
    inputs = nanonet_processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
    ).to(nanonet_model.device)

    outputs = nanonet_model.generate(**inputs, max_new_tokens=40)
    print(nanonet_processor.decode(outputs[0][inputs["input_ids"].shape[-1]:]))

if __name__ == "__main__":
    nanonet_model()