"""Short, generic care tips shown on the dashboard. Not a substitute for an agronomist."""

_RULES = [
    (("early blight",),
     "Fungal disease (Alternaria). Remove badly spotted leaves, avoid wetting foliage, mulch the soil and rotate crops. "
     "If it keeps spreading, ask your local agriculture office which fungicide suits your crop."),
    (("late blight",),
     "Spreads fast in cool, wet weather. Remove and bag infected plants (do not compost), avoid overhead watering and "
     "contact your local agriculture office quickly - treatment timing matters."),
    (("bacterial",),
     "Bacterial disease. Do not handle plants when wet, remove infected leaves, disinfect tools and use clean seed. "
     "Ask local experts about copper-based sprays."),
    (("leaf mold", "leaf mould"),
     "Favoured by high humidity. Improve airflow, keep leaves dry and remove affected leaves."),
    (("septoria",),
     "Fungal leaf spot. Remove infected lower leaves, mulch, avoid overhead watering and rotate crops."),
    (("mite",),
     "Pest damage rather than a fungus. Check leaf undersides; wash off with water or use a locally approved miticide / neem oil."),
    (("mosaic", "virus", "curl", "yellowleaf"),
     "Likely a virus (no cure). Remove and destroy infected plants, control whiteflies / aphids and use resistant varieties."),
    (("blast",),
     "Serious fungal disease. Avoid excess nitrogen, keep fields drained, use resistant varieties and contact your agriculture extension office."),
    (("brown spot",),
     "Often linked to nutrient stress and infected seed. Use clean seed, balanced fertiliser and ask local experts about fungicide."),
    (("rust",),
     "Fungal rust. Use resistant varieties, remove heavily infected leaves and ask local experts about early fungicide."),
    (("target spot", "leaf spot", "spot"),
     "Fungal / bacterial leaf spot. Remove infected leaves, improve airflow, avoid overhead watering."),
    (("blight",),
     "Blight disease. Remove infected tissue, keep foliage dry and rotate crops. Ask local experts about treatment."),
]

_HEALTHY = "Leaf looks healthy. Keep scanning regularly, water at the base of the plant and keep good airflow."
_DEFAULT = ("Confirm with a local agriculture expert before treating. Isolate the plant if possible and "
            "photograph several leaves in good daylight.")


def get_advice(plant, disease, healthy):
    if healthy:
        return _HEALTHY
    d = (disease or "").lower()
    for keys, text in _RULES:
        if any(k in d for k in keys):
            return text
    return _DEFAULT
