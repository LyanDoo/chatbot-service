def get_valid_string(field):
    """Safely extract field whether it's {String, Valid} or just a string."""
    if isinstance(field, dict):
        return field.get("String", "") if field.get("Valid") else ""
    elif isinstance(field, str):
        return field
    return ""