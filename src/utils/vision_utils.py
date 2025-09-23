import torch
import clip
from PIL import Image
import easyocr
import io
import base64
import logging
logger = logging.getLogger("ai_assistant")


# Setup device
device = "cuda" if torch.cuda.is_available() else "cpu"

# Load pretrained CLIP
clip_model, preprocess = clip.load("ViT-B/32", device=device)

# Load EasyOCR
ocr_reader = easyocr.Reader(['en'])

# Define brand prompts
BRANDS = {
    "shell": "a Shell motor oil bottle",
    "mobil": "a Mobil 1 motor oil bottle",
    "bp": "a BP motor oil bottle",
    "chevron": "a Chevron motor oil bottle",
    "petronas": "a Petronas motor oil bottle",
    "totalenergies": "a TotalEnergies motor oil bottle",
    "goodyear tyre": "a goodyear vehicle tyre",
    "apollo endurance tyre": "an Apollo Endurance LD vehicle tyre"
}

# Pre-encode brand texts
brand_texts = list(BRANDS.values())
text_tokens = clip.tokenize(brand_texts).to(device)
with torch.no_grad():
    brand_embeddings = clip_model.encode_text(text_tokens)
    brand_embeddings /= brand_embeddings.norm(dim=-1, keepdim=True)


def analyze_image(image_bytes: bytes):
    
    """
    Run CLIP + OCR, return prediction, OCR text, and base64 image.
    """
    logger.info("Starting image analysis...")
    # Load image
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_pre = preprocess(img).unsqueeze(0).to(device)
    logger.info("Image loaded and preprocessed.")
    # CLIP similarity
    with torch.no_grad():
        image_embedding = clip_model.encode_image(img_pre)
        image_embedding /= image_embedding.norm(dim=-1, keepdim=True)
        similarity = (100.0 * image_embedding @ brand_embeddings.T).softmax(dim=-1)

    best_idx = similarity.argmax().item()
    predicted_brand = list(BRANDS.keys())[best_idx]
    logger.info(f"Predicted brand: {predicted_brand}") 

    # OCR text
    ocr_results = ocr_reader.readtext(image_bytes)
    detected_texts = [res[1] for res in ocr_results]
    logger.info(f"Detected texts: {detected_texts}")

    # Base64 encode image
    img_b64 = base64.b64encode(image_bytes).decode("utf-8")

    return {
        "brand": predicted_brand,
        "ocr_text": detected_texts,
        "image_base64": img_b64
    }
