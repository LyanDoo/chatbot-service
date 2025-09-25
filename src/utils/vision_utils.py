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
def build_clip_prompts(df):
    """
    Build CLIP brand prompts automatically from product data.
    """
    prompts = {}
    for _, row in df.iterrows():
        nama = str(row["Nama Barang"])
        kategori = str(row["Kategori"])

        tokens = nama.split()
        if len(tokens) > 1:
            brand = tokens[1]  # e.g., Ban Swallow → Swallow
        else:
            brand = tokens[0]

        if "oli" in kategori.lower():
            desc = f"a {brand} motor oil bottle"
        elif "ban" in kategori.lower():
            desc = f"a {brand} motorcycle tire"
        elif "aki" in kategori.lower():
            desc = f"a {brand} motorcycle battery"
        elif "lampu" in kategori.lower():
            desc = f"a {brand} motorcycle lamp"
        elif "filter" in kategori.lower():
            desc = f"a {brand} motorcycle air filter"
        elif "spion" in kategori.lower():
            desc = f"a {brand} motorcycle mirror"
        elif "shock" in kategori.lower():
            desc = f"a {brand} motorcycle shock absorber"
        elif "rantai" in kategori.lower():
            desc = f"a {brand} motorcycle chain"
        elif "busi" in kategori.lower():
            desc = f"a {brand} spark plug"
        elif "kampas" in kategori.lower():
            desc = f"a {brand} brake pad"
        else:
            desc = f"a {brand} motorcycle product"

        if brand.lower() not in prompts:
            prompts[brand.lower()] = desc

    return prompts

# Auto-generated brand prompts
BRAND_PROMPTS = build_clip_prompts(produk_df)

# Pre-encode CLIP text embeddings
brand_texts = list(BRAND_PROMPTS.values())
text_tokens = clip.tokenize(brand_texts).to(device)
with torch.no_grad():
    brand_embeddings = clip_model.encode_text(text_tokens)
    brand_embeddings /= brand_embeddings.norm(dim=-1, keepdim=True)


def fuzzy_match_products(query: str, products: list[dict], brand: str = "", score_cutoff: int = 80):
    """
    Fuzzy match against product database by nama_barang.
    If brand is provided, filter products to that brand first.
    """
    if not query or not products:
        logger.warning("⚠️ Fuzzy search skipped: empty query or no products loaded.")
        return None

    filtered_products = products
    if brand:
        filtered_products = [p for p in products if brand.lower() in p["nama_barang"].lower()]
        logger.info(f"🔎 Filtering products by brand '{brand}': {len(filtered_products)} candidates found")
        # fallback if no products matched the brand
        if not filtered_products:
            logger.warning(f"⚠️ No products found for brand '{brand}', falling back to full database ({len(products)} items)")
            filtered_products = products
    else:
        logger.info(f"🔎 No brand filter applied, searching across all {len(products)} products")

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

    logger.info(f"✅ Best fuzzy match for '{query}' → '{best_match}' (score={score})")
    return best_product



def clean_ocr_text(tokens: list[str], brand: str = "") -> str:
    """
    Clean OCR tokens into a usable product query string.
    Focuses on brand + viscosity + volume + important specs.
    """
    cleaned = []
    seen = set()

    for t in tokens:
        if not t or len(t) < 2:
            continue
        t = t.strip()

        # Normalize OCR mistakes
        t = re.sub(r"1O|IO|lO|iO", "10", t, flags=re.IGNORECASE)
        t = re.sub(r"(\d+)[\s\-]?(W)[\s\-]?(\d+)", r"\1W-\3", t, flags=re.IGNORECASE)

        if len(t) < 2:
            continue

        key = t.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(t)

    if brand and brand.lower() not in [c.lower() for c in cleaned]:
        cleaned.insert(0, brand)

    return " ".join(cleaned)


def analyze_image(image_bytes: bytes):
    """
    Run CLIP + OCR → return predicted brand, OCR tokens, cleaned text.
    """
    logger.info("Starting image analysis...")
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_pre = preprocess(img).unsqueeze(0).to(device)
    logger.info("Image loaded and preprocessed.")

    # CLIP similarity
    with torch.no_grad():
        image_embedding = clip_model.encode_image(img_pre)
        image_embedding /= image_embedding.norm(dim=-1, keepdim=True)
        similarity = (100.0 * image_embedding @ brand_embeddings.T).softmax(dim=-1)

    best_idx = similarity.argmax().item()
    predicted_brand = list(BRAND_PROMPTS.keys())[best_idx]
    logger.info(f"Predicted brand: {predicted_brand}")

    # OCR
    ocr_results = ocr_reader.readtext(image_bytes)
    detected_texts = [res[1] for res in ocr_results]
    logger.info(f"Detected texts: {detected_texts}")
    cleaned_text = clean_ocr_text(detected_texts, predicted_brand)

    img_b64 = base64.b64encode(image_bytes).decode("utf-8")

    return {
        "brand": predicted_brand,
        "ocr_text": detected_texts,
        "clean_text": cleaned_text,
        "image_base64": img_b64
    }